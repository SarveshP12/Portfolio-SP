"""Whole-profile contribution calendar: GraphQL parsing, the scheduled refresh job, the admin routes and what
the public activity endpoint may show under each privacy setting."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select

from app.activity.profile import QUERY, parse_collection, schedule_profile
from app.config import get_settings
from app.db import get_sessionmaker
from app.models import GitHubProfileContributions, Job
from tests.conftest import CSRF, sign_in

TODAY = datetime.now(UTC).date()
D1, D2, D3 = (TODAY - timedelta(days=n) for n in (3, 2, 1))


def _repo(private: bool, nodes: list[dict[str, Any]], more: bool = False) -> dict[str, Any]:
    return {
        "repository": {"isPrivate": private},
        "contributions": {"totalCount": len(nodes), "pageInfo": {"hasNextPage": more}, "nodes": nodes},
    }


def _collection(restricted: int = 0, truncated: bool = False) -> dict[str, Any]:
    """10 contributions: D1 5, D2 3, D3 2. Private and dated: 2 commits on D1, 1 issue on D2."""
    at = lambda d: f"{d.isoformat()}T12:00:00Z"  # noqa: E731
    return {
        "contributionCalendar": {
            "totalContributions": 10,
            "weeks": [
                {
                    "contributionDays": [
                        {"date": D1.isoformat(), "contributionCount": 5},
                        {"date": D2.isoformat(), "contributionCount": 3},
                        {"date": D3.isoformat(), "contributionCount": 2},
                    ]
                }
            ],
        },
        "restrictedContributionsCount": restricted,
        "totalRepositoryContributions": 1,
        "totalCommitContributions": 7,
        "totalIssueContributions": 2,
        "totalPullRequestContributions": 1,
        "totalPullRequestReviewContributions": 0,
        "commitContributionsByRepository": [
            _repo(True, [{"occurredAt": at(D1), "commitCount": 2}], more=truncated),
            _repo(False, [{"occurredAt": at(D1), "commitCount": 3}, {"occurredAt": at(D3), "commitCount": 2}]),
        ],
        "issueContributionsByRepository": [
            _repo(True, [{"occurredAt": at(D2)}]),
            _repo(False, [{"occurredAt": at(D2)}]),
        ],
        "pullRequestContributionsByRepository": [_repo(False, [{"occurredAt": at(D2)}])],
        "pullRequestReviewContributionsByRepository": [],
    }


def _private_on(monkeypatch) -> None:
    monkeypatch.setenv("PUBLIC_INCLUDE_PRIVATE_CONTRIBUTIONS", "true")
    get_settings.cache_clear()


def _days(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {d["date"]: d for week in data["calendar"]["weeks"] for d in week}


def _refresh(client, github, collection: dict[str, Any] | None = None) -> None:
    github.contributions = collection if collection is not None else _collection()
    resp = client.post("/activity/profile/sync", headers=CSRF)
    assert resp.status_code == 202, resp.text


def test_parse_collection_counts_the_private_share():
    parsed = parse_collection(_collection())
    assert parsed["total"] == 10 and parsed["private"] == 3 and parsed["restricted"] == 0
    assert parsed["private_days"] == {D1.isoformat(): 2, D2.isoformat(): 1}
    assert parsed["split_complete"] is True
    assert parsed["by_type"]["commits"] == {"total": 7, "private": 2}
    assert parsed["by_type"]["issues"] == {"total": 2, "private": 1}
    assert parsed["by_type"]["pullRequests"] == {"total": 1, "private": 0}

    # Undated private work counts towards the total; a truncated private list marks the split inexact.
    assert parse_collection(_collection(restricted=4))["private"] == 7
    assert parse_collection(_collection(truncated=True))["split_complete"] is False
    # A private share never exceeds its day or the whole total.
    bad = _collection(restricted=50)
    bad["commitContributionsByRepository"][0]["contributions"]["nodes"][0]["commitCount"] = 99
    parsed = parse_collection(bad)
    assert parsed["private_days"][D1.isoformat()] == 5 and parsed["private"] == 10


def test_query_never_asks_for_identifying_fields():
    for field in ("name", "url", "message", "title", "body", "owner", "nameWithOwner"):
        assert f" {field} " not in f" {QUERY.replace('{', ' ').replace('}', ' ')} ", field


def test_profile_refresh_and_public_split(client, github, monkeypatch):
    _private_on(monkeypatch)
    sign_in(client, github)
    _refresh(client, github)
    assert github.graphql_requests[-1]["variables"]["login"] == "octo-admin"

    status = client.get("/activity/profile").json()
    assert status["login"] == "octo-admin" and status["fetched_at"] and status["last_error"] is None
    assert status["total_contributions"] == 10 and status["private_contributions"] == 3

    client.cookies.clear()
    data = client.get("/public/activity").json()
    assert data["source"] == "github" and data["contributions_source"] == "profile"
    assert data["profile_fetched_at"]
    assert data["calendar"]["total"] == 10 and data["calendar"]["private"] == 3
    assert data["public_contributions"] == 7 and data["private_contributions"] == 3
    days = _days(data)
    assert days[D1.isoformat()] == {"date": D1.isoformat(), "count": 5, "private": 2}
    assert days[D3.isoformat()]["private"] == 0
    stats = {s["id"]: s for s in data["stats"]}
    assert stats["contributions"]["value"] == 10 and stats["contributions"]["caption"] == "7 public · 3 private"
    assert stats["pullRequests"]["value"] == 1 and stats["issues"]["value"] == 1  # public only
    assert data["events"] == [] and data["repositories"] == []


def test_split_hidden_per_day_when_not_exact(client, github, monkeypatch):
    _private_on(monkeypatch)
    sign_in(client, github)
    _refresh(client, github, _collection(restricted=4))
    client.cookies.clear()
    data = client.get("/public/activity").json()
    assert data["private_contributions"] == 7 and data["public_contributions"] == 3
    assert "private" not in data["calendar"]
    assert all("private" not in d for d in _days(data).values())


def test_private_work_removed_when_setting_off(client, github):
    sign_in(client, github)
    _refresh(client, github)
    client.cookies.clear()
    data = client.get("/public/activity").json()
    assert data["contributions_source"] == "profile"
    assert data["calendar"]["total"] == 7 and data["private_contributions"] == 0
    days = _days(data)
    assert days[D1.isoformat()]["count"] == 3 and days[D2.isoformat()]["count"] == 2
    assert all("private" not in d for d in days.values())
    assert next(s for s in data["stats"] if s["id"] == "contributions")["caption"] == "last 12 months"


def test_profile_not_published_when_private_cannot_be_separated(client, github):
    sign_in(client, github)
    _refresh(client, github, _collection(restricted=4))
    client.cookies.clear()
    assert client.get("/public/activity").json() == {"source": "none"}


def test_failed_refresh_keeps_last_snapshot_and_records_error(client, github, monkeypatch):
    _private_on(monkeypatch)
    sign_in(client, github)
    _refresh(client, github)
    github.graphql_errors = [{"type": "FORBIDDEN", "message": "Resource not accessible"}]
    client.post("/activity/profile/sync", headers=CSRF)
    status = client.get("/activity/profile").json()
    assert "Resource not accessible" in status["last_error"]
    assert status["total_contributions"] == 10  # previous snapshot still served
    with get_sessionmaker()() as db:
        job = db.scalars(select(Job).where(Job.job_type == "profile").order_by(Job.id.desc())).first()
        assert job is not None and job.status == "failed"
    client.cookies.clear()
    assert client.get("/public/activity").json()["calendar"]["total"] == 10


def test_scheduler_queues_on_interval_only(client, github, monkeypatch):
    sign_in(client, github)
    github.contributions = _collection()
    settings = get_settings()
    with get_sessionmaker()() as db:
        assert schedule_profile(db, settings) is not None
        assert schedule_profile(db, settings) is None  # one active job at a time
        db.query(Job).filter(Job.job_type == "profile").update({"status": "completed"})
        db.add(GitHubProfileContributions(login="octo-admin", last_attempt_at=datetime.now(UTC)))
        db.commit()
        assert schedule_profile(db, settings) is None  # attempted within the interval
        later = datetime.now(UTC) + timedelta(minutes=settings.github_profile_sync_interval_minutes + 1)
        assert schedule_profile(db, settings, now=later) is not None

    monkeypatch.setenv("GITHUB_PROFILE_SYNC_INTERVAL_MINUTES", "0")
    get_settings.cache_clear()
    with get_sessionmaker()() as db:
        assert schedule_profile(db, get_settings()) is None


def test_no_profile_without_admin_connection(client, github):
    with get_sessionmaker()() as db:
        assert schedule_profile(db, get_settings()) is None
    sign_in(client, github)
    client.post("/auth/logout", headers=CSRF)
    assert client.post("/activity/profile/sync", headers=CSRF).status_code in (401, 403)


def test_profile_routes_are_admin_only(client, github):
    assert client.get("/activity/profile").status_code == 401
    sign_in(client, github)
    assert client.post("/activity/profile/sync").status_code == 403  # CSRF header required
    body = json.dumps(client.get("/activity/profile").json())
    assert "ghu_" not in body and "token" not in body.lower()
    assert isinstance(date.fromisoformat(TODAY.isoformat()), date)
