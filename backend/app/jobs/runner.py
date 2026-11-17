"""Executes one claimed job: heartbeat thread, handler, completion / retry / failure."""

from __future__ import annotations

import logging
import os
import socket
import threading
import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_sessionmaker
from app.jobs import queue
from app.jobs.context import JobCancelled, JobContext, JobLost, memory_mb
from app.jobs.handlers import JOB_TYPES, classify
from app.models import Job

log = logging.getLogger("sarvesh_os.jobs")


class WorkerShutdown(Exception):
    """The worker is stopping; the job is handed back to the queue (not counted as a failure)."""


def worker_identity(suffix: str = "") -> str:
    return f"{socket.gethostname()}:{os.getpid()}{':' + suffix if suffix else ''}"


class _Heartbeat(threading.Thread):
    def __init__(self, job_id: int, worker_id: str, factory: Callable[[], Session], interval: int) -> None:
        super().__init__(daemon=True, name=f"heartbeat-{job_id}")
        self.job_id, self.worker_id, self.factory, self.interval = job_id, worker_id, factory, interval
        self.stop_event = threading.Event()
        self.lost = False

    def run(self) -> None:
        while not self.stop_event.wait(self.interval):
            try:
                with self.factory() as db:
                    if not queue.heartbeat(db, self.job_id, self.worker_id, memory_mb()):
                        self.lost = True
                        return
            except Exception:  # noqa: BLE001 - a missed heartbeat is tolerated; recovery handles real loss
                log.warning("heartbeat failed", extra={"job_id": self.job_id, "worker_id": self.worker_id})


class _ShutdownAwareContext(JobContext):
    def __init__(self, *args: Any, stop_event: threading.Event | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._stop = stop_event

    def check(self) -> None:
        if self._stop is not None and self._stop.is_set():
            raise WorkerShutdown()
        super().check()


def run_job(
    job: Job,
    worker_id: str,
    settings: Settings | None = None,
    factory: Callable[[], Session] | None = None,
    stop_event: threading.Event | None = None,
) -> str:
    """Run a job this worker has claimed. Returns the job's resulting status."""
    settings = settings or get_settings()
    factory = factory or get_sessionmaker()
    job_type = JOB_TYPES[job.job_type]
    started = time.monotonic()
    extra = {
        "job_id": job.id,
        "job_type": job.job_type,
        "repository_id": job.repository_id,
        "worker_id": worker_id,
        "attempt": job.attempts,
    }
    log.info("job started", extra=extra)
    hb = _Heartbeat(job.id, worker_id, factory, settings.job_heartbeat_seconds)
    hb.start()
    ctx = _ShutdownAwareContext(
        job.id, worker_id, factory, job.timeout_seconds, job.checkpoint, job.attempts, stop_event=stop_event
    )
    try:
        result = job_type.handler(ctx, dict(job.payload), settings, factory)
        with factory() as db:
            queue.heartbeat(db, job.id, worker_id, memory_mb())  # final sample: short jobs may finish between beats
        with factory() as db:
            current = db.get(Job, job.id)
            if current is None or current.worker_id != worker_id or current.status != "running":
                return "lost"
            queue.complete(db, current, result)
        log.info("job completed", extra={**extra, "duration_ms": int((time.monotonic() - started) * 1000)})
        return "completed"
    except JobLost:
        log.warning("job lost to another worker", extra=extra)
        return "lost"
    except WorkerShutdown:
        with factory() as db:
            current = db.get(Job, job.id)
            if current is not None and current.worker_id == worker_id and current.status == "running":
                current.status, current.worker_id = "retrying", None
                current.attempts = max(0, current.attempts - 1)  # an orderly hand-back is not a failed attempt
                current.run_after = datetime.now(UTC)
                queue.event(db, current, "worker shutting down; job handed back to the queue", level="warning")
                db.commit()
        log.info("job released on shutdown", extra=extra)
        return "retrying"
    except JobCancelled:
        with factory() as db:
            current = db.get(Job, job.id)
            if current is not None:
                queue.mark_cancelled(db, current, "Cancelled by an administrator.")
        job_type.on_failure(dict(job.payload), "Cancelled by an administrator.", None, factory)
        log.info("job cancelled", extra=extra)
        return "cancelled"
    except Exception as exc:  # noqa: BLE001 - classified and recorded below
        retryable = classify(exc)
        message = job_type.message(exc)
        detail = "".join(traceback.format_exception(exc))
        with factory() as db:
            current = db.get(Job, job.id)
            if current is None or current.worker_id != worker_id:
                return "lost"
            will_retry = queue.fail(db, settings, current, message, detail, retryable)
        if not will_retry:
            job_type.on_failure(dict(job.payload), message, exc, factory)
        log.warning(
            "job failed",
            extra={**extra, "error_type": type(exc).__name__, "status": "retrying" if will_retry else "failed"},
        )
        return "retrying" if will_retry else "failed"
    finally:
        hb.stop_event.set()


def run_inline(job_id: int) -> None:
    """JOBS_EXECUTION=inline: run a just-enqueued job in this process (development and tests)."""
    factory = get_sessionmaker()
    worker_id = worker_identity("inline")
    with factory() as db:
        job = queue.claim_specific(db, job_id, worker_id)
    if job is not None:
        run_job(job, worker_id, factory=factory)
