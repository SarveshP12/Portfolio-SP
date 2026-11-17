"""Durable jobs: a worker process is hard-killed mid-analysis of a large repository, a new worker
process starts, recovers the abandoned job and resumes from the last committed batch.

The worker runs as a real separate OS process (`python -m tests.worker_harness` → app.worker),
sharing the test's SQLite database file.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select

from app.config import get_settings
from app.db import get_sessionmaker
from app.jobs import queue
from app.jobs.handlers import enqueue_documentation_job
from app.models import CodeAnalysis, CodeFile, DocumentationVersion, GitHubRepository, GraphNode, Job, JobEvent
from tests.conftest import CSRF, VIEWER_ID, sign_in
from tests.fake_github import REPO_ID
from tests.worker_harness import large_repo

BACKEND = Path(__file__).resolve().parents[1]
LARGE = 1_500  # well past the old 800-file cap


def _import(client, github) -> int:
    github.public_repo = True
    github.set_files(large_repo(LARGE))
    sign_in(client, github)
    resp = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF)
    assert resp.status_code == 201, resp.text
    return resp.json()["imported"][0]["id"]


def _enqueue_docs(repo_id: int) -> int:
    with get_sessionmaker()() as db:
        _, job = enqueue_documentation_job(db, get_settings(), db.get(GitHubRepository, repo_id), "manual", "test")
        return job.id


def _worker(stats: Path, delay: float, log: Path) -> subprocess.Popen:
    env = {
        **os.environ,
        "HARNESS_BLOB_DELAY": str(delay),
        "ANALYSIS_BATCH_SIZE": "50",
        "ANALYSIS_FETCH_WORKERS": "4",
        "PYTHONPATH": str(BACKEND),
    }
    return subprocess.Popen(
        [sys.executable, "-m", "tests.worker_harness", str(LARGE), str(stats)],
        cwd=BACKEND,
        env=env,
        stdout=log.open("w"),
        stderr=subprocess.STDOUT,
    )


def _job(job_id: int) -> Job:
    with get_sessionmaker()() as db:
        job = db.get(Job, job_id)
        assert job is not None
        db.expunge(job)
        return job


def _code_files(repo_id: int) -> int:
    with get_sessionmaker()() as db:
        return int(db.scalar(select(func.count()).select_from(CodeFile).where(CodeFile.repository_id == repo_id)))


def test_worker_crash_resumes_from_checkpoint(client, github, tmp_path):
    repo_id = _import(client, github)
    job_id = _enqueue_docs(repo_id)

    # 1. First worker: slowed down so it can be killed part-way through the analysis stage.
    first = _worker(tmp_path / "w1.json", 0.01, tmp_path / "w1.log")
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if _code_files(repo_id) >= 300:
            break
        assert first.poll() is None, (tmp_path / "w1.log").read_text()
        time.sleep(0.2)
    first.kill()  # hard kill (TerminateProcess): no cleanup, no hand-back
    first.wait(30)

    crashed = _job(job_id)
    committed = _code_files(repo_id)
    assert crashed.status == "running" and crashed.worker_id  # what a dead worker leaves behind
    assert crashed.checkpoint.get("analysis_id"), crashed.checkpoint
    assert 300 <= committed < LARGE
    assert crashed.files_total and crashed.files_total >= LARGE

    # 2. The heartbeat goes stale (simulated instead of waiting JOB_STALE_SECONDS).
    with get_sessionmaker()() as db:
        db.get(Job, job_id).heartbeat_at = datetime.now(UTC) - timedelta(hours=1)
        db.commit()

    # 3. A new worker process starts: its recovery pass re-queues the job, then it resumes it.
    second = _worker(tmp_path / "w2.json", 0, tmp_path / "w2.log")
    assert second.wait(600) == 0, (tmp_path / "w2.log").read_text()[-3000:]
    resumed_fetches = json.loads((tmp_path / "w2.json").read_text())["blobs"]

    done = _job(job_id)
    assert done.status == "completed", (done.status, done.error)
    assert done.attempts == 2 and done.worker_id != crashed.worker_id
    with get_sessionmaker()() as db:
        events = [e.message for e in db.scalars(select(JobEvent).where(JobEvent.job_id == job_id))]
        assert any("stopped responding" in m for m in events), events
        version = db.scalar(select(DocumentationVersion).order_by(DocumentationVersion.id.desc()))
        assert version.status in ("succeeded", "partial")
        # The same analysis record was resumed, not restarted.
        analyses = db.scalars(select(CodeAnalysis).where(CodeAnalysis.repository_id == repo_id)).all()
        assert [a.id for a in analyses] == [crashed.checkpoint["analysis_id"]]
        nodes = db.scalar(select(func.count()).select_from(GraphNode))
        assert nodes >= LARGE

    final = _code_files(repo_id)
    print(
        f"\nRECOVERY committed_before_kill={committed} final_files={final} refetched_after_restart={resumed_fetches} "
        f"attempts={done.attempts} files_total={done.files_total}"
    )
    assert final >= LARGE
    # Completed work was kept: the new worker only fetched what the dead one had not committed.
    assert resumed_fetches <= final - committed + 50, (resumed_fetches, final, committed)
    assert resumed_fetches < final


def test_cancel_and_retry_by_admin_only(client, github):
    github.public_repo = True
    sign_in(client, github)
    repo_id = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF).json()["imported"][
        0
    ]["id"]
    job_id = _enqueue_docs(repo_id)

    sign_in(client, github, VIEWER_ID, "octo-viewer")
    assert client.post(f"/jobs/{job_id}/cancel", headers=CSRF).status_code == 403
    sign_in(client, github)
    resp = client.post(f"/jobs/{job_id}/cancel", headers=CSRF)
    assert resp.status_code == 200 and resp.json()["job"]["status"] == "cancelled"
    assert client.post(f"/jobs/{job_id}/cancel", headers=CSRF).status_code == 409

    resp = client.post(f"/jobs/{job_id}/retry", headers=CSRF)
    assert resp.status_code == 200, resp.text
    assert _job(job_id).status in ("queued", "completed", "running")  # inline mode may run it immediately
    detail = client.get(f"/jobs/{job_id}").json()
    assert {"stage", "files_processed", "files_total", "attempts", "worker_id"} <= set(detail["job"])


def test_out_of_attempts_job_fails_safely():
    settings = get_settings()
    with get_sessionmaker()() as db:
        job = Job(
            job_type="activity",
            status="running",
            payload={},
            attempts=settings.job_max_attempts,
            max_attempts=settings.job_max_attempts,
            worker_id="dead",
            heartbeat_at=datetime.now(UTC) - timedelta(hours=2),
        )
        db.add(job)
        db.commit()
        assert queue.recover_abandoned(db, settings) == []
        db.refresh(job)
        assert job.status == "failed" and "no attempts remain" in (job.error or "")
