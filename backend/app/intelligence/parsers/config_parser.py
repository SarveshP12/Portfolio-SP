"""Engineering configuration with line numbers: package scripts, pyproject scripts and
tool config, Dockerfiles, compose files, GitHub Actions workflows and Makefiles.
Data formats are parsed with json/tomllib; line formats with regular expressions."""

from __future__ import annotations

import json
import re
import tomllib
from posixpath import basename
from typing import Any

from app.discovery.sensitive import redact
from app.intelligence.parsers.common import cap, new_analysis


def _line(text: str, pattern: str) -> int | None:
    m = re.search(pattern, text, re.M)
    return text.count("\n", 0, m.start()) + 1 if m else None


def _config(out: dict[str, Any], kind: str, name: str, value: str, line: int | None) -> None:
    out.setdefault("config", []).append({"kind": kind, "name": name[:120], "value": redact(value)[:300], "line": line})


def parse_package_json(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("JSON", "package-json")
    out["lines"] = source.count("\n") + 1
    try:
        data = json.loads(source)
    except ValueError:
        out["errors"].append("invalid JSON")
        return out
    if not isinstance(data, dict):
        return out
    for name, cmd in list((data.get("scripts") or {}).items())[:60]:
        _config(out, "script", str(name), str(cmd), _line(source, rf'^\s*"{re.escape(str(name))}"\s*:'))
    for key in ("main", "module", "type", "packageManager"):
        if isinstance(data.get(key), str):
            _config(out, key, key, data[key], _line(source, rf'^\s*"{key}"\s*:'))
    engines = data.get("engines")
    if isinstance(engines, dict):
        for k, v in engines.items():
            _config(out, "engine", str(k), str(v), _line(source, rf'^\s*"{re.escape(str(k))}"\s*:'))
    if "workspaces" in data:
        _config(out, "workspaces", "workspaces", json.dumps(data["workspaces"])[:200], _line(source, r'"workspaces"'))
    return cap(out)


def parse_pyproject(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("TOML", "pyproject")
    out["lines"] = source.count("\n") + 1
    try:
        data = tomllib.loads(source)
    except tomllib.TOMLDecodeError:
        out["errors"].append("invalid TOML")
        return out
    project = data.get("project") or {}
    if isinstance(project.get("requires-python"), str):
        _config(out, "engine", "python", project["requires-python"], _line(source, r"^requires-python"))
    for name, target in (project.get("scripts") or {}).items():
        _config(out, "console_script", name, str(target), _line(source, rf"^{re.escape(name)}\s*="))
    tool = data.get("tool") or {}
    for tool_name in ("pytest", "ruff", "mypy", "black", "poetry", "hatch", "setuptools", "uv", "coverage"):
        if tool_name in tool:
            _config(out, "tool", tool_name, f"[tool.{tool_name}]", _line(source, rf"^\[tool\.{tool_name}"))
    build = data.get("build-system") or {}
    if build.get("build-backend"):
        _config(out, "build_backend", "build-backend", str(build["build-backend"]), _line(source, r"^build-backend"))
    return cap(out)


def parse_dockerfile(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("Dockerfile", "dockerfile")
    out["lines"] = source.count("\n") + 1
    for i, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        word = line.split(" ", 1)[0].upper()
        if word in ("FROM", "CMD", "ENTRYPOINT", "EXPOSE", "WORKDIR", "RUN", "ENV", "ARG") and " " in line:
            value = line.split(" ", 1)[1]
            if word in ("ENV", "ARG"):
                value = re.split(r"[=\s]", value, maxsplit=1)[0]  # names only
            _config(out, word.lower(), word, value, i)
    out["config"] = out.get("config", [])[:80]
    return cap(out)


def parse_compose(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("YAML", "compose")
    out["lines"] = source.count("\n") + 1
    in_services = False
    for i, raw in enumerate(source.splitlines(), 1):
        if re.match(r"^services:\s*$", raw):
            in_services = True
            continue
        if in_services and re.match(r"^\S", raw):
            in_services = False
        m = re.match(r"^ {2}([A-Za-z0-9_.-]+):\s*$", raw)
        if in_services and m:
            _config(out, "service", m.group(1), m.group(1), i)
        m = re.match(r"^\s+image:\s*(\S+)", raw)
        if m:
            _config(out, "image", "image", m.group(1).strip("'\""), i)
        m = re.match(r"^\s+ports:\s*$", raw)
        if m:
            _config(out, "ports", "ports", "ports", i)
    return cap(out)


def parse_workflow(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("YAML", "github-actions")
    out["lines"] = source.count("\n") + 1
    m = re.search(r"^name:[ \t]*['\"]?(.+?)['\"]?[ \t]*$", source, re.M)
    if m:
        _config(out, "workflow_name", "name", m.group(1), source.count("\n", 0, m.start()) + 1)
    on = re.search(r"^(?:on|\"on\"|'on'|true):[ \t]*(.*)$", source, re.M)
    if on:
        line_no = source.count("\n", 0, on.start()) + 1
        inline = on.group(1).strip()
        if inline and not inline.startswith("#"):
            for trig in re.findall(r"[A-Za-z_]+", inline):
                _config(out, "trigger", trig, trig, line_no)
        else:
            for j, raw in enumerate(source[on.end() :].splitlines()[1:], line_no + 1):
                if raw and not raw.startswith((" ", "\t", "#")):
                    break
                tm = re.match(r"^ {1,4}([A-Za-z_]+):", raw)
                if tm:
                    _config(out, "trigger", tm.group(1), tm.group(1), j)
    in_jobs = False
    for i, raw in enumerate(source.splitlines(), 1):
        if raw.startswith("jobs:"):
            in_jobs = True
            continue
        if in_jobs:
            jm = re.match(r"^ {2}([A-Za-z0-9_-]+):\s*$", raw)
            if jm:
                _config(out, "job", jm.group(1), jm.group(1), i)
            rm = re.match(r"^\s+(?:-\s+)?run:\s*(.+)$", raw)
            if rm and rm.group(1).strip() not in ("|", ">"):
                _config(out, "run", "run", rm.group(1).strip(), i)
            um = re.match(r"^\s+(?:-\s+)?uses:\s*(\S+)", raw)
            if um:
                _config(out, "uses", "uses", um.group(1), i)
    out["config"] = out.get("config", [])[:120]
    return cap(out)


def parse_makefile(path: str, source: str) -> dict[str, Any]:
    out = new_analysis("Makefile", "makefile")
    out["lines"] = source.count("\n") + 1
    for i, raw in enumerate(source.splitlines(), 1):
        m = re.match(r"^([A-Za-z0-9_.-]+):(?!=)", raw)
        if m and not m.group(1).startswith("."):
            _config(out, "target", m.group(1), m.group(1), i)
    return cap(out)


def config_parser_for(path: str):  # noqa: ANN201 - returns a parser callable or None
    lower = path.lower()
    name = basename(lower)
    if name == "package.json":
        return parse_package_json
    if name == "pyproject.toml":
        return parse_pyproject
    if name.startswith("dockerfile") or name.endswith(".dockerfile"):
        return parse_dockerfile
    if re.match(r"^(docker-)?compose[^/]*\.ya?ml$", name):
        return parse_compose
    if lower.startswith(".github/workflows/") and name.endswith((".yml", ".yaml")):
        return parse_workflow
    if name in ("makefile", "justfile"):
        return parse_makefile
    return None
