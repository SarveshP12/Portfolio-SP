"""Documentation and knowledge-graph endpoints (private admin console)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.serializers import iso
from app.config import Settings, get_settings
from app.db import get_db
from app.intelligence import documentation_versioning_service as versioning
from app.jobs.dispatch import dispatch
from app.jobs.handlers import enqueue_documentation_job
from app.jobs.queue import JobAlreadyActive
from app.models import (
    CodeAnalysis,
    DocumentationVersion,
    GitHubRepository,
    GraphEdge,
    GraphNode,
)
from app.security.auth import Principal, current_principal, require_admin

router = APIRouter(tags=["documentation"])


def version_out(v: DocumentationVersion) -> dict[str, Any]:
    changed = v.changed_files or {}
    return {
        "id": v.id,
        "repository_id": v.repository_id,
        "version_number": v.version_number,
        "commit_sha": v.commit_sha,
        "status": v.status,
        "trigger": v.trigger,
        "generator": v.generator,
        "approval_status": v.approval_status,
        "approved_by": v.approved_by,
        "approved_at": iso(v.approved_at),
        "published_at": iso(v.published_at),
        "sections_regenerated": v.sections_regenerated,
        "sections_reused": v.sections_reused,
        "changed_files": {
            "added": len(changed.get("added", [])),
            "modified": len(changed.get("modified", [])),
            "removed": len(changed.get("removed", [])),
            "base_version": changed.get("base_version"),
            "sample": (changed.get("modified", []) + changed.get("added", []))[:20],
        },
        "warnings": v.warnings or [],
        "error": v.error,
        "started_at": iso(v.started_at),
        "finished_at": iso(v.finished_at),
        "created_at": iso(v.created_at),
    }


def _repo(db: Session, repository_id: int) -> GitHubRepository:
    repo = db.get(GitHubRepository, repository_id)
    if repo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Repository not found.")
    return repo


def _version(db: Session, version_id: int) -> DocumentationVersion:
    v = db.get(DocumentationVersion, version_id)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Documentation version not found.")
    return v


@router.post("/repositories/{repository_id}/documentation", status_code=status.HTTP_202_ACCEPTED)
def generate(
    repository_id: int,
    background: BackgroundTasks,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    repo = _repo(db, repository_id)
    if repo.integration.status == "disconnected":
        raise HTTPException(status.HTTP_409_CONFLICT, "GitHub is disconnected; reconnect to generate documentation.")
    try:
        version, job = enqueue_documentation_job(db, settings, repo, "manual", principal.github_login)
    except (versioning.DocumentationBusy, JobAlreadyActive) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Documentation generation is already queued or running.") from exc
    except versioning.InvalidTransition as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    dispatch(background, settings, job.id)
    return {"version": version_out(version), "job_id": job.id}


@router.get("/repositories/{repository_id}/documentation")
def list_versions(
    repository_id: int,
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _repo(db, repository_id)
    versions = db.scalars(
        select(DocumentationVersion)
        .where(DocumentationVersion.repository_id == repository_id)
        .order_by(DocumentationVersion.version_number.desc())
        .limit(50)
    ).all()
    return {
        "versions": [version_out(v) for v in versions],
        "llm_provider": settings.llm_provider if settings.llm_provider not in ("", "none") else None,
    }


@router.get("/documentation/{version_id}")
def get_version(version_id: int, _: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict:
    v = _version(db, version_id)
    repo = _repo(db, v.repository_id)
    return {
        "version": version_out(v),
        "repository": {"id": repo.id, "full_name": repo.full_name},
        "sections": versioning.sections_payload(db, v.id),
    }


@router.get("/documentation/{version_id}/markdown", response_class=PlainTextResponse)
def get_markdown(version_id: int, _: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> Any:
    v = _version(db, version_id)
    if not v.markdown:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No Markdown for this version yet.")
    return PlainTextResponse(
        v.markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="documentation-v{v.version_number}.md"'},
    )


def _transition(version_id: int, db: Session, action: str, login: str) -> dict[str, Any]:
    v = _version(db, version_id)
    try:
        if action == "approve":
            versioning.approve(db, v, login)
        elif action == "publish":
            versioning.publish(db, v)
        elif action == "unpublish":
            versioning.unpublish(db, v)
        elif action == "reject":
            versioning.reject(db, v)
    except versioning.InvalidTransition as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    db.refresh(v)
    return {"version": version_out(v)}


@router.post("/documentation/{version_id}/approve")
def approve(version_id: int, p: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return _transition(version_id, db, "approve", p.github_login)


@router.post("/documentation/{version_id}/publish")
def publish(version_id: int, p: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return _transition(version_id, db, "publish", p.github_login)


@router.post("/documentation/{version_id}/unpublish")
def unpublish(version_id: int, p: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return _transition(version_id, db, "unpublish", p.github_login)


@router.post("/documentation/{version_id}/reject")
def reject(version_id: int, p: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return _transition(version_id, db, "reject", p.github_login)


@router.get("/repositories/{repository_id}/graph")
def graph(
    repository_id: int,
    kind: str | None = Query(None, max_length=40),
    limit: int = Query(200, ge=1, le=2000),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Latest knowledge graph: counts by kind plus a bounded node/edge listing."""
    _repo(db, repository_id)
    analysis = db.scalar(
        select(CodeAnalysis)
        .where(CodeAnalysis.repository_id == repository_id, CodeAnalysis.status == "succeeded")
        .order_by(CodeAnalysis.id.desc())
        .limit(1)
    )
    if analysis is None:
        return {"analysis": None, "nodes": [], "edges": [], "counts": {}}
    node_counts = dict(
        db.execute(
            select(GraphNode.kind, func.count()).where(GraphNode.analysis_id == analysis.id).group_by(GraphNode.kind)
        ).all()
    )
    edge_counts = dict(
        db.execute(
            select(GraphEdge.kind, func.count()).where(GraphEdge.analysis_id == analysis.id).group_by(GraphEdge.kind)
        ).all()
    )
    q = select(GraphNode).where(GraphNode.analysis_id == analysis.id)
    if kind:
        q = q.where(GraphNode.kind == kind)
    nodes = db.scalars(q.order_by(GraphNode.kind, GraphNode.name).limit(limit)).all()
    ids = [n.id for n in nodes]
    edges = (
        db.scalars(
            select(GraphEdge).where(GraphEdge.analysis_id == analysis.id, GraphEdge.source_id.in_(ids)).limit(limit * 3)
        ).all()
        if ids
        else []
    )
    return {
        "analysis": {
            "id": analysis.id,
            "commit_sha": analysis.commit_sha,
            "files_analysed": analysis.files_analysed,
            "files_reused": analysis.files_reused,
            "files_failed": analysis.files_failed,
            "limits_hit": analysis.limits_hit,
            "stats": analysis.stats,
            "finished_at": iso(analysis.finished_at),
        },
        "counts": {"nodes": node_counts, "edges": edge_counts},
        "nodes": [
            {
                "id": n.id,
                "kind": n.kind,
                "name": n.name,
                "file_path": n.file_path,
                "start_line": n.start_line,
                "end_line": n.end_line,
            }
            for n in nodes
        ],
        "edges": [
            {"source": e.source_id, "target": e.target_id, "kind": e.kind, "file_path": e.file_path, "line": e.line}
            for e in edges
        ],
        "edge_kinds_in_listing": dict(Counter(e.kind for e in edges)),
    }
