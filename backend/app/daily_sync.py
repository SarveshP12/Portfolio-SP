"""Daily refresh, run by a scheduled GitHub Actions workflow (.github/workflows/daily-sync.yml).

    python -m app.daily_sync

Queues a whole-profile contribution refresh and an incremental activity sync for every tracked repository,
regardless of the worker scheduler's intervals, then drains the queue and exits: those jobs, the scans or
documentation they enqueue, and anything else runnable (including jobs a sleeping free-plan API abandoned,
which the worker's recovery pass re-queues). Uses the same durable job queue as the worker, so a job that is
already queued or running is not duplicated. Exits non-zero when any of the jobs it queued failed.

In production this runs from GitHub Actions (.github/workflows/daily-sync.yml), not on Render.
"""

from __future__ import annotations

import contextlib
import logging
import sys

from sqlalchemy import select

from app.activity.profile import enqueue_profile_job, profile_login
from app.config import get_settings
from app.db import get_sessionmaker
from app.jobs import queue
from app.jobs.handlers import enqueue_activity_job
from app.logging_config import configure_logging
from app.models import GitHubIntegration, GitHubRepository, Job
from app.worker import main as run_worker

log = logging.getLogger("sarvesh_os.daily_sync")


def enqueue_daily(created_by: str = "system:cron") -> list[int]:
    """Queue the daily jobs. Returns the ids of newly queued jobs (already-active ones are skipped)."""
    settings = get_settings()
    queued: list[int] = []
    with get_sessionmaker()() as db:
        if profile_login(db, settings) is not None:
            with contextlib.suppress(queue.JobAlreadyActive):
                queued.append(enqueue_profile_job(db, settings, created_by=created_by).id)
        repo_ids = db.scalars(
            select(GitHubRepository.id)
            .join(GitHubIntegration)
            .where(
                GitHubRepository.tracking_enabled.is_(True),
                GitHubRepository.connection_status == "connected",
                GitHubIntegration.status == "active",
            )
        ).all()
        for repo_id in repo_ids:
            try:
                queued.append(enqueue_activity_job(db, settings, repo_id, created_by=created_by).id)
            except queue.JobAlreadyActive:
                continue
    return queued


def unavailable_reason() -> str | None:
    """Why the profile cannot be refreshed, or None when it can.

    Without an active admin integration (or GITHUB_PROFILE_LOGIN) enqueue_daily silently queues nothing, so the
    run would pass while the homepage goes stale. Reports the admin integrations' statuses, never tokens or errors.
    """
    settings = get_settings()
    with get_sessionmaker()() as db:
        if profile_login(db, settings) is not None:
            return None
        statuses = db.scalars(
            select(GitHubIntegration.status).where(
                GitHubIntegration.github_user_id.in_(settings.admin_github_user_ids or [-1])
            )
        ).all()
    if statuses:
        return f"no active admin GitHub integration (status: {', '.join(statuses)}): reconnect GitHub in the admin"
    return "no admin GitHub integration and no GITHUB_PROFILE_LOGIN: connect GitHub in the admin"


def main() -> int:
    configure_logging()
    queued = enqueue_daily()
    log.info("daily sync queued", extra={"status": f"{len(queued)} jobs"})
    run_worker(["--once"])  # every runnable job type: there is no separate worker on the free plan
    with get_sessionmaker()() as db:
        failed = [j.id for j in db.scalars(select(Job).where(Job.id.in_(queued or [-1]))) if j.status == "failed"]
    if failed:
        log.error("daily sync jobs failed", extra={"status": ",".join(map(str, failed))})
        return 1
    reason = unavailable_reason()
    if reason is not None:
        log.error("daily sync could not refresh the profile", extra={"status": reason})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
