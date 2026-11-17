"""Queue operations. Every state change is a single committed transaction."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import ACTIVE_JOB_STATUSES, Job, JobEvent

log = logging.getLogger("sarvesh_os.jobs")


class JobAlreadyActive(Exception):
    def __init__(self, job: Job) -> None:
        super().__init__(f"Job {job.id} is already {job.status}.")
        self.job = job


class InvalidJobTransition(Exception):
    pass


def _rowcount(result: Any) -> int:
    """Rows affected by an UPDATE (CursorResult.rowcount; typed loosely by SQLAlchemy)."""
    return int(getattr(result, "rowcount", 0) or 0)


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime | None) -> datetime | None:
    return dt.replace(tzinfo=UTC) if dt is not None and dt.tzinfo is None else dt


def timeout_for(settings: Settings, job_type: str) -> int:
    return {
        "scan": settings.job_timeout_scan_seconds,
        "documentation": settings.job_timeout_documentation_seconds,
    }.get(job_type, 3600)


def event(db: Session, job: Job, message: str, level: str = "info", **data: Any) -> None:
    db.add(JobEvent(job_id=job.id, level=level, stage=job.stage, message=message[:500], data=data))


def enqueue(
    db: Session,
    settings: Settings,
    job_type: str,
    *,
    repository_id: int | None,
    payload: dict[str, Any],
    idempotency_key: str | None = None,
    created_by: str | None = None,
    priority: int = 100,
) -> Job:
    """Create a queued job. Raises JobAlreadyActive when an active job holds the same idempotency key."""
    job = Job(
        job_type=job_type,
        repository_id=repository_id,
        status="queued",
        payload=payload,
        priority=priority,
        max_attempts=settings.job_max_attempts,
        timeout_seconds=timeout_for(settings, job_type),
        idempotency_key=idempotency_key,
        created_by=created_by,
        run_after=_now(),
    )
    db.add(job)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Job).where(Job.idempotency_key == idempotency_key, Job.status.in_(ACTIVE_JOB_STATUSES))
        )
        if existing is None:  # pragma: no cover - race where the holder just finished
            raise
        raise JobAlreadyActive(existing) from None
    event(db, job, f"{job_type} job queued", created_by=created_by)
    db.commit()
    log.info("job queued", extra={"job_id": job.id, "job_type": job_type, "repository_id": repository_id})
    return job


def claim_next(db: Session, worker_id: str, job_types: tuple[str, ...] | None = None) -> Job | None:
    """Atomically claim the next runnable job (FOR UPDATE SKIP LOCKED on PostgreSQL)."""
    now = _now()
    q = (
        select(Job)
        .where(Job.status.in_(("queued", "retrying")), Job.run_after <= now)
        .order_by(Job.priority, Job.run_after, Job.id)
        .limit(1)
    )
    if job_types:
        q = q.where(Job.job_type.in_(job_types))
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        job = db.scalar(q.with_for_update(skip_locked=True))
        if job is None:
            db.rollback()
            return None
    else:
        # SQLite (tests/dev): emulate with a compare-and-set update.
        job = db.scalar(q)
        if job is None:
            return None
        claimed = _rowcount(
            db.execute(
                update(Job)
                .where(Job.id == job.id, Job.status.in_(("queued", "retrying")))
                .values(status="running", worker_id=worker_id)
            )
        )
        if not claimed:
            db.rollback()
            return None
        db.refresh(job)
    return _start(db, job, worker_id, now)


def claim_specific(db: Session, job_id: int, worker_id: str) -> Job | None:
    """Claim one specific job (inline execution mode)."""
    now = _now()
    claimed = _rowcount(
        db.execute(
            update(Job)
            .where(Job.id == job_id, Job.status.in_(("queued", "retrying")))
            .values(status="running", worker_id=worker_id)
        )
    )
    if not claimed:
        db.rollback()
        return None
    job = db.get(Job, job_id)
    assert job is not None
    db.refresh(job)
    return _start(db, job, worker_id, now)


def _start(db: Session, job: Job, worker_id: str, now: datetime) -> Job:
    job.status = "running"
    job.worker_id = worker_id
    job.attempts += 1
    job.heartbeat_at = now
    job.started_at = job.started_at or now
    job.error = None
    event(
        db,
        job,
        f"claimed by {worker_id} (attempt {job.attempts}/{job.max_attempts})",
        resumed_from=job.checkpoint.get("stage") if job.checkpoint else None,
    )
    db.commit()
    return job


def heartbeat(db: Session, job_id: int, worker_id: str, memory_mb: float | None = None) -> bool:
    """Returns False if this worker no longer owns the job (it was recovered elsewhere)."""
    values: dict[str, Any] = {"heartbeat_at": _now()}
    if memory_mb is not None:
        job = db.get(Job, job_id)
        if job is not None and (job.peak_memory_mb is None or float(job.peak_memory_mb) < memory_mb):
            values["peak_memory_mb"] = round(memory_mb, 1)
    owned = _rowcount(
        db.execute(
            update(Job).where(Job.id == job_id, Job.worker_id == worker_id, Job.status == "running").values(**values)
        )
    )
    db.commit()
    return bool(owned)


def complete(db: Session, job: Job, result: dict[str, Any]) -> None:
    job.status = "completed"
    job.stage = "done"
    job.result = result
    job.finished_at = _now()
    job.error = None
    job.error_detail = None
    summary: dict[str, Any] = {k: v for k, v in result.items() if isinstance(v, (int, str, bool))}
    event(db, job, "completed", **summary)
    db.commit()


def backoff_seconds(settings: Settings, attempt: int) -> int:
    return int(min(settings.job_backoff_max_seconds, settings.job_backoff_base_seconds * (2 ** max(0, attempt - 1))))


def fail(db: Session, settings: Settings, job: Job, message: str, detail: str | None, retryable: bool) -> bool:
    """Record a failure. Returns True when the job will be retried."""
    job.error = message[:1000]
    job.error_detail = (detail or "")[-8000:] or None
    if retryable and job.attempts < job.max_attempts:
        delay = backoff_seconds(settings, job.attempts)
        job.status = "retrying"
        job.run_after = _now() + timedelta(seconds=delay)
        job.worker_id = None
        event(db, job, f"attempt {job.attempts} failed; retrying in {delay}s: {message}", level="warning")
        db.commit()
        return True
    job.status = "failed"
    job.finished_at = _now()
    event(db, job, f"failed: {message}", level="error")
    db.commit()
    return False


def mark_cancelled(db: Session, job: Job, reason: str) -> None:
    job.status = "cancelled"
    job.finished_at = _now()
    job.error = reason
    event(db, job, reason, level="warning")
    db.commit()


def request_cancel(db: Session, job: Job, by: str) -> Job:
    if job.status in ("queued", "retrying"):
        mark_cancelled(db, job, f"cancelled by {by} before it ran")
    elif job.status == "running":
        job.cancel_requested = True
        event(db, job, f"cancellation requested by {by}", level="warning")
        db.commit()
    else:
        raise InvalidJobTransition(f"Job is {job.status}; only queued, retrying or running jobs can be cancelled.")
    return job


def retry(db: Session, job: Job, by: str) -> Job:
    if job.status not in ("failed", "cancelled"):
        raise InvalidJobTransition(f"Job is {job.status}; only failed or cancelled jobs can be retried.")
    clash = (
        db.scalar(
            select(Job).where(
                Job.idempotency_key == job.idempotency_key, Job.id != job.id, Job.status.in_(ACTIVE_JOB_STATUSES)
            )
        )
        if job.idempotency_key
        else None
    )
    if clash is not None:
        raise JobAlreadyActive(clash)
    job.status = "queued"
    job.attempts = 0
    job.cancel_requested = False
    job.error = None
    job.error_detail = None
    job.finished_at = None
    job.run_after = _now()
    job.worker_id = None
    event(db, job, f"retry requested by {by}; resuming from checkpoint {job.checkpoint.get('stage', 'start')}")
    db.commit()
    return job


def recover_abandoned(db: Session, settings: Settings) -> list[int]:
    """Running jobs whose worker stopped heart-beating are put back in the queue
    (their checkpoint is kept, so the next attempt resumes), or failed when out of attempts."""
    cutoff = _now() - timedelta(seconds=settings.job_stale_seconds)
    stale = db.scalars(
        select(Job).where(Job.status == "running", or_(Job.heartbeat_at.is_(None), Job.heartbeat_at < cutoff))
    ).all()
    recovered: list[int] = []
    for job in stale:
        previous = job.worker_id
        if job.attempts >= job.max_attempts:
            job.status = "failed"
            job.finished_at = _now()
            job.error = f"Worker {previous} stopped responding and no attempts remain."
            event(db, job, job.error, level="error")
        else:
            job.status = "retrying"
            job.worker_id = None
            job.run_after = _now()
            event(
                db,
                job,
                f"worker {previous} stopped responding; re-queued to resume from checkpoint "
                f"'{job.checkpoint.get('stage', 'start')}'",
                level="warning",
            )
            recovered.append(job.id)
        log.warning("abandoned job recovered", extra={"job_id": job.id, "worker_id": previous, "status": job.status})
    db.commit()
    return recovered


def is_stale(job: Job, settings: Settings) -> bool:
    hb = _aware(job.heartbeat_at)
    return job.status == "running" and (hb is None or hb < _now() - timedelta(seconds=settings.job_stale_seconds))
