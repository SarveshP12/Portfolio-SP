"""Versioned knowledge graphs.

Each code analysis produces a graph version (repository + commit SHA). Nodes
and edges keep stable keys across versions (e.g. `sym:path#Class.method`,
`calls|src|dst`), so two versions can be compared by key:

  node modified  same key, different content hash (kind/name/location/properties)
  edge modified  same key, different signature (confidence / resolution / count)

Historical versions are retained by default; GRAPH_RETENTION_VERSIONS > 0 keeps
only the newest N, never deleting a version referenced by documentation.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.intelligence.architecture_analysis_service import ArchitectureModel, _jsonable
from app.intelligence.call_graph import ANALYSIS_VERSION
from app.models import (
    CallSite,
    CodeAnalysis,
    DocumentationVersion,
    GraphChange,
    GraphEdge,
    GraphNode,
    GraphVersion,
)

MAX_STORED_CHANGES = 5_000


def node_hash(n: dict[str, Any]) -> str:
    payload = json.dumps(
        [n["kind"], n["name"], n["file_path"], n["start"], n["end"], _jsonable(n["properties"])],
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def edge_key(kind: str, source_key: str, target_key: str) -> str:
    return f"{kind}|{source_key}|{target_key}"[:2000]


def edge_signature(confidence: str | None, resolution: str | None, props: dict[str, Any]) -> str:
    return f"{confidence}|{resolution}|{props.get('count')}|{props.get('relation')}"


def persist_graph_version(
    db: Session, analysis: CodeAnalysis, model: ArchitectureModel, retention: int = 0
) -> GraphVersion:
    """Store this analysis's graph as a new version, diff it against the previous one, apply retention."""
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
            content_hash=node_hash(n),
        )
    db.add_all(rows.values())
    db.flush()
    seen_edges: set[str] = set()
    edges = []
    for e in model.graph.edges:
        props = dict(e["properties"])
        confidence = props.pop("confidence", None)
        resolution = props.pop("resolution", None)
        key = edge_key(e["kind"], e["source"], e["target"])
        if key in seen_edges:
            continue
        seen_edges.add(key)
        edges.append(
            GraphEdge(
                analysis_id=analysis.id,
                repository_id=analysis.repository_id,
                source_id=rows[e["source"]].id,
                target_id=rows[e["target"]].id,
                kind=e["kind"],
                file_path=e["file_path"],
                line=e["line"],
                properties=_jsonable(props),
                edge_key=key,
                confidence=confidence,
                resolution=resolution,
            )
        )
    db.add_all(edges)
    db.flush()

    unresolved = 0
    sites = []
    for s in model.call_sites:
        caller = rows.get(s.caller_key)
        callee = rows.get(s.callee_key) if s.callee_key else None
        if s.confidence == "unresolved":
            unresolved += 1
        sites.append(
            CallSite(
                analysis_id=analysis.id,
                repository_id=analysis.repository_id,
                caller_node_id=caller.id if caller else None,
                callee_node_id=callee.id if callee else None,
                caller_symbol=s.caller_symbol[:500],
                callee_expression=s.expression[:500] or "?",
                callee_symbol=(s.callee_symbol or ("?" if s.confidence != "unresolved" else None)),
                file_path=s.path,
                line=s.line,
                resolution=s.resolution,
                confidence=s.confidence,
                reason=(s.reason or "unresolved")[:500] if s.confidence == "unresolved" else s.reason,
                analysis_version=ANALYSIS_VERSION,
            )
        )
    db.add_all(sites)
    db.flush()

    previous = db.scalar(
        select(GraphVersion)
        .where(GraphVersion.repository_id == analysis.repository_id)
        .order_by(GraphVersion.version_number.desc())
        .limit(1)
    )
    number = (previous.version_number + 1) if previous else 1
    version = GraphVersion(
        repository_id=analysis.repository_id,
        analysis_id=analysis.id,
        base_version_id=previous.id if previous else None,
        version_number=number,
        commit_sha=analysis.commit_sha,
        analysis_version=ANALYSIS_VERSION,
        node_count=len(rows),
        edge_count=len(edges),
        call_site_count=len(sites),
        unresolved_calls=unresolved,
    )
    db.add(version)
    db.flush()
    if previous is not None:
        diff = compare(db, previous.analysis_id, analysis.id, limit=MAX_STORED_CHANGES)
        version.diff_summary = diff["summary"]
        for element in ("nodes", "edges"):
            for change in ("added", "modified", "removed"):
                for item in diff[element][change]:
                    db.add(
                        GraphChange(
                            graph_version_id=version.id,
                            element=element[:-1],
                            change=change,
                            key=item["key"][:2000],
                            kind=item["kind"],
                            name=item.get("name"),
                            file_path=item.get("file_path"),
                        )
                    )
    else:
        version.diff_summary = {"initial": True, "nodes": {"added": len(rows)}, "edges": {"added": len(edges)}}
    db.flush()
    if retention > 0:
        apply_retention(db, analysis.repository_id, retention)
    return version


def _node_index(db: Session, analysis_id: int) -> dict[str, tuple[str, str, str | None, str | None]]:
    return {
        k: (h or "", kind, name, fp)
        for k, h, kind, name, fp in db.execute(
            select(
                GraphNode.node_key, GraphNode.content_hash, GraphNode.kind, GraphNode.name, GraphNode.file_path
            ).where(GraphNode.analysis_id == analysis_id)
        )
    }


def _edge_index(db: Session, analysis_id: int) -> dict[str, tuple[str, str, str | None]]:
    out = {}
    for key, kind, conf, res, props, fp in db.execute(
        select(
            GraphEdge.edge_key,
            GraphEdge.kind,
            GraphEdge.confidence,
            GraphEdge.resolution,
            GraphEdge.properties,
            GraphEdge.file_path,
        ).where(GraphEdge.analysis_id == analysis_id)
    ):
        if key:
            out[key] = (edge_signature(conf, res, props or {}), kind, fp)
    return out


def compare(db: Session, from_analysis_id: int, to_analysis_id: int, limit: int = 500) -> dict[str, Any]:
    """Added / modified / removed nodes and edges between two graph versions (by stable key)."""
    a_nodes, b_nodes = _node_index(db, from_analysis_id), _node_index(db, to_analysis_id)
    a_edges, b_edges = _edge_index(db, from_analysis_id), _edge_index(db, to_analysis_id)

    def nodes(keys: list[str], src: dict[str, tuple[str, str, str | None, str | None]]) -> list[dict[str, Any]]:
        return [{"key": k, "kind": src[k][1], "name": src[k][2], "file_path": src[k][3]} for k in sorted(keys)[:limit]]

    def edges(keys: list[str], src: dict[str, tuple[str, str, str | None]]) -> list[dict[str, Any]]:
        out = []
        for k in sorted(keys)[:limit]:
            _, s, t = k.split("|", 2)
            out.append({"key": k, "kind": src[k][1], "name": f"{s} → {t}", "file_path": src[k][2]})
        return out

    added_n = [k for k in b_nodes if k not in a_nodes]
    removed_n = [k for k in a_nodes if k not in b_nodes]
    modified_n = [k for k in b_nodes if k in a_nodes and a_nodes[k][0] != b_nodes[k][0]]
    added_e = [k for k in b_edges if k not in a_edges]
    removed_e = [k for k in a_edges if k not in b_edges]
    modified_e = [k for k in b_edges if k in a_edges and a_edges[k][0] != b_edges[k][0]]
    return {
        "summary": {
            "nodes": {"added": len(added_n), "modified": len(modified_n), "removed": len(removed_n)},
            "edges": {"added": len(added_e), "modified": len(modified_e), "removed": len(removed_e)},
        },
        "nodes": {
            "added": nodes(added_n, b_nodes),
            "modified": nodes(modified_n, b_nodes),
            "removed": nodes(removed_n, a_nodes),
        },
        "edges": {
            "added": edges(added_e, b_edges),
            "modified": edges(modified_e, b_edges),
            "removed": edges(removed_e, a_edges),
        },
    }


def apply_retention(db: Session, repository_id: int, keep: int) -> int:
    """Delete graph data of versions beyond the newest `keep`, except those documentation references."""
    versions = db.scalars(
        select(GraphVersion)
        .where(GraphVersion.repository_id == repository_id)
        .order_by(GraphVersion.version_number.desc())
    ).all()
    referenced = set(
        db.scalars(
            select(DocumentationVersion.graph_version_id).where(
                DocumentationVersion.repository_id == repository_id, DocumentationVersion.graph_version_id.is_not(None)
            )
        )
    )
    referenced_analyses = set(
        db.scalars(
            select(DocumentationVersion.analysis_id).where(
                DocumentationVersion.repository_id == repository_id, DocumentationVersion.analysis_id.is_not(None)
            )
        )
    )
    removed = 0
    for v in versions[keep:]:
        if v.id in referenced or v.analysis_id in referenced_analyses:
            continue
        db.execute(delete(CallSite).where(CallSite.analysis_id == v.analysis_id))
        db.execute(delete(GraphEdge).where(GraphEdge.analysis_id == v.analysis_id))
        db.execute(delete(GraphNode).where(GraphNode.analysis_id == v.analysis_id))
        db.delete(v)
        removed += 1
    db.flush()
    return removed


def version_count(db: Session, repository_id: int) -> int:
    return (
        db.scalar(select(func.count()).select_from(GraphVersion).where(GraphVersion.repository_id == repository_id))
        or 0
    )
