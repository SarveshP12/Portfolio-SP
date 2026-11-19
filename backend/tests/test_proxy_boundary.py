"""PROXY_SHARED_SECRET: direct requests refused, visitor address only from the proxy (T-002)."""

from __future__ import annotations

import pytest

from app.api.assistant import RATE_LIMIT, reset_rate_limits
from app.config import get_settings
from app.llm import factory

SECRET = "proxy-test-secret-value"
VIA_PROXY = {"x-sos-proxy-secret": SECRET}


@pytest.fixture
def proxied(monkeypatch, github):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setenv("PROXY_SHARED_SECRET", SECRET)
    get_settings.cache_clear()
    reset_rate_limits()
    factory.set_provider_override(lambda: None)
    with TestClient(create_app(), base_url="http://localhost:3000") as c:
        yield c
    factory.set_provider_override(None)
    get_settings.cache_clear()


def _ask(client, headers):
    return client.post("/public/projects/nothing/ask", json={"question": "what is it?"}, headers=headers)


def test_direct_requests_are_refused(proxied):
    assert proxied.get("/public/repositories").status_code == 404
    assert proxied.get("/public/repositories", headers={"x-sos-proxy-secret": "wrong"}).status_code == 404
    assert proxied.post("/webhooks/github", content=b"{}").status_code == 404
    assert proxied.get("/auth/me").status_code == 404


def test_health_stays_open_for_the_platform(proxied):
    assert proxied.get("/health").status_code == 200


def test_requests_through_the_proxy_work(proxied):
    assert proxied.get("/public/repositories", headers=VIA_PROXY).status_code == 200
    assert proxied.get("/auth/me", headers=VIA_PROXY).status_code == 401  # normal auth still applies


def test_spoofed_forwarded_for_does_not_create_new_clients(proxied):
    """With the secret set, X-Forwarded-For is ignored: rotating it cannot escape the per-client limit."""
    headers = {**VIA_PROXY, "x-sos-client-ip": "203.0.113.7"}
    codes = [
        _ask(proxied, {**headers, "x-forwarded-for": f"198.51.100.{i}"}).status_code for i in range(RATE_LIMIT + 2)
    ]
    assert codes[:RATE_LIMIT] == [200] * RATE_LIMIT and codes[RATE_LIMIT:] == [429, 429]
    # A different visitor (as reported by the proxy) has its own budget.
    assert _ask(proxied, {**VIA_PROXY, "x-sos-client-ip": "203.0.113.8"}).status_code == 200


def test_invalid_client_ip_header_is_not_used_as_a_key(proxied):
    for i in range(RATE_LIMIT):
        assert _ask(proxied, {**VIA_PROXY, "x-sos-client-ip": f"not-an-ip-{i}"}).status_code == 200
    assert _ask(proxied, {**VIA_PROXY, "x-sos-client-ip": "garbage"}).status_code == 429


def test_without_secret_behaviour_is_unchanged(client):
    assert client.get("/public/repositories").status_code == 200
