"""dependency_analysis_service — resolve imports.

* Internal imports are resolved to repository files (Python module paths,
  relative imports, JS/TS relative paths and the common `@/` / `~/` aliases).
* External imports are mapped to their package and matched against the
  dependencies declared in manifests (repository_dependencies).
* Packages and outbound hosts are mapped to known external services.
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from posixpath import dirname, normpath
from typing import Any

from app.discovery.catalog import PY_IMPORTS, lookup
from app.intelligence.code_analysis_service import AnalysedFile
from app.intelligence.import_resolution import RepoIndex, resolve
from app.models import RepositoryDependency

STDLIB = set(sys.stdlib_module_names) | {"__future__"}
NODE_BUILTINS = {
    "fs",
    "path",
    "os",
    "crypto",
    "http",
    "https",
    "url",
    "util",
    "stream",
    "events",
    "child_process",
    "buffer",
    "zlib",
    "net",
    "tls",
    "assert",
    "querystring",
    "readline",
    "worker_threads",
    "timers",
    "process",
    "dns",
    "module",
    "perf_hooks",
    "async_hooks",
    "v8",
    "vm",
    "cluster",
    "string_decoder",
    "tty",
    "dgram",
}
JS_RESOLVE_EXTS = (
    "",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".mts",
    "/index.ts",
    "/index.tsx",
    "/index.js",
    "/index.jsx",
)
# Python import name -> PyPI distribution, beyond the catalog's mapping.
PY_ALIASES = {
    "sklearn": "scikit-learn",
    "cv2": "opencv-python",
    "PIL": "pillow",
    "yaml": "pyyaml",
    "bs4": "beautifulsoup4",
    "dotenv": "python-dotenv",
    "jwt": "pyjwt",
    "jose": "python-jose",
    "dateutil": "python-dateutil",
    "google": "google-cloud",
    "attr": "attrs",
    "psycopg2": "psycopg2-binary",
    "magic": "python-magic",
    "multipart": "python-multipart",
    "docx": "python-docx",
    "pptx": "python-pptx",
    "fitz": "pymupdf",
    "skimage": "scikit-image",
    "Crypto": "pycryptodome",
    "telegram": "python-telegram-bot",
}
HOST_SERVICES = [
    (re.compile(r"(^|\.)stripe\.com$"), "Stripe"),
    (re.compile(r"(^|\.)openai\.com$"), "OpenAI API"),
    (re.compile(r"(^|\.)anthropic\.com$"), "Anthropic API"),
    (re.compile(r"\.supabase\.co$"), "Supabase"),
    (re.compile(r"(^|\.)github\.com$"), "GitHub API"),
    (re.compile(r"googleapis\.com$"), "Google APIs"),
    (re.compile(r"(^|\.)firebaseio\.com$"), "Firebase"),
    (re.compile(r"(^|\.)huggingface\.co$"), "Hugging Face"),
    (re.compile(r"(^|\.)twilio\.com$"), "Twilio"),
    (re.compile(r"(^|\.)sendgrid\.com$"), "SendGrid"),
    (re.compile(r"amazonaws\.com$"), "AWS"),
    (re.compile(r"(^|\.)slack\.com$"), "Slack"),
    (re.compile(r"(^|\.)resend\.com$"), "Resend"),
    (re.compile(r"(^|\.)mapbox\.com$"), "Mapbox"),
    (re.compile(r"(^|\.)openweathermap\.org$"), "OpenWeatherMap"),
    (re.compile(r"(^|\.)cloudinary\.com$"), "Cloudinary"),
]
SERVICE_CATEGORIES = {"integration", "ai_ml", "database"}


def _norm_py(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def js_package(spec: str) -> str | None:
    if spec.startswith(("node:", ".", "/")) or spec in NODE_BUILTINS:
        return None
    parts = spec.split("/")
    return "/".join(parts[:2]) if spec.startswith("@") else parts[0]


def service_for_host(host: str) -> str:
    for pattern, name in HOST_SERVICES:
        if pattern.search(host):
            return name
    return host


@dataclass
class ExternalPackage:
    ecosystem: str
    name: str
    files: dict[str, int] = field(default_factory=dict)  # path -> first import line
    declared: list[dict[str, Any]] = field(default_factory=list)
    tech: dict[str, str] | None = None


@dataclass
class DependencyReport:
    internal: list[dict[str, Any]]  # {source, target, line, names}
    external: dict[str, ExternalPackage]
    unresolved: list[dict[str, Any]]
    services: dict[str, list[dict[str, Any]]]  # service name -> evidence [{path, line, via}]
    declared_unused: list[RepositoryDependency]


class _PyIndex:
    def __init__(self, paths: list[str]) -> None:
        self.by_module: dict[str, list[str]] = defaultdict(list)
        self.paths = set(paths)
        for p in paths:
            if not p.endswith(".py"):
                continue
            parts = p[:-3].split("/")
            if parts[-1] == "__init__":
                parts = parts[:-1]
            for i in range(len(parts)):
                self.by_module[".".join(parts[i:])].append(p)

    def resolve(self, module: str, importer: str) -> str | None:
        candidates = self.by_module.get(module)
        if not candidates:
            return None
        if len(candidates) == 1:
            return candidates[0]
        importer_parts = importer.split("/")
        return max(
            candidates, key=lambda c: sum(1 for a, b in zip(c.split("/"), importer_parts, strict=False) if a == b)
        )

    def resolve_relative(self, importer: str, level: int, module: str, name: str | None) -> str | None:
        base = dirname(importer).split("/") if dirname(importer) else []
        if level > 1:
            base = base[: max(0, len(base) - (level - 1))]
        parts = base + (module.split(".") if module else []) + ([name] if name else [])
        stem = "/".join(p for p in parts if p)
        for candidate in (f"{stem}.py", f"{stem}/__init__.py"):
            if candidate in self.paths:
                return candidate
        return None


def _resolve_js(spec: str, importer: str, paths: set[str]) -> str | None:
    if spec.startswith("."):
        base = normpath(f"{dirname(importer)}/{spec}") if dirname(importer) else normpath(spec)
        bases = [base]
    elif spec.startswith(("@/", "~/")):
        rest = spec[2:]
        bases = [f"src/{rest}", rest, f"app/{rest}"]
        # Monorepos: also try relative to the importer's package root (dir containing src/).
        m = re.match(r"^(.*?/)src/", importer)
        if m:
            bases.insert(0, f"{m.group(1)}src/{rest}")
    else:
        return None
    for b in bases:
        for ext in JS_RESOLVE_EXTS:
            if f"{b}{ext}" in paths:
                return f"{b}{ext}"
    return None


def analyse_dependencies(files: dict[str, AnalysedFile], declared: list[RepositoryDependency]) -> DependencyReport:
    paths = set(files)
    py_index = _PyIndex(list(paths))
    internal: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    external: dict[str, ExternalPackage] = {}
    services: dict[str, list[dict[str, Any]]] = defaultdict(list)

    declared_by_key: dict[tuple[str, str], list[RepositoryDependency]] = defaultdict(list)
    for d in declared:
        key_name = _norm_py(d.name) if d.ecosystem == "pypi" else d.name
        declared_by_key[(d.ecosystem, key_name)].append(d)

    def ext(ecosystem: str, name: str, path: str, line: int) -> None:
        pkg = external.setdefault(f"{ecosystem}:{name}", ExternalPackage(ecosystem, name))
        pkg.files.setdefault(path, line)

    index = RepoIndex(files)
    for path, f in files.items():
        a = f.analysis
        parser = a.get("parser", "")
        is_py = parser.startswith("python")
        is_js = parser in ("tree-sitter-ts", "tree-sitter-tsx", "tree-sitter-js")
        for imp in a.get("imports", []):
            module = imp.get("module") or ""
            line = imp.get("line") or 1
            if not is_py and not is_js:
                targets, external_pkg = resolve(parser, path, module, index)
                for t in targets:
                    if t != path:
                        internal.append(
                            {"source": path, "target": t, "line": line, "names": imp.get("names", []), "module": module}
                        )
                if external_pkg:
                    ext(external_pkg[0], external_pkg[1], path, line)
                continue
            if is_py:
                level = imp.get("level", 0) or 0
                if level:
                    targets = []
                    if module:
                        rel = py_index.resolve_relative(path, level, module, None)
                        if rel:
                            targets.append(rel)
                    for n in imp.get("names", []):
                        rel = py_index.resolve_relative(path, level, module, n)
                        if rel:
                            targets.append(rel)
                    if targets:
                        for t in dict.fromkeys(targets):
                            internal.append(
                                {
                                    "source": path,
                                    "target": t,
                                    "line": line,
                                    "names": imp.get("names", []),
                                    "module": module,
                                }
                            )
                    else:
                        unresolved.append({"source": path, "module": "." * level + module, "line": line})
                    continue
                target = py_index.resolve(module, path)
                if target is None:
                    for n in imp.get("names", []):
                        target = py_index.resolve(f"{module}.{n}", path)
                        if target:
                            break
                if target:
                    internal.append(
                        {
                            "source": path,
                            "target": target,
                            "line": line,
                            "names": imp.get("names", []),
                            "module": module,
                        }
                    )
                    continue
                top = module.split(".")[0]
                if not top or top in STDLIB:
                    continue
                dist = PY_IMPORTS.get(top) or PY_ALIASES.get(top) or top
                ext("pypi", _norm_py(dist), path, line)
            else:
                target = _resolve_js(module, path, paths)
                if target:
                    internal.append(
                        {
                            "source": path,
                            "target": target,
                            "line": line,
                            "names": imp.get("names", []),
                            "module": module,
                        }
                    )
                    continue
                if module.startswith((".", "@/", "~/")):
                    unresolved.append({"source": path, "module": module, "line": line})
                    continue
                package_name = js_package(module)
                if package_name:
                    ext("npm", package_name, path, line)
        for item in a.get("external", []):
            services[service_for_host(item["target"])].append(
                {"path": path, "line": item.get("line"), "via": item.get("via"), "cell": item.get("cell")}
            )

    used_keys = set()
    for pkg in external.values():
        pkg.declared = [
            {"manifest": d.manifest_path, "version": d.version_spec, "type": d.dependency_type}
            for d in declared_by_key.get((pkg.ecosystem, pkg.name), [])
        ]
        used_keys.add((pkg.ecosystem, pkg.name))
        tech = lookup(pkg.ecosystem, pkg.name)
        if tech:
            pkg.tech = {"name": tech.name, "category": tech.category}
            if tech.category in SERVICE_CATEGORIES:
                for path, line in list(pkg.files.items())[:10]:
                    services[tech.name].append({"path": path, "line": line, "via": f"import {pkg.name}", "cell": None})

    declared_unused = [d for (eco, name), ds in declared_by_key.items() if (eco, name) not in used_keys for d in ds]
    return DependencyReport(internal, external, unresolved, dict(services), declared_unused)
