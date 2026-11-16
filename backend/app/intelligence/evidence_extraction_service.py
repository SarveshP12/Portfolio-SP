"""evidence_extraction_service — citable facts.

Every fact is a short, deterministic statement derived from analysis output,
pinned to a source (file + symbol/section + line range + commit SHA). The
documentation generator — deterministic or LLM — may only make claims that
cite these facts. Fact IDs are content hashes, so an unchanged fact keeps the
same ID across versions.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from posixpath import dirname
from typing import Any

from app.intelligence.architecture_analysis_service import ArchitectureModel
from app.intelligence.code_analysis_service import AnalysedFile
from app.intelligence.dependency_analysis_service import DependencyReport
from app.models import GitHubRepository, RepositoryDependency, RepositoryMetadata

README_PARAGRAPHS = 10
MAX_SYMBOL_FACTS = 80
MAX_DIRECTORY_FACTS = 60


@dataclass
class Fact:
    id: str
    topic: str
    text: str
    source: str  # code | config | manifest | readme | metadata | structure
    path: str | None = None
    symbol: str | None = None
    start: int | None = None
    end: int | None = None
    cell: int | None = None
    data: dict[str, Any] = field(default_factory=dict)

    def evidence(self, commit_sha: str | None) -> dict[str, Any]:
        return {
            "fact_id": self.id,
            "path": self.path,
            "symbol": self.symbol,
            "start_line": self.start,
            "end_line": self.end,
            "cell": self.cell,
            "commit_sha": commit_sha,
            "source": self.source,
        }

    def prompt_view(self) -> dict[str, Any]:
        loc = self.path or "(GitHub metadata)"
        if self.start:
            loc += f":{self.start}" + (f"-{self.end}" if self.end and self.end != self.start else "")
        if self.cell is not None:
            loc += f" (cell {self.cell})"
        return {"id": self.id, "source": self.source, "where": loc, "fact": self.text}


@dataclass
class FactSheet:
    commit_sha: str | None
    repo_full_name: str
    facts: list[Fact] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.by_id: dict[str, Fact] = {}
        self.by_topic: dict[str, list[Fact]] = defaultdict(list)

    def add(
        self,
        topic: str,
        text: str,
        source: str,
        *,
        path: str | None = None,
        symbol: str | None = None,
        start: int | None = None,
        end: int | None = None,
        cell: int | None = None,
        **data: Any,
    ) -> Fact:
        raw = f"{topic}|{path}|{symbol}|{start}|{end}|{cell}|{text}"
        fid = "F" + hashlib.sha1(raw.encode()).hexdigest()[:10]  # noqa: S324 - identifier, not security
        if fid in self.by_id:
            return self.by_id[fid]
        fact = Fact(fid, topic, text[:600], source, path, symbol, start, end, cell, data)
        self.facts.append(fact)
        self.by_id[fid] = fact
        self.by_topic[topic].append(fact)
        return fact

    def topic(self, *topics: str) -> list[Fact]:
        return [f for t in topics for f in self.by_topic.get(t, [])]


def _code(name: str) -> str:
    return f"`{name}`"


def _readme_paragraphs(excerpt: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    lines = excerpt.splitlines()
    buf: list[str] = []
    start = 0
    in_code = False

    def flush() -> None:
        text = " ".join(s.strip() for s in buf).strip()
        if len(text) >= 40 and not text.startswith(("![", "[![", "<img", "<p align", "|")):
            out.append((start + 1, re.sub(r"\s+", " ", text)[:500]))

    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line.strip() or line.lstrip().startswith("#"):
            if buf:
                flush()
                buf = []
            if line.lstrip().startswith("#") and len(line.strip("# ").strip()) > 2:
                out.append((i + 1, "Heading: " + line.strip("# ").strip()[:120]))
            continue
        if not buf:
            start = i
        buf.append(line)
    if buf:
        flush()
    return out[: README_PARAGRAPHS * 2]


def extract_facts(
    repo: GitHubRepository,
    meta: RepositoryMetadata | None,
    languages: dict[str, float],
    declared: list[RepositoryDependency],
    files: dict[str, AnalysedFile],
    deps: DependencyReport,
    arch: ArchitectureModel,
    commit_sha: str | None,
    repo_files: list[tuple[str, str]] | None = None,
) -> FactSheet:
    sheet = FactSheet(commit_sha, repo.full_name)
    profile = (meta.profile if meta else None) or {}

    # -- Repository structure facts from the scan's file listing --
    config_count = 0
    for path, category in sorted(repo_files or []):
        if category == "manifest":
            sheet.add("manifest", f"Dependency manifest {path}", "manifest", path=path)
        elif category == "lockfile":
            sheet.add("lockfile", f"Lockfile {path}", "manifest", path=path)
        elif category == "config" and config_count < 40 and path.count("/") <= 2:
            config_count += 1
            sheet.add("config_file", f"Configuration file {path}", "config", path=path)

    # -- GitHub metadata and README (author-stated; never treated as implementation) --
    if repo.description:
        sheet.add("metadata", f'GitHub repository description: "{repo.description}"', "metadata", symbol="description")
    if repo.topics:
        sheet.add("metadata", "GitHub topics: " + ", ".join(repo.topics), "metadata", symbol="topics")
    if meta and meta.homepage:
        sheet.add("metadata", f"GitHub homepage URL is set to {meta.homepage}", "metadata", symbol="homepage")
    for name, pct in sorted(languages.items(), key=lambda kv: -kv[1]):
        sheet.add(
            "language",
            f"{name} accounts for {pct:.1f}% of repository bytes (GitHub language statistics)",
            "metadata",
            symbol="languages",
            language=name,
            percentage=pct,
        )
    if meta and meta.readme_excerpt and meta.readme_path:
        for line, para in _readme_paragraphs(meta.readme_excerpt):
            sheet.add(
                "readme", f'README states: "{para}"', "readme", path=meta.readme_path, symbol="README", start=line
            )

    # -- Technologies detected by the scan (manifest / file / import evidence) --
    for tech in profile.get("technologies", []):
        ev = (tech.get("evidence") or [{}])[0]
        others = ", ".join(e["path"] for e in tech.get("evidence", [])[1:4])
        sheet.add(
            "technology",
            f"{tech['name']} ({tech['category']}) detected via {ev.get('via', 'file')} in "
            f"{ev.get('path')}" + (f"; also {others}" if others else ""),
            "manifest" if "dependency" in str(ev.get("via")) else "code",
            path=ev.get("path"),
            name=tech["name"],
            category=tech["category"],
        )

    # -- Dependencies: declared vs actually imported --
    for pkg in sorted(deps.external.values(), key=lambda p: -len(p.files)):
        decl = pkg.declared[0] if pkg.declared else None
        sample = ", ".join(list(pkg.files)[:3])
        first_path, first_line = next(iter(pkg.files.items()))
        text = (
            f"Package {_code(pkg.name)} ({pkg.ecosystem}) is imported in {len(pkg.files)} analysed file(s), "
            f"e.g. {sample}"
        )
        if decl:
            text += f"; declared in {decl['manifest']} ({decl['type']}, {decl['version'] or 'unpinned'})"
        else:
            text += "; not declared in any parsed manifest"
        sheet.add(
            "dependency",
            text,
            "code",
            path=first_path,
            start=first_line,
            name=pkg.name,
            ecosystem=pkg.ecosystem,
            files=len(pkg.files),
            declared=bool(decl),
            version=decl["version"] if decl else None,
            dependency_type=decl["type"] if decl else None,
            manifest=decl["manifest"] if decl else None,
            tech=pkg.tech,
        )
    for unused in deps.declared_unused[:80]:
        sheet.add(
            "dependency_unused",
            f"Package {_code(unused.name)} is declared in {unused.manifest_path} "
            f"({unused.dependency_type}) but not imported by any analysed source file",
            "manifest",
            path=unused.manifest_path,
            name=unused.name,
            ecosystem=unused.ecosystem,
            version=unused.version_spec,
            dependency_type=unused.dependency_type,
        )

    # -- Directories / modules --
    by_dir: dict[str, list[str]] = defaultdict(list)
    for path in files:
        parts = path.split("/")
        key = "/".join(parts[:2]) if len(parts) > 2 else (parts[0] if len(parts) > 1 else ".")
        by_dir[key].append(path)
    for dname, paths in sorted(by_dir.items(), key=lambda kv: -len(kv[1]))[:MAX_DIRECTORY_FACTS]:
        layer_counts = Counter(arch.layers.get(p, "other") for p in paths)
        syms = Counter(s["kind"] for p in paths for s in files[p].analysis.get("symbols", []))
        endpoints = sum(len(files[p].analysis.get("endpoints", [])) for p in paths)
        entities = sum(len(files[p].analysis.get("entities", [])) for p in paths)
        langs = Counter(files[p].language for p in paths if files[p].language)
        top = sorted(paths, key=lambda p: -arch.file_fan_in.get(p, 0))[:4]
        parts_txt = ", ".join(
            f"{n} {k}{'es' if k == 'class' and n != 1 else '' if n == 1 else 's'}" for k, n in syms.most_common()
        )
        text = (
            f"Directory {_code(dname + '/' if dname != '.' else '(repository root)')} contains {len(paths)} analysed "
            f"file(s) ({', '.join(f'{lang}' for lang, _ in langs.most_common(3)) or 'mixed'}); layers: "
            f"{', '.join(f'{k} {v}' for k, v in layer_counts.most_common())}"
        )
        if parts_txt:
            text += f"; defines {parts_txt}"
        if endpoints:
            text += f"; declares {endpoints} HTTP endpoint(s)"
        if entities:
            text += f"; defines {entities} data model(s)"
        text += f"; most-imported files: {', '.join(top)}"
        sheet.add(
            "directory",
            text,
            "structure",
            path=dname,
            files=len(paths),
            layers=dict(layer_counts),
            symbols=dict(syms),
            endpoints=endpoints,
            entities=entities,
        )
    for mdep in arch.module_deps[:40]:
        sheet.add(
            "module_dependency",
            f"Module {_code(mdep['source'])} imports from {_code(mdep['target'])} "
            f"({mdep['imports']} import statement(s))",
            "code",
            path=mdep["source"],
            from_module=mdep["source"],
            to_module=mdep["target"],
            imports=mdep["imports"],
        )

    # -- Important modules (highest fan-in) --
    for path, n in arch.file_fan_in.most_common(25):
        f = files.get(path)
        if not f:
            continue
        doc = f.analysis.get("module_doc")
        sheet.add(
            "important_module",
            f"{_code(path)} is imported by {n} other analysed file(s)"
            + (f'; module docstring: "{doc}"' if doc else ""),
            "code",
            path=path,
            start=1,
            end=f.analysis.get("lines"),
            fan_in=n,
        )

    # -- Key symbols (graph degree, documented classes, components, handlers) --
    nodes = arch.graph.nodes
    ranked = sorted(
        (k for k, n in nodes.items() if n["kind"] in ("class", "function", "method", "component")),
        key=lambda k: (-arch.symbol_degree.get(k, 0), nodes[k]["file_path"] or ""),
    )
    chosen = ranked[:MAX_SYMBOL_FACTS]
    for k in chosen:
        node = nodes[k]
        props = node["properties"]
        sig = node["name"]
        if props.get("bases"):
            sig += f"({', '.join(props['bases'])})"
        text = f"{node['kind'].capitalize()} {_code(sig)} defined in {node['file_path']}"
        refs = arch.symbol_degree.get(k, 0)
        if refs:
            text += f"; {refs} resolved call/import/inheritance/route relationship(s)"
        if props.get("doc"):
            text += f'; docstring: "{props["doc"]}"'
        sheet.add(
            "symbol",
            text,
            "code",
            path=node["file_path"],
            symbol=node["name"],
            start=node["start"],
            end=node["end"],
            cell=props.get("cell"),
            kind=node["kind"],
            degree=refs,
        )

    # -- Per-file extracted items --
    for path, f in sorted(files.items()):
        a = f.analysis
        for ep in a.get("endpoints", []):
            sheet.add(
                "endpoint",
                f"{ep['method']} {ep['path']} is declared in {path} ({ep.get('framework')}), "
                f"handler {_code(ep.get('handler') or '?')}",
                "code",
                path=path,
                symbol=ep.get("handler"),
                start=ep.get("line"),
                end=ep.get("line"),
                method=ep["method"],
                route=ep["path"],
                framework=ep.get("framework"),
            )
        for e in a.get("entities", []):
            fields_txt = ", ".join(f"{fld['name']}: {fld['type']}" for fld in e.get("fields", [])[:12])
            label = {
                "orm": "ORM model",
                "django": "Django model",
                "sql": "SQL table",
                "prisma": "Prisma model",
                "mongoose": "Mongoose model",
                "schema": "data schema",
                "settings": "settings class",
            }.get(e.get("kind"), "data model")
            text = f"{label.capitalize()} {_code(e['name'])}"
            if e.get("table") and e["table"] != e["name"]:
                text += f" (table {_code(e['table'])})"
            text += f" defined in {path}"
            if fields_txt:
                text += f" with fields {fields_txt}"
            if e.get("references"):
                text += f"; references {', '.join(e['references'])}"
            topic = "settings" if e.get("kind") == "settings" else "schema" if e.get("kind") == "schema" else "entity"
            sheet.add(
                topic,
                text,
                "code",
                path=path,
                symbol=e["name"],
                start=e.get("start"),
                end=e.get("end"),
                name=e["name"],
                table=e.get("table"),
                orm=e.get("kind"),
                fields=e.get("fields", []),
            )
        for acc in a.get("data_access", [])[:30]:
            sheet.add(
                "data_access",
                f"{_code(acc.get('caller') or path)} {'writes to' if acc['op'] == 'write' else 'reads from'} "
                f"{_code(str(acc['target']))} via {_code(acc.get('via') or '?')}",
                "code",
                path=path,
                symbol=acc.get("caller"),
                start=acc.get("line"),
                end=acc.get("line"),
                cell=acc.get("cell"),
                op=acc["op"],
                target=acc["target"],
            )
        for env in a.get("env_vars", []):
            how = (
                "declared in env template"
                if env.get("template")
                else ("inferred from settings field" if env.get("inferred") else "read in code")
            )
            sheet.add(
                "env_var",
                f"Environment variable {_code(env['name'])} is {how} in {path}",
                "config" if env.get("template") else "code",
                path=path,
                start=env.get("line"),
                end=env.get("line"),
                name=env["name"],
                how=how,
            )
        for mk in a.get("markers", []):
            sheet.add(
                mk["kind"],
                f"{mk['detail']} ({path}, in {_code(mk.get('symbol') or '<module>')})",
                "code",
                path=path,
                symbol=mk.get("symbol"),
                start=mk.get("line"),
                end=mk.get("line"),
                cell=mk.get("cell"),
            )
        tests = a.get("tests", [])
        if tests:
            sheet.add(
                "test",
                f"{path} defines {len(tests)} test case(s), e.g. " + ", ".join(_code(t["name"]) for t in tests[:4]),
                "code",
                path=path,
                start=tests[0].get("line"),
                count=len(tests),
            )
        for c in a.get("config", []):
            parser = a.get("parser")
            topic = {
                "package-json": "script" if c["kind"] == "script" else "package_config",
                "pyproject": "pyproject",
                "dockerfile": "docker",
                "compose": "compose",
                "github-actions": "ci",
                "makefile": "make_target",
            }.get(parser or "", "config")
            label = {
                "script": f"npm script {_code(c['name'])} runs {_code(c['value'])}",
                "console_script": f"console script {_code(c['name'])} → {_code(c['value'])}",
                "tool": f"tool configuration {_code(c['value'])}",
                "engine": f"runtime requirement {c['name']} {c['value']}",
                "trigger": f"workflow trigger {_code(c['value'])}",
                "job": f"workflow job {_code(c['value'])}",
                "run": f"workflow step runs {_code(c['value'])}",
                "uses": f"workflow step uses {_code(c['value'])}",
                "workflow_name": f'workflow named "{c["value"]}"',
                "target": f"make target {_code(c['value'])}",
                "service": f"compose service {_code(c['value'])}",
                "image": f"container image {_code(c['value'])}",
            }.get(c["kind"], f"{c['kind'].upper() if parser == 'dockerfile' else c['kind']} {_code(c['value'])}")
            sheet.add(
                topic,
                f"{label} ({path})",
                "config",
                path=path,
                start=c.get("line"),
                end=c.get("line"),
                kind=c["kind"],
                name=c["name"],
                value=c["value"],
            )

    # -- External services (packages + outbound hosts) --
    for service, uses in deps.services.items():
        u = uses[0]
        sheet.add(
            "external_service",
            f"{service} is used: {u.get('via')} in {u['path']}"
            + (f" (+{len(uses) - 1} more reference(s))" if len(uses) > 1 else ""),
            "code",
            path=u["path"],
            start=u.get("line"),
            end=u.get("line"),
            cell=u.get("cell"),
            service=service,
            uses=len(uses),
        )

    # -- Scan profile: CI, deployment files, app entry points --
    for dep_file in profile.get("deployment", []):
        sheet.add(
            "deployment_file",
            f"Deployment/infrastructure file {dep_file['path']}"
            + (f" (base images: {', '.join(dep_file['base_images'])})" if dep_file.get("base_images") else ""),
            "config",
            path=dep_file["path"],
        )
    for ep in profile.get("app_entry_points", []):
        sheet.add(
            "entry_point",
            f"Entry point ({ep['kind']}): {_code(ep['detail'])} in {ep['file']}",
            "config" if ep.get("detected_by") in ("manifest", "dockerfile", "procfile") else "code",
            path=ep["file"],
            start=ep.get("line"),
            end=ep.get("line"),
            kind=ep["kind"],
        )
    for path in profile.get("api_definitions", []):
        sheet.add("api_definition", f"API definition file {path}", "config", path=path)
    for mig in (profile.get("database") or {}).get("migrations", []):
        sheet.add(
            "migration",
            f"Database migrations directory {_code(mig['directory'])} with {mig['files']} file(s)",
            "structure",
            path=mig["directory"],
            files=mig["files"],
        )
    layer_counts = Counter(arch.layers.values())
    sheet.add(
        "layers",
        "Analysed files by architectural layer: " + ", ".join(f"{k} {v}" for k, v in layer_counts.most_common()),
        "structure",
        path=".",
        layers=dict(layer_counts),
    )
    if not files:
        sheet.add("coverage", "No analysable source files were found", "structure", path=".")
    return sheet


def module_of(path: str) -> str:
    return dirname(path) or "."
