"""JobContext: what a handler uses to report progress, checkpoint and stop safely."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.models import Job, JobEvent

log = logging.getLogger("sarvesh_os.jobs")


class JobCancelled(Exception):
    pass


class JobTimeout(Exception):
    pass


class JobLost(Exception):
    """This worker no longer owns the job (it was recovered by another worker)."""


def memory_mb() -> float | None:
    try:
        import psutil

        return psutil.Process().memory_info().rss / (1024 * 1024)
    except Exception:  # noqa: BLE001 - observability must never break a job
        return None


class JobContext:
    """Writes go through a dedicated short-lived session so progress is visible
    immediately and never entangled with the handler's own transaction."""

    def __init__(
        self,
        job_id: int,
        worker_id: str,
        session_factory: Callable[[], Session],
        timeout_seconds: int,
        checkpoint: dict[str, Any],
        attempt: int,
    ) -> None:
        self.job_id = job_id
        self.worker_id = worker_id
        self._factory = session_factory
        self._deadline = time.monotonic() + timeout_seconds
        self.checkpoint: dict[str, Any] = dict(checkpoint or {})
        self.attempt = attempt
        self.resuming = attempt > 1 or bool(checkpoint)

    def _update(self, **values: Any) -> Job:
        with self._factory() as db:
            job = db.get(Job, self.job_id)
            if job is None or job.worker_id != self.worker_id or job.status != "running":
                raise JobLost(f"job {self.job_id} is no longer owned by {self.worker_id}")
            for k, v in values.items():
                setattr(job, k, v)
            cancel = job.cancel_requested
            db.commit()
            if cancel:
                raise JobCancelled("Cancelled by an administrator.")
            return job

    def stage(self, name: str, message: str | None = None) -> None:
        with self._factory() as db:
            db.add(JobEvent(job_id=self.job_id, stage=name, message=message or f"stage: {name}"))
            db.commit()
        self._update(stage=name)
        log.info("job stage", extra={"job_id": self.job_id, "stage": name, "worker_id": self.worker_id})

    def progress(self, processed: int, total: int | None = None) -> None:
        values: dict[str, Any] = {"files_processed": max(0, processed)}
        if total is not None:
            values["files_total"] = max(0, total)
        self._update(**values)
        self.check()

    def save_checkpoint(self, **data: Any) -> None:
        """Persist resumable state. Handlers call this after each durable unit of work."""
        self.checkpoint.update(data)
        self._update(checkpoint=dict(self.checkpoint))

    def check(self) -> None:
        """Raise if the job was cancelled, timed out or lost. Call between units of work."""
        if time.monotonic() > self._deadline:
            raise JobTimeout("The job exceeded its time limit.")
        self._update()

    def note(self, message: str, level: str = "info", **data: Any) -> None:
        with self._factory() as db:
            db.add(JobEvent(job_id=self.job_id, level=level, message=message[:500], data=data))
            db.commit()
