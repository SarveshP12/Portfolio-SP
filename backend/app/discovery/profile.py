"""Builds a structured, evidence-backed profile of a repository.

Inputs are the classified file tree and the text of the (small, allowlisted)
files that were fetched. Every finding records the path(s) that support it;
nothing is inferred from the README.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from posixpath import basename, dirname
from typing import Any

from app.discovery.catalog import PY_IMPORTS, Tech, lookup
from app.discovery.classifier import Classified
from app.discovery.manifests import Dependency, ManifestResult, has_parser, parse_manifest
from app.discovery.python_ast import EntryPoint, PythonFileAnalysis, Route, analyse_python

PROFILE_VERSION = 1
MAX_EVIDENCE = 5


@dataclass(frozen=True)
class TreeFile:
    meta: Classified
    size: int
    sha: str | None


@dataclass
class Analysis:
    profile: dict[str, Any]
    dependencies: list[Dependency]
    warnings: list[str] = field(default_factory=list)


# -- file selection ----------------------------------------------------------

_CONFIG_FETCH = re.compile(
    r"(^|/)(dockerfile[^/]*|[^/]*\.dockerfile|docker-compose[^/]*\.ya?ml|compose\.ya?ml|procfile|vercel\.json|"
    r"netlify\.toml|fly\.toml|render\.yaml|next\.config\.[cm]?[jt]s|vite\.config\.[jt]s|alembic\.ini|"
    r"wrangler\.toml|serverless\.ya?ml|firebase\.json|app\.yaml|railway\.(json|toml))$",
    re.I,
)
_PY_PRIORITY = re.compile(
    r"(^|/)(main|app|server|wsgi|asgi|manage|__main__|urls|api|routes?|views|application)\.py$|"
    r"(^|/)(routers?|routes|api|endpoints|views|controllers)/[^/]+\.py$",
    re.I,
)
_JS_SERVER = re.compile(
    r"(^|/)(server|app|index|main)\.[cm]?[jt]s$|(^|/)(routes?|routers?|api|controllers)/[^/]+\.[cm]?[jt]s$", re.I
)


def _depth(path: str) -> int:
    return path.count("/")


def select_primary_files(files: list[TreeFile], max_file_bytes: int) -> list[TreeFile]:
    """Phase 1: manifests, deployment config, CI workflows, API definitions, README."""
    chosen: list[TreeFile] = []
    readme_taken = False
    for f in sorted(files, key=lambda f: (_depth(f.meta.path), f.meta.path)):
        m = f.meta
        if m.is_excluded or f.size > max_file_bytes or not f.sha:
            continue
        if (
            (m.category == "manifest" and has_parser(m.path))
            or m.category == "ci"
            or (m.category in ("deployment", "config") and _CONFIG_FETCH.search(m.path))
            or (m.category == "api_definition" and m.extension in (".json", ".yaml", ".yml"))
        ):
            chosen.append(f)
        elif m.category == "readme" and not readme_taken and _depth(m.path) == 0:
            chosen.append(f)
            readme_taken = True
    return chosen


def select_source_files(
    files: list[TreeFile], dependencies: list[Dependency], max_file_bytes: int, max_python: int, max_js: int = 25
) -> list[TreeFile]:
    """Phase 2: source files likely to declare routes or entry points."""
    dep_names = {d.name for d in dependencies}
    js_servers = bool(dep_names & {"express", "fastify", "koa", "hono", "@hono/node-server"})
    python: list[TreeFile] = []
    js: list[TreeFile] = []
    for f in files:
        m = f.meta
        if m.is_excluded or f.size > max_file_bytes or not f.sha or m.category == "test":
            continue
        if m.extension == ".py" and m.category in ("source", "schema", "config"):
            python.append(f)
        elif js_servers and m.extension in (".js", ".ts", ".mjs", ".cjs", ".mts") and _JS_SERVER.search(m.path):
            js.append(f)
    python.sort(key=lambda f: (0 if _PY_PRIORITY.search(f.meta.path) else 1, _depth(f.meta.path), f.meta.path))
    js.sort(key=lambda f: (_depth(f.meta.path), f.meta.path))
    return python[:max_python] + js[:max_js]


# -- helpers -----------------------------------------------------------------


class _Techs:
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def add(self, tech: Tech, path: str, via: str) -> None:
        item = self._items.setdefault(tech.name, {"name": tech.name, "category": tech.category, "evidence": []})
        ev = {"path": path, "via": via}
        if ev not in item["evidence"] and len(item["evidence"]) < MAX_EVIDENCE:
            item["evidence"].append(ev)

    def names(self) -> set[str]:
        return set(self._items)

    def as_list(self) -> list[dict[str, Any]]:
        return sorted(self._items.values(), key=lambda t: (t["category"], t["name"].lower()))


_FILE_TECH: list[tuple[re.Pattern[str], Tech]] = [
    (re.compile(r"(^|/)dockerfile[^/]*$|\.dockerfile$", re.I), Tech("Docker", "deployment")),
    (re.compile(r"(^|/)(docker-)?compose[^/]*\.ya?ml$", re.I), Tech("Docker Compose", "deployment")),
    (re.compile(r"(^|/)vercel\.json$", re.I), Tech("Vercel", "deployment")),
    (re.compile(r"(^|/)netlify\.toml$", re.I), Tech("Netlify", "deployment")),
    (re.compile(r"(^|/)fly\.toml$", re.I), Tech("Fly.io", "deployment")),
    (re.compile(r"(^|/)render\.yaml$", re.I), Tech("Render", "deployment")),
    (re.compile(r"(^|/)railway\.(json|toml)$", re.I), Tech("Railway", "deployment")),
    (re.compile(r"(^|/)procfile$", re.I), Tech("Procfile (Heroku-style)", "deployment")),
    (re.compile(r"(^|/)app\.yaml$", re.I), Tech("Google App Engine", "deployment")),
    (re.compile(r"(^|/)serverless\.ya?ml$", re.I), Tech("Serverless Framework", "deployment")),
    (re.compile(r"(^|/)wrangler\.toml$", re.I), Tech("Cloudflare Workers", "deployment")),
    (re.compile(r"(^|/)firebase\.json$", re.I), Tech("Firebase Hosting", "deployment")),
    (re.compile(r"\.tf$", re.I), Tech("Terraform", "deployment")),
    (re.compile(r"(^|/)chart\.yaml$", re.I), Tech("Helm", "deployment")),
    (re.compile(r"(^|/)(k8s|kubernetes)/[^/]+\.ya?ml$", re.I), Tech("Kubernetes", "deployment")),
    (re.compile(r"(^|/)kustomization\.yaml$", re.I), Tech("Kubernetes", "deployment")),
    (re.compile(r"^\.github/workflows/[^/]+\.ya?ml$", re.I), Tech("GitHub Actions", "ci")),
    (re.compile(r"(^|/)\.gitlab-ci\.yml$", re.I), Tech("GitLab CI", "ci")),
    (re.compile(r"(^|/)jenkinsfile$", re.I), Tech("Jenkins", "ci")),
    (re.compile(r"^\.circleci/", re.I), Tech("CircleCI", "ci")),
    (re.compile(r"(^|/)azure-pipelines\.yml$", re.I), Tech("Azure Pipelines", "ci")),
    (re.compile(r"(^|/)makefile$", re.I), Tech("Make", "build")),
    (re.compile(r"(^|/)schema\.prisma$", re.I), Tech("Prisma", "orm")),
    (re.compile(r"(^|/)supabase/(migrations/|config\.toml$)", re.I), Tech("Supabase", "database")),
    (re.compile(r"(^|/)alembic(\.ini$|/)", re.I), Tech("Alembic", "orm")),
    (re.compile(r"(^|/)drizzle\.config\.[jt]s$", re.I), Tech("Drizzle ORM", "orm")),
    (re.compile(r"(^|/)tailwind\.config\.[cm]?[jt]s$", re.I), Tech("Tailwind CSS", "styling")),
    (re.compile(r"(^|/)pytest\.ini$|(^|/)conftest\.py$", re.I), Tech("pytest", "testing")),
    (re.compile(r"(^|/)(jest)\.config\.[cm]?[jt]s$", re.I), Tech("Jest", "testing")),
    (re.compile(r"(^|/)vitest\.config\.[cm]?[jt]s$", re.I), Tech("Vitest", "testing")),
    (re.compile(r"(^|/)playwright\.config\.[cm]?[jt]s$", re.I), Tech("Playwright", "testing")),
    (re.compile(r"(^|/)cypress\.config\.[cm]?[jt]s$", re.I), Tech("Cypress", "testing")),
    (re.compile(r"\.ipynb$", re.I), Tech("Jupyter", "ai_ml")),
]

_COMPOSE_IMAGES: list[tuple[re.Pattern[str], Tech]] = [
    (
        re.compile(r"^(postgres|postgis/postgis|supabase/postgres|pgvector/pgvector|bitnami/postgresql)\b"),
        Tech("PostgreSQL", "database"),
    ),
    (re.compile(r"^(mysql|mariadb|bitnami/mysql)\b"), Tech("MySQL", "database")),
    (re.compile(r"^(mongo|bitnami/mongodb)\b"), Tech("MongoDB", "database")),
    (re.compile(r"^(redis|bitnami/redis|valkey/valkey)\b"), Tech("Redis", "database")),
    (re.compile(r"^qdrant/qdrant\b"), Tech("Qdrant", "database")),
    (re.compile(r"^(elasticsearch|docker\.elastic\.co/elasticsearch)"), Tech("Elasticsearch", "database")),
    (re.compile(r"^(rabbitmq|bitnami/rabbitmq)\b"), Tech("RabbitMQ", "integration")),
    (re.compile(r"^(nginx|caddy|traefik)\b"), Tech("Reverse proxy", "deployment")),
]

_JS_ROUTE = re.compile(
    r"""\b(app|router|server|api|fastify)\.(get|post|put|patch|delete|all|use)\(\s*(['"`])(/[^'"`]*)\3"""
)
_NEXT_ROUTE = re.compile(r"^(?:.*/)?(?:src/)?app/(.*/)?route\.[cm]?[jt]sx?$")
_NEXT_PAGES_API = re.compile(r"^(?:.*/)?(?:src/)?pages/api/(.+)\.[cm]?[jt]sx?$")
_NEXT_PAGE = re.compile(
    r"^(?:.*/)?(?:src/)?app/(.*/)?page\.[cm]?[jt]sx?$|^(?:.*/)?(?:src/)?pages/(?!api/)(?!_).+\.[jt]sx?$"
)


def _next_route_path(segment_dir: str | None) -> str:
    parts = [p for p in (segment_dir or "").strip("/").split("/") if p and not (p.startswith("(") and p.endswith(")"))]
    parts = [p for p in parts if not p.startswith("@")]
    return "/" + "/".join(parts)


def _dockerfile_facts(path: str, text: str) -> tuple[list[EntryPoint], list[str]]:
    entries: list[EntryPoint] = []
    bases: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        upper = line.upper()
        if upper.startswith("FROM "):
            image = line.split()[1] if len(line.split()) > 1 else ""
            if image and not image.startswith("$"):
                bases.append(image[:120])
        elif upper.startswith(("CMD ", "ENTRYPOINT ")):
            kind = "container entrypoint" if upper.startswith("ENTRYPOINT") else "container command"
            entries.append(EntryPoint(kind, path, line.split(None, 1)[1][:200], lineno))
    return entries, bases


def _workflow_facts(path: str, text: str) -> dict[str, Any]:
    name_m = re.search(r"^name:[ \t]*['\"]?(.+?)['\"]?[ \t]*$", text, re.M)
    triggers: list[str] = []
    on_m = re.search(r"^(?:on|\"on\"|'on'|true):[ \t]*(.*)$", text, re.M)
    if on_m:
        inline = on_m.group(1).strip()
        if inline.startswith("["):
            triggers = [t.strip(" '\"") for t in inline.strip("[]").split(",") if t.strip()]
        elif inline and not inline.startswith("#"):
            triggers = [inline.strip("'\"")]
        else:
            block = text[on_m.end() :]
            for line in block.splitlines():
                if line and not line.startswith((" ", "\t", "#")):
                    break
                km = re.match(r"^ {1,4}([A-Za-z_]+):", line)
                if km:
                    triggers.append(km.group(1))
    jobs = re.findall(r"^ {2}([A-Za-z0-9_-]+):\s*$", text.split("\njobs:", 1)[1], re.M) if "\njobs:" in text else []
    return {
        "path": path,
        "name": name_m.group(1)[:120] if name_m else basename(path),
        "triggers": triggers[:10],
        "jobs": jobs[:20],
    }


def _compose_images(text: str) -> list[str]:
    return [m.group(1).strip("'\"")[:120] for m in re.finditer(r"^\s*image:\s*(\S+)", text, re.M)]


# -- main --------------------------------------------------------------------


def analyse(
    files: list[TreeFile],
    contents: dict[str, str],
    github_languages: dict[str, int],
    commit_sha: str | None,
) -> Analysis:
    techs = _Techs()
    warnings: list[str] = []
    dependencies: list[Dependency] = []
    manifests: dict[str, ManifestResult] = {}
    api_entries: list[dict[str, Any]] = []
    app_entries: list[dict[str, Any]] = []
    ci: list[dict[str, Any]] = []

    paths = [f.meta.path for f in files]
    by_category: Counter[str] = Counter(f.meta.category for f in files)

    # 1. File-presence evidence
    for path in paths:
        for pattern, tech in _FILE_TECH:
            if pattern.search(path):
                techs.add(tech, path, "file")

    # 2. Manifests
    for f in files:
        if f.meta.category == "manifest" and f.meta.path in contents and has_parser(f.meta.path):
            result = parse_manifest(f.meta.path, contents[f.meta.path])
            manifests[f.meta.path] = result
            if result.error:
                warnings.append(f"{f.meta.path}: {result.error}")
                continue
            dependencies.extend(result.dependencies)
            for dep in result.dependencies:
                known = lookup(dep.ecosystem, dep.name)
                if known:
                    techs.add(known, dep.manifest_path, f"{dep.ecosystem} dependency")
    for path in paths:
        name = basename(path).lower()
        if name in ("pom.xml", "build.gradle", "build.gradle.kts"):
            techs.add(Tech("Maven" if name == "pom.xml" else "Gradle", "build"), path, "file")
        if name == "go.mod":
            techs.add(Tech("Go modules", "build"), path, "file")

    # 3. Python AST
    py_results: list[PythonFileAnalysis] = []
    for f in files:
        if f.meta.extension == ".py" and f.meta.path in contents:
            res = analyse_python(f.meta.path, contents[f.meta.path])
            if res.error:
                warnings.append(f"{f.meta.path}: Python parse failed ({res.error})")
                continue
            py_results.append(res)
            for mod in res.imports:
                pkg = PY_IMPORTS.get(mod)
                imported = lookup("pypi", pkg) if pkg else None
                if imported:
                    techs.add(imported, f.meta.path, "python import")
            for route in res.routes:
                api_entries.append(_route_dict(route, "python ast"))
            for ep in res.entry_points:
                app_entries.append(_entry_dict(ep, "python ast"))

    # 4. JS/TS server routes (pattern match on fetched server files)
    for f in files:
        if f.meta.extension in (".js", ".ts", ".mjs", ".cjs", ".mts") and f.meta.path in contents:
            source = contents[f.meta.path]
            for jm in _JS_ROUTE.finditer(source):
                if jm.group(2) == "use":
                    continue
                api_entries.append(
                    {
                        "kind": "http_route",
                        "framework": "Node.js HTTP",
                        "method": jm.group(2).upper(),
                        "path": jm.group(4)[:200],
                        "file": f.meta.path,
                        "line": source.count("\n", 0, jm.start()) + 1,
                        "detected_by": "pattern",
                    }
                )
            if re.search(r"\.listen\(", source):
                app_entries.append(
                    {
                        "kind": "HTTP server",
                        "file": f.meta.path,
                        "detail": ".listen(...)",
                        "line": None,
                        "detected_by": "pattern",
                    }
                )

    # 5. Framework file conventions
    next_pages = 0
    for path in paths:
        if m := _NEXT_ROUTE.match(path):
            api_entries.append(
                {
                    "kind": "route_handler",
                    "framework": "Next.js",
                    "method": "ANY",
                    "path": _next_route_path(m.group(1)),
                    "file": path,
                    "line": None,
                    "detected_by": "file convention",
                }
            )
        elif pm := _NEXT_PAGES_API.match(path):
            api_entries.append(
                {
                    "kind": "api_route",
                    "framework": "Next.js",
                    "method": "ANY",
                    "path": "/api/" + re.sub(r"/?index$", "", pm.group(1)),
                    "file": path,
                    "line": None,
                    "detected_by": "file convention",
                }
            )
        elif _NEXT_PAGE.match(path):
            next_pages += 1
        name = basename(path).lower()
        if re.match(r"^(src/)?app/layout\.[jt]sx?$", path):
            app_entries.append(
                {
                    "kind": "Next.js App Router root",
                    "file": path,
                    "detail": "root layout",
                    "line": None,
                    "detected_by": "file convention",
                }
            )
        if name == "main.go" and ("/cmd/" in f"/{path}" or "/" not in path):
            app_entries.append(
                {
                    "kind": "Go main package",
                    "file": path,
                    "detail": "main.go",
                    "line": None,
                    "detected_by": "file convention",
                }
            )
        if path in ("src/main.rs",) or re.match(r"^src/bin/[^/]+\.rs$", path):
            app_entries.append(
                {
                    "kind": "Rust binary",
                    "file": path,
                    "detail": basename(path),
                    "line": None,
                    "detected_by": "file convention",
                }
            )
        if re.match(r"^(src/)?(main|index)\.(tsx|jsx)$", path):
            app_entries.append(
                {
                    "kind": "SPA entry",
                    "file": path,
                    "detail": basename(path),
                    "line": None,
                    "detected_by": "file convention",
                }
            )

    # 6. Manifest facts → entry points
    for path, result in manifests.items():
        facts = result.facts
        for key in ("main", "module"):
            if key in facts:
                app_entries.append(
                    {
                        "kind": f"package {key}",
                        "file": path,
                        "detail": facts[key],
                        "line": None,
                        "detected_by": "manifest",
                    }
                )
        for name, target in (facts.get("bin") or {}).items():
            app_entries.append(
                {
                    "kind": "CLI binary",
                    "file": path,
                    "detail": f"{name} → {target}",
                    "line": None,
                    "detected_by": "manifest",
                }
            )
        scripts = facts.get("scripts") or {}
        for script in ("start", "dev", "serve"):
            if script in scripts:
                app_entries.append(
                    {
                        "kind": f"script: {script}",
                        "file": path,
                        "detail": scripts[script],
                        "line": None,
                        "detected_by": "manifest",
                    }
                )
        if basename(path).lower() == "pyproject.toml":
            for name, target in scripts.items():
                app_entries.append(
                    {
                        "kind": "console script",
                        "file": path,
                        "detail": f"{name} = {target}",
                        "line": None,
                        "detected_by": "manifest",
                    }
                )

    # 7. Deployment / CI config contents
    deployment_files: list[dict[str, Any]] = []
    for f in files:
        path = f.meta.path
        text = contents.get(path)
        lower = basename(path).lower()
        record: dict[str, Any] | None = {"path": path} if f.meta.category == "deployment" else None
        if record is not None:
            deployment_files.append(record)
        if text is None:
            continue
        if lower.startswith("dockerfile") or lower.endswith(".dockerfile"):
            entries, bases = _dockerfile_facts(path, text)
            app_entries.extend(_entry_dict(e, "dockerfile") for e in entries)
            if bases and record is not None:
                record["base_images"] = bases[:5]
        elif re.match(r"(docker-)?compose[^/]*\.ya?ml$", lower):
            for image in _compose_images(text):
                for pattern, tech in _COMPOSE_IMAGES:
                    if pattern.search(image):
                        techs.add(tech, path, "compose service")
        elif lower == "procfile":
            for lineno, line in enumerate(text.splitlines(), 1):
                if ":" in line and not line.startswith("#"):
                    proc, cmd = line.split(":", 1)
                    app_entries.append(
                        {
                            "kind": f"process: {proc.strip()}",
                            "file": path,
                            "detail": cmd.strip()[:200],
                            "line": lineno,
                            "detected_by": "procfile",
                        }
                    )
        if f.meta.category == "ci" and path.lower().startswith(".github/workflows/"):
            ci.append(_workflow_facts(path, text))
        elif f.meta.category == "ci":
            ci.append({"path": path, "name": basename(path), "triggers": [], "jobs": []})
    for f in files:
        if f.meta.category == "ci" and not any(c["path"] == f.meta.path for c in ci):
            ci.append(
                {
                    "path": f.meta.path,
                    "name": basename(f.meta.path),
                    "triggers": [],
                    "jobs": [],
                    "note": "not inspected",
                }
            )

    # 8. Languages (GitHub byte counts + local file counts)
    file_counts: Counter[str] = Counter(f.meta.language for f in files if f.meta.language and not f.meta.is_excluded)
    total_bytes = sum(github_languages.values()) or 0
    languages = [
        {
            "name": name,
            "bytes": b,
            "percentage": round(100 * b / total_bytes, 2) if total_bytes else 0.0,
            "files": file_counts.get(name, 0),
            "source": "github",
        }
        for name, b in sorted(github_languages.items(), key=lambda kv: -kv[1])
    ]
    for name, count in file_counts.most_common():
        if name not in github_languages and name not in ("Markdown", "JSON", "YAML", "TOML", "XML", "MDX"):
            languages.append({"name": name, "bytes": None, "percentage": None, "files": count, "source": "extension"})

    # 9. Tests, database artifacts, docs, API definitions
    test_files = [p for p, f in zip(paths, files, strict=True) if f.meta.category == "test"]
    test_dirs = sorted({p.split("/")[0] for p in test_files if "/" in p})[:20]
    migrations = Counter(dirname(f.meta.path) for f in files if f.meta.category == "migration")
    schemas = [f.meta.path for f in files if f.meta.category == "schema"][:50]
    if migrations and not techs.names() & {"PostgreSQL", "MySQL", "SQLite", "Supabase", "MongoDB"}:
        sql_mig = [d for d in migrations if any(p.startswith(d + "/") and p.endswith(".sql") for p in paths)]
        if sql_mig:
            warnings.append("SQL migrations found but no database driver was declared in a parsed manifest.")

    readme = next((f.meta.path for f in files if f.meta.category == "readme" and "/" not in f.meta.path), None)
    profile: dict[str, Any] = {
        "version": PROFILE_VERSION,
        "commit_sha": commit_sha,
        "summary": {
            "files_total": len(files),
            "by_category": dict(sorted(by_category.items())),
            "top_level": sorted({p.split("/")[0] + ("/" if "/" in p else "") for p in paths})[:60],
            "manifests": sorted(manifests),
            "next_pages": next_pages,
        },
        "languages": languages,
        "technologies": techs.as_list(),
        "api_entry_points": _dedupe(api_entries, ("framework", "method", "path", "file"))[:300],
        "app_entry_points": _dedupe(app_entries, ("kind", "file", "detail"))[:100],
        "api_definitions": [f.meta.path for f in files if f.meta.category == "api_definition"][:50],
        "database": {
            "migrations": [{"directory": d or "/", "files": n} for d, n in migrations.most_common(20)],
            "schemas": schemas,
        },
        "tests": {
            "files": len(test_files),
            "directories": test_dirs,
            "frameworks": sorted(t["name"] for t in techs.as_list() if t["category"] == "testing"),
        },
        "ci": ci[:30],
        "deployment": deployment_files[:50],
        "documentation": {
            "readme": readme,
            "files": sum(1 for f in files if f.meta.category == "documentation"),
        },
        "notes": warnings[:50],
    }
    return Analysis(profile, _dedupe_deps(dependencies), warnings)


def _route_dict(route: Route, detected_by: str) -> dict[str, Any]:
    return {
        "kind": "http_route",
        "framework": route.framework,
        "method": route.method,
        "path": route.path[:200],
        "handler": route.handler,
        "file": route.file,
        "line": route.line,
        "detected_by": detected_by,
    }


def _entry_dict(ep: EntryPoint, detected_by: str) -> dict[str, Any]:
    return {"kind": ep.kind, "file": ep.file, "detail": ep.detail, "line": ep.line, "detected_by": detected_by}


def _dedupe(items: list[dict[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    seen: set[tuple[Any, ...]] = set()
    out = []
    for item in items:
        k = tuple(item.get(key) for key in keys)
        if k not in seen:
            seen.add(k)
            out.append(item)
    return out


def _dedupe_deps(deps: list[Dependency]) -> list[Dependency]:
    seen: dict[tuple[str, str, str, str], Dependency] = {}
    for d in deps:
        seen.setdefault((d.manifest_path, d.ecosystem, d.name, d.dependency_type), d)
    return list(seen.values())
