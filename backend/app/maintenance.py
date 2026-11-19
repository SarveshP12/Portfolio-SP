"""Data retention (T-003). Runs from the worker's periodic pass.

Only operational records are pruned. Evidence is never deleted here: activity, scans, analyses,
graph versions (see GRAPH_RETENTION_VERSIONS), documentation versions, progress assessments and
approval records are kept for as long as the repository is tracked.

| Data                         | Kept for                                   | Setting                          |
| ---------------------------- | ------------------------------------------ | -------------------------------- |
| Admin sessions               | until they expire                          | SESSION_TTL_HOURS                |
| Finished jobs and job events | RETENTION_JOB_DAYS after they finished     | RETENTION_JOB_DAYS (0 = forever) |
| Webhook delivery records     | RETENTION_WEBHOOK_DAYS after receipt       | RETENTION_WEBHOOK_DAYS (0 = ...) |

Active jobs (queued, running, retrying) are never touched. Webhook delivery ids are only needed
for de-duplicating GitHub's redeliveries, which happen within days, so 90 days is ample.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import ACTIVE_JOB_STATUSES, AdminSession, GitHubWebhookDelivery, Job, JobEvent

log = logging.getLogger("sarvesh_os.maintenance")
BATCH = 500


def _deleted(result: object) -> int:
    return (result.rowcount or 0) if isinstance(result, CursorResult) else 0


def apply_retention(db: Session, settings: Settings, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(UTC)
    removed = {"sessions": 0, "jobs": 0, "webhook_deliveries": 0}

    removed["sessions"] = _deleted(db.execute(delete(AdminSession).where(AdminSession.expires_at < now)))

    if settings.retention_job_days > 0:
        cutoff = now - timedelta(days=settings.retention_job_days)
        while True:
            ids = list(
                db.scalars(
                    select(Job.id)
                    .where(
                        Job.status.not_in(ACTIVE_JOB_STATUSES),
                        Job.finished_at.is_not(None),
                        Job.finished_at < cutoff,
                    )
                    .limit(BATCH)
                )
            )
            if not ids:
                break
            # Explicit, so it also holds where foreign-key cascades are off (SQLite).
            db.execute(delete(JobEvent).where(JobEvent.job_id.in_(ids)))
            db.execute(delete(Job).where(Job.id.in_(ids)))
            db.commit()
            removed["jobs"] += len(ids)

    if settings.retention_webhook_days > 0:
        cutoff = now - timedelta(days=settings.retention_webhook_days)
        removed["webhook_deliveries"] = _deleted(
            db.execute(delete(GitHubWebhookDelivery).where(GitHubWebhookDelivery.received_at < cutoff))
        )

    db.commit()
    if any(removed.values()):
        log.info("retention applied", extra={"status": str(removed)})
    return removed
