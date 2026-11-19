"""Retention prunes operational records only, never evidence (T-003)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.config import get_settings
from app.db import get_sessionmaker
from app.maintenance import apply_retention
from app.models import (
    AdminSession,
    CodeAnalysis,
    DocumentationVersion,
    GitHubActivity,
    GitHubWebhookDelivery,
    GraphVersion,
    Job,
    JobEvent,
    RepositoryScan,
)
from tests.conftest import CSRF, sign_in
from tests.fake_github import REPO_ID

EVIDENCE = (GitHubActivity, RepositoryScan, CodeAnalysis, GraphVersion, DocumentationVersion)


def _counts(db, models) -> dict[str, int]:
    return {m.__name__: db.scalar(select(func.count()).select_from(m)) or 0 for m in models}


def _build_history(client, github) -> None:
    github.public_repo = True
    sign_in(client, github)
    repo_id = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF).json()["imported"][
        0
    ]["id"]
    assert client.post(f"/repositories/{repo_id}/sync", headers=CSRF).status_code == 202
    assert client.post(f"/repositories/{repo_id}/documentation", headers=CSRF).status_code == 202
    assert client.post(f"/repositories/{repo_id}/activity/sync", json={"full": True}, headers=CSRF).status_code == 202
    with get_sessionmaker()() as db:
        db.add(GitHubWebhookDelivery(delivery_id="old-delivery", event="push"))
        db.add(Job(job_type="scan", repository_id=repo_id, status="queued", idempotency_key="still-active"))
        db.commit()


def test_nothing_recent_is_removed(client, github):
    _build_history(client, github)
    with get_sessionmaker()() as db:
        before = _counts(db, (*EVIDENCE, Job, JobEvent, GitHubWebhookDelivery, AdminSession))
        assert apply_retention(db, get_settings()) == {"sessions": 0, "jobs": 0, "webhook_deliveries": 0}
        assert _counts(db, (*EVIDENCE, Job, JobEvent, GitHubWebhookDelivery, AdminSession)) == before


def test_old_operational_records_go_and_evidence_stays(client, github):
    _build_history(client, github)
    later = datetime.now(UTC) + timedelta(days=100)
    with get_sessionmaker()() as db:
        evidence = _counts(db, EVIDENCE)
        assert all(evidence.values()), evidence  # the workflow really produced evidence
        finished = db.scalar(select(func.count()).select_from(Job).where(Job.status == "completed"))
        assert finished

        removed = apply_retention(db, get_settings(), now=later)

        assert removed["jobs"] == finished
        assert removed["webhook_deliveries"] >= 1 and removed["sessions"] >= 1
        assert _counts(db, EVIDENCE) == evidence  # evidence untouched
        remaining = db.scalars(select(Job)).all()
        assert [j.idempotency_key for j in remaining] == ["still-active"]  # active jobs untouched
        assert not db.scalars(select(JobEvent).where(JobEvent.job_id.not_in([j.id for j in remaining]))).all()


def test_zero_days_keeps_everything(client, github, monkeypatch):
    _build_history(client, github)
    monkeypatch.setenv("RETENTION_JOB_DAYS", "0")
    monkeypatch.setenv("RETENTION_WEBHOOK_DAYS", "0")
    get_settings.cache_clear()
    with get_sessionmaker()() as db:
        removed = apply_retention(db, get_settings(), now=datetime.now(UTC) + timedelta(days=1000))
        assert removed["jobs"] == 0 and removed["webhook_deliveries"] == 0
