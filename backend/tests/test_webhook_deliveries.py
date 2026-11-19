"""Webhook delivery reliability and visibility (T-102).

GitHub redelivers with the same X-GitHub-Delivery id, so a delivery whose processing failed must be
processed again on redelivery instead of being dropped as a duplicate."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import webhooks as webhooks_api
from tests.conftest import CSRF, VIEWER_ID, sign_in
from tests.fake_github import REPO_ID
from tests.test_api_flow import _import, _webhook

PUSH = {"ref": "refs/heads/main", "repository": {"id": REPO_ID}}


@pytest.fixture
def lenient(github):
    """A client that returns 500 responses instead of re-raising server errors."""
    from app.main import create_app

    with TestClient(create_app(), base_url="http://localhost:3000", raise_server_exceptions=False) as c:
        yield c


def test_failed_delivery_is_retried_on_redelivery(lenient, github, monkeypatch):
    sign_in(lenient, github)
    _import(lenient)
    real = webhooks_api.handle_event

    def boom(*args, **kwargs):
        raise RuntimeError("transient failure")

    monkeypatch.setattr(webhooks_api, "handle_event", boom)
    assert _webhook(lenient, "push", PUSH, "retry-1").status_code == 500
    failed = lenient.get("/webhooks/deliveries").json()["deliveries"][0]
    assert failed["delivery_id"] == "retry-1" and failed["failed"] and failed["outcome"] == "error: RuntimeError"

    monkeypatch.setattr(webhooks_api, "handle_event", real)
    again = _webhook(lenient, "push", PUSH, "retry-1")  # GitHub "Redeliver": same id
    assert again.status_code == 200 and again.json()["outcome"].startswith("recorded push")
    assert _webhook(lenient, "push", PUSH, "retry-1").json()["duplicate"] is True  # now it is a duplicate

    row = lenient.get("/webhooks/deliveries").json()["deliveries"][0]
    assert not row["failed"] and row["repository"] == "octo-admin/demo"


def test_deliveries_are_listed_without_payloads(client, github):
    sign_in(client, github)
    _import(client)
    _webhook(client, "push", PUSH, "list-1")
    _webhook(client, "ping", {"zen": "hello"}, "list-2")
    rows = client.get("/webhooks/deliveries?limit=10").json()["deliveries"]
    assert {r["delivery_id"] for r in rows} == {"list-1", "list-2"}
    assert set(rows[0]) == {"delivery_id", "event", "action", "repository", "outcome", "failed", "received_at"}
    push = next(r for r in rows if r["delivery_id"] == "list-1")
    assert push["repository"] and push["event"] == "push" and not push["failed"]


def test_deliveries_require_a_session_and_viewers_can_read(client, github):
    assert client.get("/webhooks/deliveries").status_code == 401
    sign_in(client, github, user_id=VIEWER_ID, login="octo-viewer")
    assert client.get("/webhooks/deliveries").status_code == 200
    assert client.post("/webhooks/deliveries", headers=CSRF).status_code == 405
