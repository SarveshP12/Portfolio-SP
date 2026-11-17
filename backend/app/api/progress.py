"""Project features, milestones, automatic assessment and human verification."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.serializers import iso
from app.config import Settings, get_settings
from app.db import get_db
from app.jobs import queue
from app.jobs.dispatch import dispatch
from app.models import (
    FeatureEvidence,
    GitHubRepository,
    ProgressApprovalRecord,
    ProgressAssessment,
    ProjectFeature,
    ProjectMilestone,
)
from app.progress import service
from app.security.auth import Principal, current_principal, require_admin

router = APIRouter(tags=["progress"])
public_router = APIRouter(prefix="/public", tags=["public"])

SLUG = r"^[a-z0-9][a-z0-9-]{0,99}$"
Status = Literal["completed", "in_progress", "planned", "blocked", "unable_to_verify"]
Priority = Literal["critical", "high", "medium", "low"]


def _clean_list(values: list[str], limit: int, length: int) -> list[str]:
    return [v.strip()[:length] for v in values if v and v.strip()][:limit]


class FeatureIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    expected_outcome: str | None = Field(None, max_length=2000)
    priority: Priority = "medium"
    repository_id: int | None = None
    milestone_id: int | None = None
    keywords: list[str] = Field(default_factory=list, max_length=30)
    related_paths: list[str] = Field(default_factory=list, max_length=50)
    manual_notes: str | None = Field(None, max_length=8000)
    is_public: bool = True
    position: int = 0

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v: list[str]) -> list[str]:
        return _clean_list(v, 30, 60)

    @field_validator("related_paths")
    @classmethod
    def _paths(cls, v: list[str]) -> list[str]:
        cleaned = _clean_list(v, 50, 300)
        if any(".." in p.split("/") for p in cleaned):
            raise ValueError("Paths must not contain '..'.")
        return cleaned


class FeatureUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    expected_outcome: str | None = Field(None, max_length=2000)
    priority: Priority | None = None
    repository_id: int | None = None
    milestone_id: int | None = None
    keywords: list[str] | None = Field(None, max_length=30)
    related_paths: list[str] | None = Field(None, max_length=50)
    is_public: bool | None = None
    position: int | None = None


class MilestoneIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    target_date: date | None = None
    status: Literal["planned", "in_progress", "completed", "blocked"] = "planned"
    completed_on: date | None = None
    is_public: bool = True
    position: int = 0


class AcceptIn(BaseModel):
    note: str | None = Field(None, max_length=2000)


class StatusIn(BaseModel):
    status: Status
    note: str | None = Field(None, max_length=2000)
    completed_on: date | None = None
    blocked_reason: str | None = Field(None, max_length=1000)


class NoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=4000)


class EvidenceIn(BaseModel):
    kind: Literal[
        "file",
        "symbol",
        "endpoint",
        "entity",
        "test",
        "commit",
        "pull_request",
        "issue",
        "workflow_run",
        "release",
        "manual",
    ]
    reference: str = Field(min_length=1, max_length=500)
    title: str | None = Field(None, max_length=300)
    url: str | None = Field(None, max_length=1000)

    @field_validator("url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        if v and not v.startswith(("https://", "http://")):
            raise ValueError("Evidence URLs must be http(s).")
        return v


class CompletionIn(BaseModel):
    completed_on: date | None


def _slug(slug: str) -> str:
    import re

    if not re.match(SLUG, slug):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid project slug.")
    return slug


def _feature(db: Session, feature_id: int) -> ProjectFeature:
    f = db.get(ProjectFeature, feature_id)
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feature not found.")
    return f


def _check_refs(db: Session, slug: str, repository_id: int | None, milestone_id: int | None) -> None:
    if repository_id is not None and db.get(GitHubRepository, repository_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown repository.")
    if milestone_id is not None:
        m = db.get(ProjectMilestone, milestone_id)
        if m is None or m.project_slug != slug:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Milestone must belong to the same project.")


def feature_out(db: Session, f: ProjectFeature, detail: bool = True) -> dict[str, Any]:
    latest = db.scalar(
        select(ProgressAssessment)
        .where(ProgressAssessment.feature_id == f.id)
        .order_by(ProgressAssessment.id.desc())
        .limit(1)
    )
    out: dict[str, Any] = {
        "id": f.id,
        "project_slug": f.project_slug,
        "repository_id": f.repository_id,
        "milestone_id": f.milestone_id,
        "title": f.title,
        "description": f.description,
        "expected_outcome": f.expected_outcome,
        "priority": f.priority,
        "keywords": f.keywords,
        "related_paths": f.related_paths,
        "manual_notes": f.manual_notes,
        "is_public": f.is_public,
        "position": f.position,
        "suggested_status": f.suggested_status,
        "suggested_at": iso(f.suggested_at),
        "approved_status": f.approved_status,
        "approved_at": iso(f.approved_at),
        "approved_by": f.approved_by,
        "completed_on": f.completed_on.isoformat() if f.completed_on else None,
        "blocked_reason": f.blocked_reason,
        "needs_review": bool(f.suggested_status and (f.approved_status != f.suggested_status)),
        "assessment": None
        if latest is None
        else {
            "id": latest.id,
            "suggested_status": latest.suggested_status,
            "confidence": latest.confidence,
            "signals": latest.signals,
            "rationale": latest.rationale,
            "commit_sha": latest.commit_sha,
            "trigger": latest.trigger,
            "generator": latest.generator,
            "affected_by": latest.affected_by,
            "created_at": iso(latest.created_at),
        },
    }
    if detail:
        ev = db.scalars(
            select(FeatureEvidence)
            .where(FeatureEvidence.feature_id == f.id)
            .order_by(FeatureEvidence.origin, FeatureEvidence.kind, FeatureEvidence.id)
        ).all()
        out["evidence"] = [
            {
                "id": e.id,
                "kind": e.kind,
                "reference": e.reference,
                "title": e.title,
                "url": e.url,
                "commit_sha": e.commit_sha,
                "start_line": e.start_line,
                "end_line": e.end_line,
                "strength": e.strength,
                "origin": e.origin,
                "data": e.data,
                "created_by": e.created_by,
            }
            for e in ev
        ]
    return out


def milestone_out(m: ProjectMilestone) -> dict[str, Any]:
    return {
        "id": m.id,
        "project_slug": m.project_slug,
        "title": m.title,
        "description": m.description,
        "target_date": m.target_date.isoformat() if m.target_date else None,
        "status": m.status,
        "completed_on": m.completed_on.isoformat() if m.completed_on else None,
        "is_public": m.is_public,
        "position": m.position,
    }


# -- admin: projects, features, milestones ----------------------------------------------------


@router.get("/progress/projects")
def list_projects(_: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.execute(
        select(ProjectFeature.project_slug, func.count(), func.max(ProjectFeature.updated_at)).group_by(
            ProjectFeature.project_slug
        )
    ).all()
    review = dict(
        db.execute(
            select(ProjectFeature.project_slug, func.count())
            .where(
                ProjectFeature.suggested_status.is_not(None),
                or_(
                    ProjectFeature.approved_status.is_(None),
                    ProjectFeature.approved_status != ProjectFeature.suggested_status,
                ),
            )
            .group_by(ProjectFeature.project_slug)
        ).all()
    )
    return {
        "projects": [
            {"slug": s, "features": n, "needs_review": review.get(s, 0), "updated_at": iso(u)} for s, n, u in rows
        ]
    }


@router.get("/progress/review-queue")
def review_queue(_: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict[str, Any]:
    features = db.scalars(
        select(ProjectFeature)
        .where(
            ProjectFeature.suggested_status.is_not(None),
            or_(
                ProjectFeature.approved_status.is_(None),
                ProjectFeature.approved_status != ProjectFeature.suggested_status,
            ),
        )
        .order_by(ProjectFeature.suggested_at.desc())
    ).all()
    return {"features": [feature_out(db, f, detail=False) for f in features]}


@router.get("/projects/{slug}/progress")
def project_progress(slug: str, _: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict:
    _slug(slug)
    features = db.scalars(
        select(ProjectFeature)
        .where(ProjectFeature.project_slug == slug)
        .order_by(ProjectFeature.position, ProjectFeature.id)
    ).all()
    milestones = db.scalars(
        select(ProjectMilestone)
        .where(ProjectMilestone.project_slug == slug)
        .order_by(ProjectMilestone.position, ProjectMilestone.id)
    ).all()
    return {
        "slug": slug,
        "features": [feature_out(db, f) for f in features],
        "milestones": [milestone_out(m) for m in milestones],
    }


@router.post("/projects/{slug}/features", status_code=status.HTTP_201_CREATED)
def create_feature(
    slug: str, body: FeatureIn, _: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    _slug(slug)
    _check_refs(db, slug, body.repository_id, body.milestone_id)
    f = ProjectFeature(project_slug=slug, **body.model_dump())
    db.add(f)
    db.commit()
    return {"feature": feature_out(db, f)}


@router.patch("/features/{feature_id}")
def update_feature(
    feature_id: int, body: FeatureUpdate, _: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    f = _feature(db, feature_id)
    data = body.model_dump(exclude_unset=True)
    _check_refs(db, f.project_slug, data.get("repository_id"), data.get("milestone_id"))
    if "keywords" in data and data["keywords"] is not None:
        data["keywords"] = FeatureIn._kw(data["keywords"])
    if "related_paths" in data and data["related_paths"] is not None:
        data["related_paths"] = FeatureIn._paths(data["related_paths"])
    for k, v in data.items():
        setattr(f, k, v)
    db.commit()
    return {"feature": feature_out(db, f)}


@router.delete("/features/{feature_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_feature(feature_id: int, _: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> None:
    db.delete(_feature(db, feature_id))
    db.commit()


@router.post("/projects/{slug}/milestones", status_code=status.HTTP_201_CREATED)
def create_milestone(
    slug: str, body: MilestoneIn, _: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    _slug(slug)
    m = ProjectMilestone(project_slug=slug, **body.model_dump())
    db.add(m)
    db.commit()
    return {"milestone": milestone_out(m)}


@router.patch("/milestones/{milestone_id}")
def update_milestone(
    milestone_id: int, body: MilestoneIn, _: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    m = db.get(ProjectMilestone, milestone_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Milestone not found.")
    for k, v in body.model_dump().items():
        setattr(m, k, v)
    db.commit()
    return {"milestone": milestone_out(m)}


@router.delete("/milestones/{milestone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_milestone(milestone_id: int, _: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> None:
    m = db.get(ProjectMilestone, milestone_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Milestone not found.")
    db.delete(m)
    db.commit()


# -- assessment & verification -------------------------------------------------------------------


@router.post("/projects/{slug}/assess", status_code=status.HTTP_202_ACCEPTED)
def assess_project(
    slug: str,
    background: BackgroundTasks,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _slug(slug)
    features = db.scalars(select(ProjectFeature).where(ProjectFeature.project_slug == slug)).all()
    if not features:
        raise HTTPException(status.HTTP_409_CONFLICT, "Define features for this project first.")
    repo_ids = sorted({f.repository_id for f in features if f.repository_id is not None})
    key_repo = repo_ids[0] if len(repo_ids) == 1 else None
    try:
        job = queue.enqueue(
            db,
            settings,
            "progress",
            repository_id=key_repo,
            payload={"repository_id": key_repo, "feature_ids": [f.id for f in features], "trigger": "manual"},
            idempotency_key=f"progress:project:{slug}",
            created_by=principal.github_login,
            priority=120,
        )
    except queue.JobAlreadyActive as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "An assessment for this project is already running.") from exc
    dispatch(background, settings, job.id)
    return {"job_id": job.id}


def _guard(fn, *args: Any) -> None:  # noqa: ANN001
    try:
        fn(*args)
    except service.ProgressError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.post("/features/{feature_id}/accept")
def accept(
    feature_id: int, body: AcceptIn, principal: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    f = _feature(db, feature_id)
    _guard(service.accept_suggestion, db, f, principal.github_login, body.note)
    return {"feature": feature_out(db, f)}


@router.post("/features/{feature_id}/status")
def set_status(
    feature_id: int, body: StatusIn, principal: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    f = _feature(db, feature_id)
    _guard(
        service.override_status,
        db,
        f,
        body.status,
        principal.github_login,
        body.note,
        body.completed_on,
        body.blocked_reason,
    )
    return {"feature": feature_out(db, f)}


@router.post("/features/{feature_id}/notes")
def add_note(
    feature_id: int, body: NoteIn, principal: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    f = _feature(db, feature_id)
    service.add_note(db, f, principal.github_login, body.note)
    return {"feature": feature_out(db, f)}


@router.post("/features/{feature_id}/evidence", status_code=status.HTTP_201_CREATED)
def add_evidence(
    feature_id: int, body: EvidenceIn, principal: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    f = _feature(db, feature_id)
    service.add_manual_evidence(db, f, principal.github_login, body.kind, body.reference, body.title, body.url)
    return {"feature": feature_out(db, f)}


@router.delete("/features/{feature_id}/evidence/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_evidence(
    feature_id: int, evidence_id: int, _: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> None:
    ev = db.get(FeatureEvidence, evidence_id)
    if ev is None or ev.feature_id != feature_id or ev.origin != "admin":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Manual evidence not found.")
    db.delete(ev)
    db.commit()


@router.post("/features/{feature_id}/completion-date")
def completion_date(
    feature_id: int, body: CompletionIn, principal: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    f = _feature(db, feature_id)
    service.set_completion_date(db, f, principal.github_login, body.completed_on)
    return {"feature": feature_out(db, f)}


@router.get("/features/{feature_id}/history")
def history(feature_id: int, _: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict:
    _feature(db, feature_id)
    approvals = db.scalars(
        select(ProgressApprovalRecord)
        .where(ProgressApprovalRecord.feature_id == feature_id)
        .order_by(ProgressApprovalRecord.id.desc())
        .limit(100)
    ).all()
    assessments = db.scalars(
        select(ProgressAssessment)
        .where(ProgressAssessment.feature_id == feature_id)
        .order_by(ProgressAssessment.id.desc())
        .limit(50)
    ).all()
    return {
        "approvals": [
            {
                "action": a.action,
                "previous_status": a.previous_status,
                "new_status": a.new_status,
                "note": a.note,
                "actor": a.actor,
                "assessment_id": a.assessment_id,
                "created_at": iso(a.created_at),
            }
            for a in approvals
        ],
        "assessments": [
            {
                "id": a.id,
                "suggested_status": a.suggested_status,
                "confidence": a.confidence,
                "commit_sha": a.commit_sha,
                "trigger": a.trigger,
                "affected_by": a.affected_by,
                "created_at": iso(a.created_at),
            }
            for a in assessments
        ],
    }


# -- public -----------------------------------------------------------------------------------------


@public_router.get("/projects/{slug}/progress")
def public_progress(slug: str, response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Only human-approved, public information. No manual notes, no issue references, and no
    evidence from repositories that are private or hidden from the portfolio."""
    _slug(slug)
    response.headers["Cache-Control"] = "public, max-age=60"
    features = db.scalars(
        select(ProjectFeature)
        .where(
            ProjectFeature.project_slug == slug,
            ProjectFeature.is_public.is_(True),
            ProjectFeature.approved_status.is_not(None),
        )
        .order_by(ProjectFeature.position, ProjectFeature.id)
    ).all()
    milestones = db.scalars(
        select(ProjectMilestone)
        .where(ProjectMilestone.project_slug == slug, ProjectMilestone.is_public.is_(True))
        .order_by(ProjectMilestone.position, ProjectMilestone.id)
    ).all()
    if not features and not milestones:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No published progress for this project.")
    public_repo_ids = set(
        db.scalars(
            select(GitHubRepository.id).where(
                GitHubRepository.visibility == "public",
                GitHubRepository.is_private.is_(False),
                GitHubRepository.show_on_portfolio.is_(True),
            )
        )
    )

    def evidence(f: ProjectFeature) -> list[dict[str, Any]]:
        if f.repository_id not in public_repo_ids:
            return []
        rows = db.scalars(
            select(FeatureEvidence)
            .where(
                FeatureEvidence.feature_id == f.id,
                FeatureEvidence.kind.in_(
                    ("symbol", "endpoint", "entity", "test", "file", "commit", "pull_request", "release")
                ),
                FeatureEvidence.strength.in_(("strong", "supporting")),
            )
            .limit(6)
        ).all()
        return [{"kind": e.kind, "title": e.title, "url": e.url} for e in rows if e.url]

    counts: dict[str, int] = {}
    for f in features:
        counts[f.approved_status or "planned"] = counts.get(f.approved_status or "planned", 0) + 1
    verifiable = [f for f in features if f.approved_status != "unable_to_verify"]
    done = sum(1 for f in verifiable if f.approved_status == "completed")
    last_verified = max((f.approved_at for f in features if f.approved_at), default=None)
    return {
        "slug": slug,
        "summary": {
            "total": len(features),
            "by_status": counts,
            "completed_percent": round(100 * done / len(verifiable)) if verifiable else None,
            "last_verified": iso(last_verified),
        },
        "features": [
            {
                "title": f.title,
                "description": f.description,
                "expected_outcome": f.expected_outcome,
                "priority": f.priority,
                "status": f.approved_status,
                "completed_on": f.completed_on.isoformat() if f.completed_on else None,
                "milestone_id": f.milestone_id,
                "verified_at": iso(f.approved_at),
                "evidence": evidence(f),
            }
            for f in features
        ],
        "milestones": [
            {
                "id": m.id,
                "title": m.title,
                "description": m.description,
                "status": m.status,
                "target_date": m.target_date.isoformat() if m.target_date else None,
                "completed_on": m.completed_on.isoformat() if m.completed_on else None,
            }
            for m in milestones
        ],
    }
