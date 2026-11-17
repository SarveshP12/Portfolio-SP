"""Background job monitoring and control (private console)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.serializers import iso
from app.config import Settings, get_settings
from app.db import get_db
from app.jobs import queue
from app.jobs.dispatch import dispatch
from app.models import JOB_STATUSES, JOB_TYPES, Job, JobEvent
from app.security.auth import Principal, current_principal, require_admin

router = APIRouter(tags=["jobs"])


def job_out(j: Job, settings: Settings, include_detail: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": j.id,
        "job_type": j.job_type,
        "repository_id": j.repository_id,
        "status": j.status,
        "stage": j.stage,
        "files_processed": j.files_processed,
        "files_total": j.files_total,
        "attempts": j.attempts,
        "max_attempts": j.max_attempts,
        "worker_id": j.worker_id,
        "heartbeat_at": iso(j.heartbeat_at),
        "stale": queue.is_stale(j, settings),
        "cancel_requested": j.cancel_requested,
        "peak_memory_mb": float(j.peak_memory_mb) if j.peak_memory_mb is not None else None,
        "error": j.error,
        "payload": j.payload,
        "result": j.result,
        "checkpoint": {k: v for k, v in (j.checkpoint or {}).items() if k != "sections_done"}
        | {"sections_done": len((j.checkpoint or {}).get("sections_done", []))},
        "created_by": j.created_by,
        "created_at": iso(j.created_at),
        "started_at": iso(j.started_at),
        "finished_at": iso(j.finished_at),
        "run_after": iso(j.run_after),
        "timeout_seconds": j.timeout_seconds,
    }
    if include_detail:
        out["error_detail"] = j.error_detail  # internal trace: admins only, never public
    return out


def _job(db: Session, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found.")
    return job


@router.get("/jobs")
def list_jobs(
    repository_id: int | None = Query(None),
    job_status: str | None = Query(None, alias="status"),
    job_type: str | None = Query(None, alias="type"),
    limit: int = Query(50, ge=1, le=200),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    q = select(Job)
    if repository_id is not None:
        q = q.where(Job.repository_id == repository_id)
    if job_status:
        if job_status not in JOB_STATUSES and job_status != "active":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown status.")
        q = q.where(
            Job.status.in_(("queued", "running", "retrying")) if job_status == "active" else Job.status == job_status
        )
    if job_type:
        if job_type not in JOB_TYPES:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown job type.")
        q = q.where(Job.job_type == job_type)
    jobs = db.scalars(q.order_by(Job.id.desc()).limit(limit)).all()
    return {"jobs": [job_out(j, settings) for j in jobs]}


@router.get("/jobs/{job_id}")
def get_job(
    job_id: int,
    principal: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    job = _job(db, job_id)
    events = db.scalars(select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.id.desc()).limit(100)).all()
    return {
        "job": job_out(job, settings, include_detail=principal.role == "admin"),
        "events": [
            {
                "id": e.id,
                "level": e.level,
                "stage": e.stage,
                "message": e.message,
                "data": e.data,
                "created_at": iso(e.created_at),
            }
            for e in events
        ],
    }


@router.post("/jobs/{job_id}/cancel")
def cancel_job(
    job_id: int,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    job = _job(db, job_id)
    try:
        queue.request_cancel(db, job, principal.github_login)
    except queue.InvalidJobTransition as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    if job.status == "cancelled":
        from app.db import get_sessionmaker
        from app.jobs.handlers import JOB_TYPES as HANDLERS

        HANDLERS[job.job_type].on_failure(dict(job.payload), "Cancelled by an administrator.", None, get_sessionmaker())
    db.refresh(job)
    return {"job": job_out(job, settings, include_detail=True)}


@router.post("/jobs/{job_id}/retry")
def retry_job(
    job_id: int,
    background: BackgroundTasks,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    job = _job(db, job_id)
    try:
        queue.retry(db, job, principal.github_login)
    except queue.InvalidJobTransition as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except queue.JobAlreadyActive as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Job {exc.job.id} for this repository is already active."
        ) from exc
    dispatch(background, settings, job.id)
    db.refresh(job)
    return {"job": job_out(job, settings, include_detail=True)}
