"""The daily cron (`python -m app.daily_sync`) and the homepage limits: 7 recent events, every shown repository."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app import daily_sync
from app.api.activity import MAX_PUBLIC_EVENTS
from app.db import get_sessionmaker
from app.models import GitHubActivity, GitHubProfileContributions, GitHubRepository, Job
from tests.conftest import CSRF, sign_in
from tests.fake_github import REPO_ID
from tests.test_profile_contributions import _collection


def _import(client, github) -> int:
    github.public_repo = True
    sign_in(client, github)
    resp = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF)
    assert resp.status_code == 201, resp.text
    return resp.json()["imported"][0]["id"]


def test_daily_sync_refreshes_profile_and_activity(client, github):
    _import(client, github)
    github.contributions = _collection()
    with get_sessionmaker()() as db:
        db.query(Job).delete()  # the import may have queued its own jobs; start from a clean queue
        db.commit()

    assert daily_sync.main() == 0
    with get_sessionmaker()() as db:
        jobs = {(j.job_type, j.status, j.created_by) for j in db.scalars(select(Job))}
        assert ("profile", "completed", "system:cron") in jobs
        assert ("activity", "completed", "system:cron") in jobs
        profile = db.get(GitHubProfileContributions, "octo-admin")
        assert profile is not None and profile.total_contributions == 10 and profile.fetched_at is not None
        assert db.scalar(select(func.count()).select_from(GitHubActivity)) > 0

    # A second run is safe: it re-queues and completes again without duplicating activity.
    with get_sessionmaker()() as db:
        before = db.scalar(select(func.count()).select_from(GitHubActivity))
    assert daily_sync.main() == 0
    with get_sessionmaker()() as db:
        assert db.scalar(select(func.count()).select_from(GitHubActivity)) == before


def test_daily_sync_reports_failure(client, github):
    _import(client, github)
    github.graphql_errors = [{"type": "FORBIDDEN", "message": "Resource not accessible"}]
    assert daily_sync.main() == 1
    with get_sessionmaker()() as db:
        assert db.scalar(select(Job.status).where(Job.job_type == "profile")) == "failed"


def test_daily_sync_without_admin_does_nothing(client, github):
    assert daily_sync.enqueue_daily() == []


def test_homepage_shows_seven_events_and_every_shown_repository(client, github):
    repo_id = _import(client, github)
    now = datetime.now(UTC)
    with get_sessionmaker()() as db:
        source = db.get(GitHubRepository, repo_id)
        assert source is not None
        for n in range(5):  # five more portfolio-visible public repositories
            db.add(
                GitHubRepository(
                    integration_id=source.integration_id,
                    github_repo_id=900_000 + n,
                    owner_login=source.owner_login,
                    name=f"extra-{n}",
                    full_name=f"{source.owner_login}/extra-{n}",
                    html_url=f"https://github.com/{source.owner_login}/extra-{n}",
                    visibility="public",
                    is_private=False,
                    show_on_portfolio=True,
                    pushed_at=now - timedelta(days=n),
                )
            )
        for n in range(12):
            db.add(
                GitHubActivity(
                    repository_id=repo_id,
                    activity_type="commit",
                    external_id=f"{n:040x}",
                    occurred_at=now - timedelta(hours=n),
                    title=f"commit {n}",
                )
            )
        db.commit()
    client.cookies.clear()
    data = client.get("/public/activity").json()
    assert len(data["events"]) == MAX_PUBLIC_EVENTS == 7
    assert [e["description"] for e in data["events"]] == [f"commit {n}" for n in range(7)]  # newest first
    assert len(data["repositories"]) == 6
