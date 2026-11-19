"""Engineering activity ingestion, evidence-based progress assessment, human verification, publishing."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select

from app.activity.scheduler import schedule_due
from app.config import get_settings
from app.db import get_sessionmaker
from app.models import ActivitySyncState, GitHubActivity, GitHubRepository, Job, ProgressApprovalRecord
from app.security.webhooks import compute_signature
from tests.conftest import CSRF, sign_in
from tests.fake_github import REPO_ID


def _setup(client, github, public: bool = True) -> int:
    github.public_repo = public
    sign_in(client, github)
    resp = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF)
    assert resp.status_code == 201, resp.text
    return resp.json()["imported"][0]["id"]


def _sync(client, repo_id: int, full: bool = True) -> None:
    resp = client.post(f"/repositories/{repo_id}/activity/sync", json={"full": full}, headers=CSRF)
    assert resp.status_code == 202, resp.text


def _feature(client, slug: str, title: str, repo_id: int | None, **extra: Any) -> dict[str, Any]:
    resp = client.post(
        f"/projects/{slug}/features", json={"title": title, "repository_id": repo_id, **extra}, headers=CSRF
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["feature"]


def _project(client, slug: str) -> dict[int, dict[str, Any]]:
    return {f["id"]: f for f in client.get(f"/projects/{slug}/progress").json()["features"]}


def test_activity_ingestion_is_complete_and_idempotent(client, github):
    repo_id = _setup(client, github)
    _sync(client, repo_id)
    with get_sessionmaker()() as db:
        counts = dict(
            db.execute(select(GitHubActivity.activity_type, func.count()).group_by(GitHubActivity.activity_type)).all()
        )
        commit = db.scalar(select(GitHubActivity).where(GitHubActivity.external_id == "c" * 40))
    assert counts == {
        "commit": 2,
        "pull_request": 1,
        "pull_request_merged": 1,
        "issue": 2,
        "release": 1,
        "workflow_run": 1,
    }
    assert commit.changed_files == ["backend/app/main.py", "backend/app/models.py"]
    assert commit.title == "Add item catalogue endpoints" and commit.commit_sha == "c" * 40
    assert commit.repository_id == repo_id and commit.occurred_at is not None

    _sync(client, repo_id, full=False)  # re-ingesting the same activity creates no duplicates
    with get_sessionmaker()() as db:
        assert db.scalar(select(func.count()).select_from(GitHubActivity)) == 8

    summary = client.get("/activity/summary", params={"from": "2026-09-25", "to": "2026-11-15"}).json()
    assert summary["source"] == "github"
    assert summary["totals"]["by_type"]["commit"] == 2
    assert summary["calendar"]["total"] == 7  # contributions exclude CI runs and branch moves
    assert any(d["count"] for w in summary["calendar"]["weeks"] for d in w if d["date"] == "2026-11-09")
    assert [m["month"] for m in summary["monthly"]] == ["2026-10", "2026-11"]
    only_commits = client.get(
        "/activity/summary", params={"types": "commit", "from": "2026-09-25", "to": "2026-11-15"}
    ).json()
    assert {e["type"] for e in only_commits["recent"]} == {"commit"}
    assert client.get("/activity/summary", params={"types": "nonsense"}).status_code == 422
    assert (
        client.get("/activity/summary", params={"repository_id": 999, "from": "2026-09-25", "to": "2026-11-15"}).json()[
            "totals"
        ]["events"]
        == 0
    )


def test_public_activity_excludes_private_data(client, github):
    repo_id = _setup(client, github)
    _sync(client, repo_id)
    with get_sessionmaker()() as db:  # bring fixture dates into the public 12-month window
        for a in db.scalars(select(GitHubActivity)):
            a.occurred_at = datetime.now(UTC) - timedelta(days=3)
        db.commit()
    client.cookies.clear()
    data = client.get("/public/activity").json()
    assert data["source"] == "github"
    assert data["calendar"]["total"] == 7
    assert {e["type"] for e in data["events"]} <= {"commit", "pull-request", "release"}
    body = json.dumps(data)
    assert "Private roadmap note" not in body and "blocked on vendor" not in body  # issue titles never public
    assert next(s for s in data["stats"] if s["id"] == "issues")["value"] == 2  # only counts
    # Dates in the EngineeringActivity shape are date-only (the homepage formats them as such).
    day = r"^\d{4}-\d{2}-\d{2}$"
    assert all(re.match(day, r["updatedAt"]) for r in data["repositories"] if r["updatedAt"])
    assert all(re.match(day, e["date"]) for e in data["events"])


def test_private_repository_activity_is_never_public(client, github):
    repo_id = _setup(client, github, public=False)
    _sync(client, repo_id)
    client.cookies.clear()
    assert client.get("/public/activity").json() == {"source": "none"}


def _recent(repo_id: int | None = None) -> None:
    with get_sessionmaker()() as db:  # bring fixture dates into the public 12-month window
        q = select(GitHubActivity)
        if repo_id is not None:
            q = q.where(GitHubActivity.repository_id == repo_id)
        for a in db.scalars(q):
            a.occurred_at = datetime.now(UTC) - timedelta(days=3)
        db.commit()


def _private_contributions_on(monkeypatch) -> None:
    monkeypatch.setenv("PUBLIC_INCLUDE_PRIVATE_CONTRIBUTIONS", "true")
    get_settings.cache_clear()


def test_private_contributions_are_anonymous_counts_only(client, github, monkeypatch):
    repo_id = _setup(client, github, public=False)
    _sync(client, repo_id)
    _recent()
    client.cookies.clear()
    assert client.get("/public/activity").json() == {"source": "none"}  # off by default

    _private_contributions_on(monkeypatch)
    data = client.get("/public/activity").json()
    assert data["source"] == "github" and data["private_contributions"] == 7
    assert data["calendar"]["total"] == 7
    contributions = next(s for s in data["stats"] if s["id"] == "contributions")
    assert contributions["value"] == 7 and contributions["caption"] == "0 public · 7 private"
    assert data["public_contributions"] == 0
    days = [d for week in data["calendar"]["weeks"] for d in week]
    assert set().union(*(d.keys() for d in days)) == {"date", "count", "private"}  # counts only
    assert sum(d["private"] for d in days) == 7 and all(d["private"] == d["count"] for d in days)
    # Nothing identifying about the private repository leaves the backend.
    assert data["events"] == [] and data["repositories"] == []
    body = json.dumps(data)
    for leak in ("demo", "octo-admin", "Add item catalogue", "payments", "backend/app", "github.com", "main"):
        assert leak not in body, leak


def test_private_counts_add_to_public_activity(client, github, monkeypatch):
    public_id = _setup(client, github, public=True)
    _sync(client, public_id)
    client.patch(f"/repositories/{public_id}", json={"show_on_portfolio": True}, headers=CSRF)
    with get_sessionmaker()() as db:  # a second, private repository with the same history
        repo = db.get(GitHubRepository, public_id)
        clone = GitHubRepository(
            **{
                c.name: getattr(repo, c.name)
                for c in GitHubRepository.__table__.columns
                if c.name not in ("id", "github_repo_id", "full_name", "name")
            },
            github_repo_id=999_001,
            full_name="octo-admin/secret-lab",
            name="secret-lab",
        )
        clone.is_private, clone.visibility, clone.show_on_portfolio = True, "private", False
        db.add(clone)
        db.flush()
        for a in db.scalars(select(GitHubActivity).where(GitHubActivity.repository_id == public_id)).all():
            db.add(
                GitHubActivity(
                    repository_id=clone.id,
                    activity_type=a.activity_type,
                    external_id=f"p-{a.external_id}",
                    occurred_at=a.occurred_at,
                    title="Secret prototype work",
                    url="https://github.com/octo-admin/secret-lab",
                )
            )
        db.commit()
    _recent()
    client.cookies.clear()
    public_only = client.get("/public/activity").json()
    _private_contributions_on(monkeypatch)
    both = client.get("/public/activity").json()
    assert both["calendar"]["total"] == public_only["calendar"]["total"] * 2
    assert both["private_contributions"] == public_only["calendar"]["total"]
    assert both["public_contributions"] == public_only["public_contributions"] == public_only["calendar"]["total"]
    # Off: days carry no private share. On: each day's private share equals the cloned public history.
    public_days = [d for week in public_only["calendar"]["weeks"] for d in week]
    both_days = [d for week in both["calendar"]["weeks"] for d in week]
    assert all("private" not in d for d in public_days)
    for pub, mixed in zip(public_days, both_days, strict=True):
        assert mixed["date"] == pub["date"]
        assert mixed["private"] == pub["count"] and mixed["count"] == pub["count"] * 2
    assert both["events"] == public_only["events"] and both["repositories"] == public_only["repositories"]
    assert "secret" not in json.dumps(both).lower()


def test_assessment_rules_and_human_verification(client, github):
    repo_id = _setup(client, github)
    _sync(client, repo_id)
    slug = "demo-project"
    item = _feature(
        client,
        slug,
        "Item catalogue",
        repo_id,
        keywords=["items"],
        priority="high",
        manual_notes="internal: do not publish",
    )
    telemetry = _feature(client, slug, "Telemetry ingestion", repo_id)
    health = _feature(client, slug, "Health check endpoint", repo_id, keywords=["health"])
    payments = _feature(client, slug, "Payments integration", repo_id)
    reports = _feature(client, slug, "Report export", repo_id)
    orphan = _feature(client, slug, "Mobile app", None)

    resp = client.post(f"/projects/{slug}/assess", headers=CSRF)
    assert resp.status_code == 202, resp.text
    features = _project(client, slug)
    suggested = {f["title"]: (f["suggested_status"], f["assessment"]["confidence"]) for f in features.values()}
    assert suggested["Item catalogue"][0] == "completed"  # implementation + tests importing it + CI passing
    assert suggested["Telemetry ingestion"] == ("planned", "medium")
    assert suggested["Health check endpoint"][0] == "in_progress"  # implemented, no tests
    assert suggested["Payments integration"] == ("in_progress", "low")  # only a recent commit mentions it
    assert suggested["Report export"][0] == "blocked"  # open issue labelled "blocked"
    assert suggested["Mobile app"] == ("unable_to_verify", "high")
    # Suggestions are never auto-approved, and every one carries rationale + evidence.
    assert all(f["approved_status"] is None for f in features.values())
    it = features[item["id"]]
    kinds = {e["kind"] for e in it["evidence"]}
    assert {"symbol", "test", "workflow_run"} <= kinds
    assert all(r["text"] for r in it["assessment"]["rationale"])
    assert it["assessment"]["signals"]["ci"] == "passing"
    sym = next(e for e in it["evidence"] if e["kind"] == "symbol")
    assert sym["url"].startswith("https://github.com/octo-admin/demo/blob/") and "#L" in sym["url"]
    assert len(client.get("/progress/review-queue").json()["features"]) == 6

    client.cookies.clear()
    assert client.get(f"/public/projects/{slug}/progress").status_code == 404  # nothing approved yet
    sign_in(client, github)

    # Human verification.
    assert client.post(f"/features/{item['id']}/accept", json={"note": "checked"}, headers=CSRF).status_code == 200
    r = client.post(f"/features/{reports['id']}/status", json={"status": "blocked"}, headers=CSRF)
    assert r.status_code == 409  # a reason is required to block
    r = client.post(
        f"/features/{reports['id']}/status",
        json={"status": "blocked", "blocked_reason": "Waiting for vendor API access"},
        headers=CSRF,
    )
    assert r.json()["feature"]["approved_status"] == "blocked"
    r = client.post(f"/features/{health['id']}/status", json={"status": "planned", "note": "rewriting"}, headers=CSRF)
    assert r.json()["feature"]["approved_status"] == "planned"
    assert r.json()["feature"]["suggested_status"] == "in_progress"  # suggestion kept separately
    client.post(f"/features/{health['id']}/notes", json={"note": "needs tests"}, headers=CSRF)
    client.post(
        f"/features/{health['id']}/evidence",
        json={"kind": "manual", "reference": "Design doc", "url": "https://example.test/doc"},
        headers=CSRF,
    )
    client.post(f"/features/{item['id']}/completion-date", json={"completed_on": "2026-11-09"}, headers=CSRF)
    hist = client.get(f"/features/{health['id']}/history").json()
    assert [a["action"] for a in hist["approvals"]] == ["evidence", "note", "override"]
    with get_sessionmaker()() as db:
        assert db.scalar(select(func.count()).select_from(ProgressApprovalRecord)) == 6

    client.cookies.clear()
    pub = client.get(f"/public/projects/{slug}/progress").json()
    titles = {f["title"]: f for f in pub["features"]}
    assert set(titles) == {"Item catalogue", "Report export", "Health check endpoint"}  # approved only
    assert titles["Item catalogue"]["status"] == "completed"
    assert titles["Item catalogue"]["completed_on"] == "2026-11-09"
    assert titles["Item catalogue"]["evidence"]  # public repo → links to code
    body = json.dumps(pub)
    for secret in ("internal: do not publish", "needs tests", "Waiting for vendor", "Design doc"):
        assert secret not in body
    assert pub["summary"]["last_verified"] and pub["summary"]["completed_percent"] == 33
    _ = (telemetry, payments, orphan)


def test_push_ingests_activity_and_proposes_updates(client, github):
    """Acceptance: a relevant push is ingested, affected features are identified and updates are proposed."""
    repo_id = _setup(client, github)
    slug = "demo-project"
    telemetry = _feature(client, slug, "Telemetry ingestion", repo_id)
    client.post(f"/projects/{slug}/assess", headers=CSRF)
    assert _project(client, slug)[telemetry["id"]]["suggested_status"] == "planned"

    github.set_file(
        "backend/app/telemetry.py",
        'def ingest_telemetry(stream):\n    """Ingest telemetry frames."""\n    return list(stream)\n',
    )
    payload = {
        "ref": "refs/heads/main",
        "before": "a" * 40,
        "after": github.head_sha,
        "repository": {"id": REPO_ID},
        "pusher": {"name": "octo-admin"},
        "sender": {"login": "octo-admin"},
        "head_commit": {"id": github.head_sha, "timestamp": "2026-11-16T10:00:00Z"},
        "commits": [
            {
                "id": github.head_sha,
                "message": "Add telemetry ingestion",
                "timestamp": "2026-11-16T10:00:00Z",
                "author": {"username": "octo-admin"},
                "added": ["backend/app/telemetry.py"],
                "modified": [],
                "removed": [],
                "url": "https://github.com/octo-admin/demo/commit/x",
            }
        ],
    }
    body = json.dumps(payload).encode()
    resp = client.post(
        "/webhooks/github",
        content=body,
        headers={
            "content-type": "application/json",
            "x-github-event": "push",
            "x-github-delivery": "push-1",
            "x-hub-signature-256": compute_signature("test-webhook-secret", body),
        },
    )
    assert resp.status_code == 200 and "recorded push" in resp.json()["outcome"]

    with get_sessionmaker()() as db:
        commit = db.scalar(
            select(GitHubActivity).where(
                GitHubActivity.external_id == github.head_sha, GitHubActivity.activity_type == "commit"
            )
        )
        assert commit.source == "webhook" and commit.changed_files == ["backend/app/telemetry.py"]
        jobs = {j.job_type: j.status for j in db.scalars(select(Job))}
    assert jobs["scan"] == "completed" and jobs["progress"] == "completed"

    f = _project(client, slug)[telemetry["id"]]
    assert f["suggested_status"] == "in_progress"  # implementation now exists (no tests yet)
    assert f["approved_status"] is None  # proposed, not applied
    assert "backend/app/telemetry.py" in f["assessment"]["affected_by"]
    assert f["assessment"]["trigger"] == "scan" and f["assessment"]["commit_sha"] == github.head_sha
    assert any(e["kind"] in ("symbol", "file") and "telemetry" in e["reference"] for e in f["evidence"])
    assert [q["id"] for q in client.get("/progress/review-queue").json()["features"]] == [telemetry["id"]]


def test_scheduler_avoids_redundant_work(client, github):
    repo_id = _setup(client, github)
    settings = get_settings()
    with get_sessionmaker()() as db:
        first = schedule_due(db, settings)
        assert len(first) == 1 and db.get(Job, first[0]).payload["full"] is True
        assert schedule_due(db, settings) == []  # already queued (idempotency)
    from app.jobs.runner import run_inline

    run_inline(first[0])
    with get_sessionmaker()() as db:
        result = db.get(Job, first[0]).result
        assert result["head_changed"] is False and "scan_job_id" not in result  # unchanged head → no re-scan
        assert schedule_due(db, settings) == []  # synced moments ago
        state = db.get(ActivitySyncState, repo_id)
        state.last_incremental_at = datetime.now(UTC) - timedelta(hours=2)
        db.commit()
        again = schedule_due(db, settings)
        assert len(again) == 1 and db.get(Job, again[0]).payload["full"] is False  # incremental this time
    github.set_file("backend/app/extra.py", "def extra():\n    return 1\n")
    run_inline(again[0])
    with get_sessionmaker()() as db:
        assert db.get(Job, again[0]).result["head_changed"] is True
        assert "scan_job_id" in db.get(Job, again[0]).result  # head moved → exactly one scan queued
