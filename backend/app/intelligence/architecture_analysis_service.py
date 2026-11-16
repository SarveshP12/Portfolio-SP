"""architecture_analysis_service — the codebase knowledge graph.

Nodes: module (directory), file, class, function, method, component, endpoint,
entity, dependency, external_service. Edges: contains, imports, calls,
depends_on, exposes, reads_from, writes_to, inherits_from. Every node and edge
records the source file (and line where one exists).

Call and inheritance edges are resolved by name — first within the file, then
through the file's resolved internal imports. Unresolvable targets produce no
edge (nothing is guessed).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from posixpath import dirname
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.intelligence.code_analysis_service import AnalysedFile
from app.intelligence.dependency_analysis_service import DependencyReport
from app.models import CodeAnalysis, GraphEdge, GraphNode

MAX_CALL_EDGES = 20_000
FRONTEND_IMPORTS = ("react", "react-dom", "next", "vue", "svelte", "@angular/core", "solid-js", "preact")
BACKEND_IMPORTS = ("express", "fastify", "koa", "hono", "@nestjs/core", "fastapi", "flask", "django", "starlette")
SYMBOL_PRIORITY = {"class": 0, "component": 1, "function": 2, "method": 3}


@dataclass
class Graph:
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    edges: list[dict[str, Any]] = field(default_factory=list)

    def node(
        self,
        key: str,
        kind: str,
        name: str,
        file_path: str | None = None,
        start: int | None = None,
        end: int | None = None,
        **props: Any,
    ) -> str:
        if key not in self.nodes:
            self.nodes[key] = {
                "key": key,
                "kind": kind,
                "name": name[:300],
                "file_path": file_path,
                "start": start,
                "end": end,
                "properties": props,
            }
        return key

    def edge(
        self, src: str, dst: str, kind: str, file_path: str | None = None, line: int | None = None, **props: Any
    ) -> None:
        if src in self.nodes and dst in self.nodes and src != dst:
            self.edges.append(
                {"source": src, "target": dst, "kind": kind, "file_path": file_path, "line": line, "properties": props}
            )


@dataclass
class ArchitectureModel:
    graph: Graph
    layers: dict[str, str]
    module_deps: list[dict[str, Any]]
    file_fan_in: Counter[str]
    symbol_degree: Counter[str]
    stats: dict[str, Any]


def _module_of(path: str) -> str:
    return dirname(path) or "."


def classify_layer(path: str, f: AnalysedFile) -> str:
    a = f.analysis
    parser = a.get("parser", "")
    if f.category == "test" or a.get("tests"):
        return "test"
    if parser in ("dockerfile", "compose", "github-actions", "makefile"):
        return "infrastructure"
    if parser in ("sql-ddl", "prisma-schema") or (
        a.get("entities") and not a.get("endpoints") and parser.startswith("python")
    ):
        return "data"
    if parser in ("package-json", "pyproject", "env-template"):
        return "configuration"
    imports = {i.get("module", "") for i in a.get("imports", [])}
    if any(m["kind"].startswith("ml_") for m in a.get("markers", [])):
        return "ml"
    if a.get("endpoints") or any(m.split("/")[0].split(".")[0] in BACKEND_IMPORTS for m in imports):
        return "backend"
    if parser.startswith("tree-sitter"):
        if (
            path.lower().endswith((".tsx", ".jsx"))
            or any(m in FRONTEND_IMPORTS for m in imports)
            or any(s["kind"] == "component" for s in a.get("symbols", []))
        ):
            return "frontend"
        return "shared"
    if parser.startswith("python"):
        return "backend" if a.get("data_access") else "shared"
    return "other"


def build_graph(files: dict[str, AnalysedFile], deps: DependencyReport, max_symbols: int) -> ArchitectureModel:
    g = Graph()
    layers: dict[str, str] = {}
    sym_by_file: dict[str, dict[str, str]] = defaultdict(dict)  # path -> name/qualname -> node key
    imported_names: dict[str, dict[str, str]] = defaultdict(dict)  # importer -> imported name -> target path

    for d in deps.internal:
        for n in d.get("names") or []:
            imported_names[d["source"]][n] = d["target"]

    # Symbol budget: keep the most informative symbols when a repository is huge.
    all_syms = [(p, s) for p, f in files.items() for s in f.analysis.get("symbols", [])]
    all_syms.sort(key=lambda ps: (SYMBOL_PRIORITY.get(ps[1]["kind"], 9), not ps[1].get("exported"), ps[0]))
    kept = {(p, s["qualname"], s["start"]) for p, s in all_syms[:max_symbols]}

    for path, f in files.items():
        a = f.analysis
        layer = classify_layer(path, f)
        layers[path] = layer
        mod = g.node(f"module:{_module_of(path)}", "module", _module_of(path), _module_of(path))
        fk = g.node(
            f"file:{path}",
            "file",
            path,
            path,
            1,
            a.get("lines"),
            language=f.language,
            layer=layer,
            category=f.category,
            parser=a.get("parser"),
        )
        g.edge(mod, fk, "contains", path)
        for s in a.get("symbols", []):
            if (path, s["qualname"], s["start"]) not in kept:
                continue
            key = f"sym:{path}#{s['qualname']}" + (f"@{s['cell']}" if "cell" in s else "")
            g.node(
                key,
                s["kind"],
                s["qualname"],
                path,
                s["start"],
                s["end"],
                doc=s.get("doc"),
                exported=s.get("exported"),
                bases=s.get("bases") or [],
                cell=s.get("cell"),
            )
            sym_by_file[path].setdefault(s["name"], key)
            sym_by_file[path][s["qualname"]] = key
            parent = s["qualname"].rsplit(".", 1)[0] if "." in s["qualname"] else None
            parent_key = sym_by_file[path].get(parent) if parent else None
            g.edge(parent_key or fk, key, "contains", path, s["start"])

    # Module dependencies (internal imports) and file imports.
    module_counter: Counter[tuple[str, str]] = Counter()
    fan_in: Counter[str] = Counter()
    for d in deps.internal:
        g.edge(f"file:{d['source']}", f"file:{d['target']}", "imports", d["source"], d["line"])
        fan_in[d["target"]] += 1
        sm, tm = _module_of(d["source"]), _module_of(d["target"])
        if sm != tm:
            module_counter[(sm, tm)] += 1
    for (sm, tm), count in module_counter.items():
        g.edge(f"module:{sm}", f"module:{tm}", "depends_on", None, None, imports=count)

    for pkg in deps.external.values():
        dk = g.node(
            f"dep:{pkg.ecosystem}:{pkg.name}",
            "dependency",
            pkg.name,
            None,
            None,
            None,
            ecosystem=pkg.ecosystem,
            declared=pkg.declared,
            tech=pkg.tech,
        )
        for path, line in pkg.files.items():
            g.edge(f"file:{path}", dk, "imports", path, line)

    for service, uses in deps.services.items():
        sk = g.node(f"svc:{service}", "external_service", service)
        for u in uses[:50]:
            g.edge(f"file:{u['path']}", sk, "depends_on", u["path"], u.get("line"), via=u.get("via"))

    def resolve(path: str, name: str) -> str | None:
        short = name.split("(")[0].split(".")[-1]
        if not short:
            return None
        local = sym_by_file[path].get(short)
        if local:
            return local
        head = name.split(".")[0]
        target_path = imported_names[path].get(short) or imported_names[path].get(head)
        if target_path:
            return sym_by_file[target_path].get(short)
        return None

    # Entities (merged by table name across definitions).
    entity_keys: dict[str, str] = {}
    for path, f in files.items():
        for e in f.analysis.get("entities", []):
            if e.get("kind") in ("schema", "settings"):
                continue
            ident = (e.get("table") or e["name"]).lower()
            existing = entity_keys.get(ident) or entity_keys.get(e["name"].lower())
            if existing is None:
                ent_key = g.node(
                    f"entity:{ident}",
                    "entity",
                    e.get("table") or e["name"],
                    path,
                    e.get("start"),
                    e.get("end"),
                    model=e["name"],
                    orm=e.get("kind"),
                    fields=e.get("fields", [])[:40],
                    references=e.get("references", []),
                    definitions=[path],
                )
            else:
                ent_key = existing
                g.nodes[ent_key]["properties"].setdefault("definitions", []).append(path)
            entity_keys[ident] = ent_key
            entity_keys[e["name"].lower()] = ent_key
            definer = sym_by_file[path].get(e["name"]) or f"file:{path}"
            g.edge(definer, ent_key, "contains", path, e.get("start"))
            for ref in e.get("references", []):
                rk = entity_keys.get(ref.lower())
                if rk:
                    g.edge(ent_key, rk, "depends_on", path, e.get("start"), relation="foreign key")

    # Endpoints, inheritance, data access, calls.
    call_edges: Counter[tuple[str, str]] = Counter()
    call_lines: dict[tuple[str, str], tuple[str, int]] = {}
    for path, f in files.items():
        a = f.analysis
        fk = f"file:{path}"
        for ep in a.get("endpoints", []):
            ek = g.node(
                f"endpoint:{ep['method']} {ep['path']}@{path}:{ep.get('line')}",
                "endpoint",
                f"{ep['method']} {ep['path']}",
                path,
                ep.get("line"),
                ep.get("line"),
                method=ep["method"],
                route=ep["path"],
                framework=ep.get("framework"),
                handler=ep.get("handler"),
            )
            handler = resolve(path, ep.get("handler") or "") if ep.get("handler") else None
            g.edge(handler or fk, ek, "exposes", path, ep.get("line"))
        for s in a.get("symbols", []):
            if s["kind"] != "class":
                continue
            src = sym_by_file[path].get(s["qualname"])
            for base in s.get("bases") or []:
                target = resolve(path, base.split("[")[0].split("<")[0])
                if src and target:
                    g.edge(src, target, "inherits_from", path, s["start"])
        for acc in a.get("data_access", []):
            target = entity_keys.get(str(acc["target"]).lower())
            if target is None:
                target = g.node(
                    f"entity:{str(acc['target']).lower()}",
                    "entity",
                    str(acc["target"]),
                    None,
                    None,
                    None,
                    declared_in_repo=False,
                )
                entity_keys[str(acc["target"]).lower()] = target
            caller = sym_by_file[path].get(acc.get("caller") or "") or fk
            g.edge(
                caller,
                target,
                "writes_to" if acc["op"] == "write" else "reads_from",
                path,
                acc.get("line"),
                via=acc.get("via"),
            )
        for c in a.get("calls", []):
            caller = sym_by_file[path].get(c["caller"]) or fk
            target = resolve(path, c["callee"])
            if target and target != caller:
                call_edges[(caller, target)] += 1
                call_lines.setdefault((caller, target), (path, c["line"]))

    for (src, dst), count in call_edges.most_common(MAX_CALL_EDGES):
        p, line = call_lines[(src, dst)]
        g.edge(src, dst, "calls", p, line, count=count)

    degree: Counter[str] = Counter()
    for e in g.edges:
        if e["kind"] in ("calls", "imports", "inherits_from", "exposes"):
            degree[e["target"]] += 1
            degree[e["source"]] += 1

    stats = {
        "nodes": Counter(n["kind"] for n in g.nodes.values()),
        "edges": Counter(e["kind"] for e in g.edges),
        "layers": Counter(layers.values()),
        "unresolved_imports": len(deps.unresolved),
    }
    module_deps = [{"source": s, "target": t, "imports": n} for (s, t), n in module_counter.most_common(80)]
    return ArchitectureModel(
        g, layers, module_deps, fan_in, degree, {k: dict(v) if isinstance(v, Counter) else v for k, v in stats.items()}
    )


def persist_graph(db: Session, analysis: CodeAnalysis, model: ArchitectureModel) -> None:
    """Replace the repository's stored graph with this analysis's graph."""
    old = select(CodeAnalysis.id).where(
        CodeAnalysis.repository_id == analysis.repository_id, CodeAnalysis.id != analysis.id
    )
    db.execute(delete(GraphEdge).where(GraphEdge.analysis_id.in_(old)))
    db.execute(delete(GraphNode).where(GraphNode.analysis_id.in_(old)))
    rows: dict[str, GraphNode] = {}
    for key, n in model.graph.nodes.items():
        rows[key] = GraphNode(
            analysis_id=analysis.id,
            repository_id=analysis.repository_id,
            node_key=key[:1000],
            kind=n["kind"],
            name=n["name"],
            file_path=n["file_path"],
            start_line=n["start"],
            end_line=n["end"],
            properties=_jsonable(n["properties"]),
        )
    db.add_all(rows.values())
    db.flush()
    db.add_all(
        GraphEdge(
            analysis_id=analysis.id,
            repository_id=analysis.repository_id,
            source_id=rows[e["source"]].id,
            target_id=rows[e["target"]].id,
            kind=e["kind"],
            file_path=e["file_path"],
            line=e["line"],
            properties=_jsonable(e["properties"]),
        )
        for e in model.graph.edges
    )
    db.flush()


def _jsonable(props: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in props.items() if v is not None and v != [] and v != {}}
