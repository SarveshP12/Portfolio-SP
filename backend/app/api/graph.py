"""Versioned knowledge graphs: history, comparison, call sites and language support."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.serializers import iso
from app.db import get_db
from app.intelligence import graph_versioning
from app.intelligence.parsers.registry import supported_languages
from app.models import CallSite, GraphChange, GraphNode, GraphVersion
from app.security.auth import Principal, current_principal

router = APIRouter(tags=["graph"])


def version_out(v: GraphVersion) -> dict[str, Any]:
    return {
        "id": v.id,
        "repository_id": v.repository_id,
        "analysis_id": v.analysis_id,
        "version_number": v.version_number,
        "commit_sha": v.commit_sha,
        "analysis_version": v.analysis_version,
        "base_version_id": v.base_version_id,
        "node_count": v.node_count,
        "edge_count": v.edge_count,
        "call_site_count": v.call_site_count,
        "unresolved_calls": v.unresolved_calls,
        "diff_summary": v.diff_summary,
        "created_at": iso(v.created_at),
    }


def _version(db: Session, version_id: int) -> GraphVersion:
    v = db.get(GraphVersion, version_id)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Graph version not found.")
    return v


@router.get("/analysis/languages")
def languages(_: Principal = Depends(current_principal)) -> dict[str, Any]:
    return {"languages": supported_languages()}


@router.get("/repositories/{repository_id}/graph/versions")
def list_versions(
    repository_id: int, _: Principal = Depends(current_principal), db: Session = Depends(get_db)
) -> dict[str, Any]:
    versions = db.scalars(
        select(GraphVersion)
        .where(GraphVersion.repository_id == repository_id)
        .order_by(GraphVersion.version_number.desc())
    ).all()
    return {"versions": [version_out(v) for v in versions]}


@router.get("/graph/versions/{version_id}")
def get_version(
    version_id: int,
    change: str | None = Query(None),
    limit: int = Query(200, ge=1, le=2000),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    v = _version(db, version_id)
    q = select(GraphChange).where(GraphChange.graph_version_id == v.id)
    if change in ("added", "modified", "removed"):
        q = q.where(GraphChange.change == change)
    changes = db.scalars(q.order_by(GraphChange.element, GraphChange.change, GraphChange.key).limit(limit)).all()
    nodes = dict(
        db.execute(
            select(GraphNode.kind, func.count()).where(GraphNode.analysis_id == v.analysis_id).group_by(GraphNode.kind)
        ).all()
    )
    calls = dict(
        db.execute(
            select(CallSite.confidence, func.count())
            .where(CallSite.analysis_id == v.analysis_id)
            .group_by(CallSite.confidence)
        ).all()
    )
    return {
        "version": version_out(v),
        "nodes_by_kind": nodes,
        "calls_by_confidence": calls,
        "changes": [
            {
                "element": c.element,
                "change": c.change,
                "key": c.key,
                "kind": c.kind,
                "name": c.name,
                "file_path": c.file_path,
            }
            for c in changes
        ],
    }


@router.get("/repositories/{repository_id}/graph/compare")
def compare(
    repository_id: int,
    from_version: int = Query(..., alias="from"),
    to_version: int = Query(..., alias="to"),
    limit: int = Query(200, ge=1, le=2000),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Compare any two graph versions of a repository (by version number)."""

    def by_number(n: int) -> GraphVersion:
        v = db.scalar(
            select(GraphVersion).where(GraphVersion.repository_id == repository_id, GraphVersion.version_number == n)
        )
        if v is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Graph version {n} not found.")
        return v

    a, b = by_number(from_version), by_number(to_version)
    diff = graph_versioning.compare(db, a.analysis_id, b.analysis_id, limit=limit)
    return {"from": version_out(a), "to": version_out(b), **diff}


@router.get("/graph/versions/{version_id}/call-sites")
def call_sites(
    version_id: int,
    confidence: str | None = Query(None),
    file: str | None = Query(None, max_length=500),
    limit: int = Query(200, ge=1, le=2000),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    v = _version(db, version_id)
    q = select(CallSite).where(CallSite.analysis_id == v.analysis_id)
    if confidence in ("high", "medium", "unresolved"):
        q = q.where(CallSite.confidence == confidence)
    if file:
        q = q.where(CallSite.file_path == file)
    sites = db.scalars(q.order_by(CallSite.file_path, CallSite.line).limit(limit)).all()
    return {
        "call_sites": [
            {
                "caller_symbol": s.caller_symbol,
                "callee_expression": s.callee_expression,
                "callee_symbol": s.callee_symbol,
                "file_path": s.file_path,
                "line": s.line,
                "resolution": s.resolution,
                "confidence": s.confidence,
                "reason": s.reason,
                "analysis_version": s.analysis_version,
            }
            for s in sites
        ]
    }
