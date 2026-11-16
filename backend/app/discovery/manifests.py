"""Dependency-manifest parsers. Data formats are parsed with json/tomllib;
line formats with regular expressions. setup.py is *not* executed — only its
literal install_requires list is read via ast.literal_eval."""

from __future__ import annotations

import ast
import json
import re
import tomllib
from dataclasses import dataclass, field
from posixpath import basename
from typing import Any


@dataclass(frozen=True)
class Dependency:
    ecosystem: str
    name: str
    version_spec: str | None
    manifest_path: str
    dependency_type: str = "runtime"


@dataclass
class ManifestResult:
    dependencies: list[Dependency] = field(default_factory=list)
    # Facts used for entry-point detection, e.g. {"scripts": {...}, "main": "..."}
    facts: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


_PEP508_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(.*)$")


def _norm_py(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pep508(spec: str, path: str, dep_type: str) -> Dependency | None:
    spec = spec.split(";")[0].split("#")[0].strip()
    if not spec or spec.startswith(("-", "git+", "http:", "https:", "file:", ".")):
        return None
    m = _PEP508_NAME.match(spec)
    if not m:
        return None
    version = m.group(3).strip() or None
    return Dependency("pypi", _norm_py(m.group(1)), version, path, dep_type)


def parse_package_json(path: str, text: str) -> ManifestResult:
    data = json.loads(text)
    if not isinstance(data, dict):
        return ManifestResult(error="package.json is not an object")
    deps: list[Dependency] = []
    for key, dep_type in (
        ("dependencies", "runtime"),
        ("devDependencies", "development"),
        ("peerDependencies", "peer"),
        ("optionalDependencies", "optional"),
    ):
        section = data.get(key)
        if isinstance(section, dict):
            for name, version in section.items():
                if isinstance(name, str):
                    deps.append(Dependency("npm", name, str(version)[:200] if version else None, path, dep_type))
    facts: dict[str, Any] = {}
    scripts = data.get("scripts")
    if isinstance(scripts, dict):
        facts["scripts"] = {str(k): str(v)[:300] for k, v in list(scripts.items())[:50]}
    for key in ("main", "module", "type"):
        if isinstance(data.get(key), str):
            facts[key] = data[key][:200]
    if isinstance(data.get("bin"), str):
        facts["bin"] = {data.get("name", "bin"): data["bin"]}
    elif isinstance(data.get("bin"), dict):
        facts["bin"] = {str(k): str(v) for k, v in list(data["bin"].items())[:20]}
    if "workspaces" in data:
        facts["workspaces"] = True
    return ManifestResult(deps, facts)


def parse_requirements(path: str, text: str) -> ManifestResult:
    dep_type = "development" if re.search(r"dev|test|lint", basename(path), re.I) else "runtime"
    deps = [d for line in text.splitlines() if (d := _pep508(line, path, dep_type))]
    return ManifestResult(deps)


def parse_pyproject(path: str, text: str) -> ManifestResult:
    data = tomllib.loads(text)
    deps: list[Dependency] = []
    facts: dict[str, Any] = {}
    project = data.get("project", {})
    if isinstance(project, dict):
        for spec in project.get("dependencies", []) or []:
            if isinstance(spec, str) and (d := _pep508(spec, path, "runtime")):
                deps.append(d)
        for group, specs in (project.get("optional-dependencies") or {}).items():
            dep_type = "development" if re.search(r"dev|test|lint|doc", group, re.I) else "optional"
            for spec in specs or []:
                if isinstance(spec, str) and (d := _pep508(spec, path, dep_type)):
                    deps.append(d)
        if isinstance(project.get("scripts"), dict):
            facts["scripts"] = {str(k): str(v) for k, v in project["scripts"].items()}
    for specs in (data.get("dependency-groups") or {}).values():
        for spec in specs or []:
            if isinstance(spec, str) and (d := _pep508(spec, path, "development")):
                deps.append(d)
    poetry = data.get("tool", {}).get("poetry", {}) if isinstance(data.get("tool"), dict) else {}
    if isinstance(poetry, dict):
        sections: list[tuple[Any, str]] = [
            (poetry.get("dependencies"), "runtime"),
            (poetry.get("dev-dependencies"), "development"),
        ]
        for group in (poetry.get("group") or {}).values():
            if isinstance(group, dict):
                sections.append((group.get("dependencies"), "development"))
        for section, dep_type in sections:
            if isinstance(section, dict):
                for name, version in section.items():
                    if name.lower() == "python":
                        continue
                    spec = (
                        version
                        if isinstance(version, str)
                        else (version.get("version") if isinstance(version, dict) else None)
                    )
                    deps.append(Dependency("pypi", _norm_py(name), spec, path, dep_type))
        if isinstance(poetry.get("scripts"), dict):
            facts.setdefault("scripts", {}).update({str(k): str(v) for k, v in poetry["scripts"].items()})
    return ManifestResult(deps, facts)


def parse_pipfile(path: str, text: str) -> ManifestResult:
    data = tomllib.loads(text)
    deps: list[Dependency] = []
    for key, dep_type in (("packages", "runtime"), ("dev-packages", "development")):
        for name, version in (data.get(key) or {}).items():
            spec = version if isinstance(version, str) else None
            deps.append(Dependency("pypi", _norm_py(name), None if spec == "*" else spec, path, dep_type))
    return ManifestResult(deps)


def parse_setup_py(path: str, text: str) -> ManifestResult:
    """Read literal install_requires=[...] without executing setup.py."""
    deps: list[Dependency] = []
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg in ("install_requires", "tests_require"):
            try:
                values = ast.literal_eval(node.value)
            except (ValueError, SyntaxError, TypeError):
                continue
            dep_type = "runtime" if node.arg == "install_requires" else "development"
            for spec in values if isinstance(values, (list, tuple)) else []:
                if isinstance(spec, str) and (d := _pep508(spec, path, dep_type)):
                    deps.append(d)
    return ManifestResult(deps)


_GO_REQ = re.compile(r"^\s*([\w.\-/~]+)\s+(v[\w.\-+]+)(\s*//\s*indirect)?", re.M)


def parse_go_mod(path: str, text: str) -> ManifestResult:
    deps: list[Dependency] = []
    in_block = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("require ("):
            in_block = True
            continue
        if in_block and stripped == ")":
            in_block = False
            continue
        candidate = stripped[len("require ") :] if stripped.startswith("require ") else (stripped if in_block else "")
        m = _GO_REQ.match(candidate)
        if m and not m.group(3):
            deps.append(Dependency("go", m.group(1), m.group(2), path))
    mod = re.search(r"^module\s+(\S+)", text, re.M)
    return ManifestResult(deps, {"module": mod.group(1)} if mod else {})


def parse_cargo(path: str, text: str) -> ManifestResult:
    data = tomllib.loads(text)
    deps: list[Dependency] = []
    for key, dep_type in (
        ("dependencies", "runtime"),
        ("dev-dependencies", "development"),
        ("build-dependencies", "build"),
    ):
        for name, version in (data.get(key) or {}).items():
            spec = (
                version if isinstance(version, str) else (version.get("version") if isinstance(version, dict) else None)
            )
            deps.append(Dependency("cargo", name, spec, path, dep_type))
    facts: dict[str, Any] = {}
    if isinstance(data.get("bin"), list):
        facts["bin"] = {b.get("name", "bin"): b.get("path", "") for b in data["bin"] if isinstance(b, dict)}
    return ManifestResult(deps, facts)


def parse_composer(path: str, text: str) -> ManifestResult:
    data = json.loads(text)
    deps: list[Dependency] = []
    for key, dep_type in (("require", "runtime"), ("require-dev", "development")):
        for name, version in (data.get(key) or {}).items():
            if name != "php" and not name.startswith("ext-"):
                deps.append(Dependency("composer", name, str(version), path, dep_type))
    return ManifestResult(deps)


_GEM = re.compile(r"""^\s*gem\s+['"]([^'"]+)['"](?:\s*,\s*['"]([^'"]+)['"])?""", re.M)


def parse_gemfile(path: str, text: str) -> ManifestResult:
    return ManifestResult([Dependency("rubygems", m.group(1), m.group(2), path) for m in _GEM.finditer(text)])


_PARSERS = {
    "package.json": parse_package_json,
    "pyproject.toml": parse_pyproject,
    "pipfile": parse_pipfile,
    "setup.py": parse_setup_py,
    "go.mod": parse_go_mod,
    "cargo.toml": parse_cargo,
    "composer.json": parse_composer,
    "gemfile": parse_gemfile,
}


def has_parser(path: str) -> bool:
    name = basename(path).lower()
    return name in _PARSERS or (name.startswith("requirements") and name.endswith((".txt", ".in")))


def parse_manifest(path: str, text: str) -> ManifestResult:
    name = basename(path).lower()
    parser = _PARSERS.get(name)
    if parser is None and name.startswith("requirements"):
        parser = parse_requirements
    if parser is None:
        return ManifestResult(error="no parser")
    try:
        return parser(path, text)
    except (ValueError, SyntaxError, TypeError, AttributeError, RecursionError, tomllib.TOMLDecodeError) as exc:
        return ManifestResult(error=f"could not parse {basename(path)}: {type(exc).__name__}")
