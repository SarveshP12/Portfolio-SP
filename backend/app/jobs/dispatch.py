"""Hand a freshly enqueued job to its executor."""

from __future__ import annotations

from fastapi import BackgroundTasks

from app.config import Settings


def dispatch(background: BackgroundTasks | None, settings: Settings, job_id: int) -> None:
    """worker mode (default): nothing to do — a `python -m app.worker` process claims the job.
    inline mode (dev/tests): run it after the response, through the same job machinery."""
    if settings.jobs_execution.lower() == "inline" and background is not None:
        from app.jobs.runner import run_inline

        background.add_task(run_inline, job_id)
