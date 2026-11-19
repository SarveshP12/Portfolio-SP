"""Background worker.

    python -m app.worker                      # run until stopped (Ctrl+C / SIGTERM)
    python -m app.worker --concurrency 4      # parallel job threads
    python -m app.worker --once               # drain runnable jobs, then exit
    python -m app.worker --types scan         # only some job types

Run as many worker processes as needed (on any host that can reach the
database). Jobs are claimed with FOR UPDATE SKIP LOCKED, so workers never
process the same job twice. A worker that dies stops heart-beating; another
worker re-queues its job after JOB_STALE_SECONDS and resumes from the job's
checkpoint. Ctrl+C / SIGTERM hand running jobs back to the queue at the next
safe point.
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
import time

from app.activity.profile import schedule_profile
from app.activity.scheduler import schedule_due
from app.config import get_settings
from app.db import get_sessionmaker
from app.jobs import queue
from app.jobs.handlers import reconcile_orphans
from app.jobs.runner import run_job, worker_identity
from app.logging_config import configure_logging
from app.maintenance import apply_retention

log = logging.getLogger("sarvesh_os.worker")
RECOVERY_INTERVAL_SECONDS = 30


def _loop(
    index: int, stop: threading.Event, job_types: tuple[str, ...] | None, once: bool, processed: list[int]
) -> None:
    settings = get_settings()
    factory = get_sessionmaker()
    worker_id = worker_identity(f"t{index}")
    last_recovery = 0.0
    last_retention = 0.0
    while not stop.is_set():
        if index == 0 and time.monotonic() - last_recovery > RECOVERY_INTERVAL_SECONDS:
            last_recovery = time.monotonic()
            try:
                with factory() as db:
                    recovered = queue.recover_abandoned(db, settings)
                    reconcile_orphans(db, settings)
                    if not once:
                        schedule_due(db, settings)
                        schedule_profile(db, settings)
                    if not once and time.monotonic() - last_retention > settings.retention_interval_minutes * 60:
                        last_retention = time.monotonic()
                        apply_retention(db, settings)
                if recovered:
                    log.warning("recovered abandoned jobs", extra={"worker_id": worker_id, "status": str(recovered)})
            except Exception:  # noqa: BLE001 - keep the worker alive
                log.exception("recovery pass failed", extra={"worker_id": worker_id})
        try:
            with factory() as db:
                job = queue.claim_next(db, worker_id, job_types)
        except Exception:  # noqa: BLE001
            log.exception("claim failed", extra={"worker_id": worker_id})
            job = None
        if job is None:
            if once:
                return
            stop.wait(settings.worker_poll_seconds)
            continue
        run_job(job, worker_id, settings, factory, stop_event=stop)
        processed.append(job.id)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.worker")
    parser.add_argument("--concurrency", type=int, default=None)
    parser.add_argument("--once", action="store_true", help="drain runnable jobs and exit")
    parser.add_argument("--types", default="", help="comma-separated job types (default: all)")
    args = parser.parse_args(argv)
    configure_logging()
    settings = get_settings()
    concurrency = max(1, args.concurrency or settings.worker_concurrency)
    job_types = tuple(t for t in args.types.split(",") if t) or None
    stop = threading.Event()

    def _stop(signum: int, _frame: object) -> None:
        log.info("stop requested; finishing at the next safe point", extra={"status": f"signal {signum}"})
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGBREAK", None)):
        if sig is not None:
            signal.signal(sig, _stop)
    log.info("worker starting", extra={"worker_id": worker_identity(), "status": f"concurrency={concurrency}"})
    processed: list[int] = []
    threads = [
        threading.Thread(target=_loop, args=(i, stop, job_types, args.once, processed), name=f"worker-{i}")
        for i in range(concurrency)
    ]
    for t in threads:
        t.start()
    try:
        while any(t.is_alive() for t in threads):
            for t in threads:
                t.join(timeout=0.5)
    except KeyboardInterrupt:
        stop.set()
        for t in threads:
            t.join()
    log.info("worker stopped", extra={"worker_id": worker_identity(), "status": f"processed={len(processed)}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
