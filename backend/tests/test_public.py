"""Public portfolio endpoint: only public, visible repositories; only safe fields."""

from __future__ import annotations

from tests.conftest import CSRF, sign_in
from tests.fake_github import REPO_ID

ALLOWED_FIELDS = {
    "id",
    "name",
    "full_name",
    "owner_login",
    "description",
    "html_url",
    "homepage",
    "primary_language",
    "languages",
    "topics",
    "technologies",
    "stargazers_count",
    "forks_count",
    "is_fork",
    "is_archived",
    "pushed_at",
    "has_documentation",
}


def _import(client) -> int:
    resp = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF)
    assert resp.status_code == 201, resp.text
    return resp.json()["imported"][0]["id"]


def test_public_repo_shown_without_auth(client, github):
    github.public_repo = True
    sign_in(client, github)
    repo_id = _import(client)
    client.cookies.clear()

    resp = client.get("/public/repositories")
    assert resp.status_code == 200
    assert "public" in resp.headers["cache-control"]
    [repo] = resp.json()["repositories"]
    assert set(repo) == ALLOWED_FIELDS
    assert repo["id"] == repo_id and repo["full_name"] == "octo-admin/demo"
    assert repo["homepage"] == "https://example.test"
    assert {"Next.js", "FastAPI", "PostgreSQL"} <= {t["name"] for t in repo["technologies"]}
    assert all(t["category"] not in ("testing", "tooling", "ci") for t in repo["technologies"])
    assert repo["languages"][0]["name"] == "TypeScript"
    # Nothing private leaks: no file paths, errors, README or evidence.
    body = resp.text
    for leak in ("evidence", "readme", ".env", "last_sync_error", "backend/app/main.py", "ghu_"):
        assert leak not in body


def test_hidden_repo_not_shown(client, github):
    github.public_repo = True
    sign_in(client, github)
    repo_id = _import(client)
    resp = client.patch(f"/repositories/{repo_id}", json={"show_on_portfolio": False}, headers=CSRF)
    assert resp.json()["repository"]["show_on_portfolio"] is False
    assert client.get("/public/repositories").json()["repositories"] == []


def test_private_repo_never_shown(client, github):
    sign_in(client, github)  # fake repo is private by default
    repo_id = _import(client)
    detail = client.get(f"/repositories/{repo_id}").json()["repository"]
    assert detail["show_on_portfolio"] is True and detail["portfolio_eligible"] is False
    assert client.get("/public/repositories").json()["repositories"] == []


def test_update_requires_a_field(client, github):
    sign_in(client, github)
    repo_id = _import(client)
    assert client.patch(f"/repositories/{repo_id}", json={}, headers=CSRF).status_code == 422
