"""Every route outside the deliberate public surface must refuse anonymous callers, and every mutating
route must refuse a signed-in viewer. Enumerates the live route table, so a new route that forgets its
auth dependency fails here instead of shipping."""

from __future__ import annotations

import re

from tests.conftest import CSRF, VIEWER_ID, sign_in

# Routes that are intentionally reachable without a session.
PUBLIC = {
    ("GET", "/health"),
    ("GET", "/auth/github/login"),
    ("GET", "/auth/github/callback"),
    ("GET", "/auth/me"),  # answers 401 itself when signed out (checked below)
    ("POST", "/auth/logout"),
    ("POST", "/webhooks/github"),  # authenticated by HMAC signature instead
}
MUTATING = {"POST", "PATCH", "PUT", "DELETE"}


def _routes(client) -> list[tuple[str, str]]:
    """Every operation the app serves, from its OpenAPI schema (covers nested routers)."""
    from app.main import create_app

    paths = create_app().openapi()["paths"]
    return sorted((method.upper(), path) for path, ops in paths.items() for method in ops)


def _concrete(path: str) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: "x" if m.group(1) == "slug" else "1", path)


def test_route_table_is_not_empty(client):
    assert len(_routes(client)) > 40


def test_private_routes_refuse_anonymous(client):
    for method, path in _routes(client):
        if (method, path) in PUBLIC or path.startswith("/public/"):
            continue
        resp = client.request(method, _concrete(path), headers=CSRF, json={})
        assert resp.status_code in (401, 403), f"{method} {path} answered {resp.status_code} without a session"
    assert client.get("/auth/me").status_code == 401


def test_public_routes_are_read_only_except_the_assistant(client):
    for method, path in _routes(client):
        if path.startswith("/public/") and method in MUTATING:
            assert (method, path) == ("POST", "/public/projects/{slug}/ask"), f"unexpected public mutation {path}"


def test_viewer_cannot_mutate(client, github):
    sign_in(client, github, user_id=VIEWER_ID, login="octo-viewer")
    assert client.get("/auth/me").json()["role"] == "viewer"
    for method, path in _routes(client):
        if method not in MUTATING or (method, path) in PUBLIC or path.startswith("/public/"):
            continue
        resp = client.request(method, _concrete(path), headers=CSRF, json={})
        assert resp.status_code == 403, f"viewer got {resp.status_code} on {method} {path}"
