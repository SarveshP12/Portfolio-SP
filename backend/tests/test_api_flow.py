"""End-to-end: sign in → connect → discover → import → scan → inspect → disconnect."""

from __future__ import annotations

from sqlalchemy import select

from app.db import get_sessionmaker
from app.models import GitHubIntegration, RepositoryFile
from app.security.webhooks import compute_signature
from tests.conftest import ADMIN_ID, CSRF, VIEWER_ID, sign_in
from tests.fake_github import REPO_ID


def _import(client) -> int:
    resp = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF)
    assert resp.status_code == 201, resp.text
    return resp.json()["imported"][0]["id"]


def test_requires_sign_in(client):
    assert client.get("/repositories").status_code == 401
    assert client.get("/auth/me").status_code == 401


def test_unlisted_user_is_refused_and_token_revoked(client, github):
    resp = sign_in(client, github, user_id=9999, login="stranger")
    assert resp.status_code == 303
    assert resp.headers["location"].endswith("/admin?error=not_authorised")
    assert "sos_session" not in resp.cookies
    assert github.revoked_tokens == ["ghu_token1"]
    with get_sessionmaker()() as db:
        assert db.scalar(select(GitHubIntegration)) is None


def test_invalid_state_rejected(client, github):
    client.get("/auth/github/login", follow_redirects=False)
    resp = client.get("/auth/github/callback?code=abc&state=forged", follow_redirects=False)
    assert resp.headers["location"].endswith("error=invalid_state")


def test_token_encrypted_at_rest_and_never_returned(client, github):
    sign_in(client, github)
    me = client.get("/auth/me").json()
    assert me["role"] == "admin"
    assert me["integration"]["status"] == "active"
    assert "ghu_token1" not in client.get("/auth/me").text
    with get_sessionmaker()() as db:
        integ = db.scalar(select(GitHubIntegration))
        assert integ.github_user_id == ADMIN_ID
        assert b"ghu_token1" not in bytes(integ.access_token_encrypted)


def test_csrf_header_required_for_mutations(client, github):
    sign_in(client, github)
    resp = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]})
    assert resp.status_code == 403
    resp = client.post(
        "/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers={**CSRF, "origin": "https://evil.test"}
    )
    assert resp.status_code == 403


def test_full_import_and_scan(client, github):
    sign_in(client, github)
    available = client.get("/github/repositories").json()["repositories"]
    assert available[0]["full_name"] == "octo-admin/demo"
    assert available[0]["imported_repository_id"] is None

    repo_id = _import(client)  # background scan runs synchronously in TestClient

    detail = client.get(f"/repositories/{repo_id}").json()
    repo = detail["repository"]
    assert repo["sync_status"] == "succeeded"
    assert repo["default_branch"] == "main"
    assert repo["visibility"] == "private"
    assert repo["topics"] == ["ai", "nextjs"]
    assert detail["branch_count"] == 2
    assert detail["metadata"]["license"] == "MIT"
    assert detail["metadata"]["releases"][0]["tag"] == "v1.0.0"
    assert detail["metadata"]["contributors"] == []  # 403 → warning, not failure
    assert "ghp_" not in detail["metadata"]["readme_excerpt"]
    assert "[REDACTED]" in detail["metadata"]["readme_excerpt"]
    assert {lang["language"] for lang in detail["languages"]} == {"TypeScript", "Python", "Dockerfile"}

    scan = detail["latest_scan"]
    assert scan["status"] == "succeeded" and scan["trigger"] == "import"
    assert any("contributors unavailable" in w for w in scan["warnings"])
    assert "max_file_bytes" in scan["limits_hit"]

    # Sensitive / oversized / vendored / binary files were never downloaded.
    for never in (".env", "certs/server.pem", "data/huge.json", "node_modules/left-pad/index.js", "public/logo.png"):
        assert never not in github.requested_blobs, never

    profile = detail["profile"]
    techs = {t["name"]: t for t in profile["technologies"]}
    for expected in (
        "Next.js",
        "React",
        "FastAPI",
        "SQLAlchemy",
        "PostgreSQL",
        "Redis",
        "Supabase",
        "Stripe",
        "OpenAI API",
        "Docker",
        "Docker Compose",
        "GitHub Actions",
        "Jest",
        "pytest",
    ):
        assert expected in techs, expected
    assert techs["FastAPI"]["category"] == "backend"
    assert all(t["evidence"] for t in profile["technologies"])
    routes = {(e["method"], e["path"]) for e in profile["api_entry_points"]}
    assert ("GET", "/health") in routes
    assert ("POST", "/items/") in routes
    assert ("ANY", "/api/health") in routes
    kinds = {e["kind"] for e in profile["app_entry_points"]}
    assert {"script", "FastAPI application", "container command", "console script", "script: start"} <= kinds
    assert profile["ci"][0]["name"] == "CI"
    assert set(profile["ci"][0]["triggers"]) == {"push", "pull_request"}
    assert profile["api_definitions"] == ["openapi.yaml"]
    assert profile["database"]["migrations"][0]["directory"] == "supabase/migrations"
    assert profile["tests"]["files"] >= 1

    tree = client.get(f"/repositories/{repo_id}/tree").json()
    assert {d["name"] for d in tree["directories"]} >= {"backend", "src", ".github", "certs"}
    assert any(f["name"] == ".env" and f["is_excluded"] for f in tree["files"])
    sub = client.get(f"/repositories/{repo_id}/tree", params={"path": "backend/app"}).json()
    assert [f["name"] for f in sub["files"]] == ["main.py", "models.py"]
    assert sub["files"][0]["inspected"] is True

    deps = client.get(f"/repositories/{repo_id}/dependencies").json()["dependencies"]
    names = {(d["ecosystem"], d["name"], d["dependency_type"]) for d in deps}
    assert ("npm", "jest", "development") in names
    assert ("pypi", "sqlalchemy", "runtime") in names

    # File containing private-key material discovered on fetch is reclassified.
    with get_sessionmaker()() as db:
        f = db.scalar(select(RepositoryFile).where(RepositoryFile.path == "config/settings.json"))
        assert f is None or not f.inspected


def test_manual_sync_history_and_tracking(client, github):
    sign_in(client, github)
    repo_id = _import(client)
    resp = client.post(f"/repositories/{repo_id}/sync", headers=CSRF)
    assert resp.status_code == 202
    scans = client.get(f"/repositories/{repo_id}/scans").json()["scans"]
    assert [s["trigger"] for s in scans] == ["manual", "import"]
    assert all(s["status"] == "succeeded" for s in scans)

    resp = client.patch(f"/repositories/{repo_id}", json={"tracking_enabled": False}, headers=CSRF)
    assert resp.json()["repository"]["tracking_enabled"] is False


def test_scan_failure_is_recorded(client, github):
    sign_in(client, github)
    repo_id = _import(client)
    github.fail_repo_lookup = True
    client.post(f"/repositories/{repo_id}/sync", headers=CSRF)
    repo = client.get(f"/repositories/{repo_id}").json()["repository"]
    assert repo["sync_status"] == "failed"
    assert repo["connection_status"] == "inaccessible"
    assert "404" in repo["last_sync_error"]
    assert repo["last_successful_sync_at"] is not None  # earlier success is preserved


def test_viewer_is_read_only(client, github):
    sign_in(client, github)
    repo_id = _import(client)
    client.cookies.clear()
    sign_in(client, github, user_id=VIEWER_ID, login="viewer")
    assert client.get("/auth/me").json()["role"] == "viewer"
    assert client.get(f"/repositories/{repo_id}").status_code == 200
    assert client.post(f"/repositories/{repo_id}/sync", headers=CSRF).status_code == 403
    assert client.get("/github/repositories").status_code == 403


def test_disconnect_revokes_and_wipes(client, github):
    sign_in(client, github)
    repo_id = _import(client)
    resp = client.post("/integrations/github/disconnect", headers=CSRF)
    assert resp.status_code == 200 and resp.json()["revoked_on_github"] is True
    assert "ghu_token1" in github.revoked_tokens
    with get_sessionmaker()() as db:
        integ = db.scalar(select(GitHubIntegration))
        assert integ.status == "disconnected"
        assert integ.access_token_encrypted is None and integ.refresh_token_encrypted is None
    # Session ended with the disconnect.
    assert client.get(f"/repositories/{repo_id}").status_code == 401
    # Reconnect restores repositories.
    sign_in(client, github)
    assert client.get(f"/repositories/{repo_id}").json()["repository"]["connection_status"] == "connected"


def _webhook(client, event: str, payload: dict, delivery: str, secret: str = "test-webhook-secret"):
    import json

    body = json.dumps(payload).encode()
    return client.post(
        "/webhooks/github",
        content=body,
        headers={
            "content-type": "application/json",
            "x-github-event": event,
            "x-github-delivery": delivery,
            "x-hub-signature-256": compute_signature(secret, body),
        },
    )


def test_webhook_signature_and_push(client, github):
    sign_in(client, github)
    repo_id = _import(client)
    bad = _webhook(client, "push", {"ref": "refs/heads/main", "repository": {"id": REPO_ID}}, "d1", secret="wrong")
    assert bad.status_code == 401

    ok = _webhook(client, "push", {"ref": "refs/heads/main", "repository": {"id": REPO_ID}}, "d2")
    assert ok.status_code == 200 and ok.json()["outcome"] == "recorded push; queued 1 scan(s)"
    dup = _webhook(client, "push", {"ref": "refs/heads/main", "repository": {"id": REPO_ID}}, "d2")
    assert dup.json()["duplicate"] is True

    other = _webhook(client, "push", {"ref": "refs/heads/feature/x", "repository": {"id": REPO_ID}}, "d3")
    assert other.json()["outcome"] == "recorded push; queued 0 scan(s)"  # activity only, no scan
    triggers = [s["trigger"] for s in client.get(f"/repositories/{repo_id}/scans").json()["scans"]]
    assert triggers == ["webhook", "import"]


def test_webhook_revocation_wipes_tokens(client, github):
    sign_in(client, github)
    _webhook(client, "github_app_authorization", {"action": "revoked", "sender": {"id": ADMIN_ID}}, "r1")
    with get_sessionmaker()() as db:
        integ = db.scalar(select(GitHubIntegration))
        assert integ.status == "disconnected" and integ.access_token_encrypted is None


def test_expiring_token_is_refreshed(client, github):
    from datetime import UTC, datetime, timedelta

    github.issue_expiring_tokens = True
    sign_in(client, github)
    with get_sessionmaker()() as db:
        integ = db.scalar(select(GitHubIntegration))
        assert integ.refresh_token_encrypted is not None
        integ.token_expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert client.get("/github/repositories").status_code == 200
    assert github.token_counter == 2  # code exchange + refresh


def test_concurrent_expiring_token_refresh_uses_rotated_token_once(client, github, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from app.config import get_settings
    from app.github import oauth
    from app.security.crypto import get_cipher
    from app.services import integrations

    github.issue_expiring_tokens = True
    sign_in(client, github)
    with get_sessionmaker()() as db:
        integration = db.scalar(select(GitHubIntegration))
        integration.token_expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()

    refreshed = oauth.TokenSet(
        access_token="ghu_rotated",
        refresh_token="ghr_rotated",
        expires_at=datetime.now(UTC) + timedelta(hours=8),
        refresh_token_expires_at=datetime.now(UTC) + timedelta(days=180),
        scopes=None,
    )
    refresh_tokens = []

    def refresh(_settings, refresh_token):
        refresh_tokens.append(refresh_token)
        return refreshed

    monkeypatch.setattr(oauth, "refresh", refresh)
    with get_sessionmaker()() as refresh_db, get_sessionmaker()() as stale_db:
        integration = refresh_db.scalar(select(GitHubIntegration))
        stale_integration = stale_db.scalar(select(GitHubIntegration))
        assert integrations.access_token(refresh_db, get_settings(), get_cipher(), integration) == "ghu_rotated"
        assert integrations.access_token(stale_db, get_settings(), get_cipher(), stale_integration) == "ghu_rotated"

    assert refresh_tokens == ["ghr_refresh1"]
