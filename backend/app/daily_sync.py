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
    return 0


if __name__ == "__main__":
    sys.exit(main())
