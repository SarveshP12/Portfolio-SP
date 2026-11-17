"""Scheduled synchronisation (run by the worker).

* Incremental activity sync every ACTIVITY_SYNC_INTERVAL_MINUTES per tracked repository.
* A full activity sync every ACTIVITY_FULL_SYNC_INTERVAL_HOURS.
* Scans are not scheduled blindly: an activity sync enqueues a scan only when
  the default branch head moved since the last scan, so unchanged
  repositories are never re-scanned.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.jobs import queue
from app.jobs.handlers import enqueue_activity_job
from app.models import ActivitySyncState, GitHubIntegration, GitHubRepository

log = logging.getLogger("sarvesh_os.scheduler")


def _aware(dt: datetime | None) -> datetime | None:
    return dt.replace(tzinfo=UTC) if dt is not None and dt.tzinfo is None else dt


def schedule_due(db: Session, settings: Settings, now: datetime | None = None) -> list[int]:
    if settings.activity_sync_interval_minutes <= 0:
        return []
    now = now or datetime.now(UTC)
    interval = timedelta(minutes=settings.activity_sync_interval_minutes)
    full_interval = timedelta(hours=max(1, settings.activity_full_sync_interval_hours))
    repos = db.scalars(
        select(GitHubRepository)
        .join(GitHubIntegration)
        .where(
            GitHubRepository.tracking_enabled.is_(True),
            GitHubRepository.connection_status == "connected",
            GitHubIntegration.status == "active",
        )
    ).all()
    queued: list[int] = []
    for repo in repos:
        state = db.get(ActivitySyncState, repo.id)
        last = _aware(state.last_incremental_at) if state else None
        if last is not None and now - last < interval:
            continue
        last_full = _aware(state.last_full_at) if state else None
        full = last_full is None or now - last_full >= full_interval
        try:
            job = enqueue_activity_job(db, settings, repo.id, full=full, created_by="system:scheduler")
            queued.append(job.id)
        except queue.JobAlreadyActive:
            continue
    if queued:
        log.info("scheduled activity syncs", extra={"status": f"{len(queued)} queued"})
    return queued
