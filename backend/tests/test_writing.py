"""Writing entries (LinkedIn / Medium posts entered in the admin): validation, auth and the public allowlist."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from tests.conftest import CSRF, VIEWER_ID, sign_in

POST = "https://www.linkedin.com/posts/someone_agentic-rag-activity-7260000000000000000-AbCd"
PUBLIC_FIELDS = {
    "id",
    "platform",
    "url",
    "title",
    "excerpt",
    "category",
    "tags",
    "published_on",
    "cover_image_url",
    "reading_minutes",
    "featured",
}


def _entry(**overrides):
    body = {
        "platform": "linkedin",
        "url": f"{POST}?utm_source=share&utm_medium=member_desktop#comments",
        "title": "Shipping an agentic RAG pipeline",
        "excerpt": "What I learned wiring retrieval into a tool-using agent.",
        "category": "ai",
        "tags": ["#RAG", "agents", "rag", "  LLM  "],
        "published_on": "2026-11-18",
    }
    body.update(overrides)
    return body


def _create(client, **overrides):
    return client.post("/writing", json=_entry(**overrides), headers=CSRF)


def test_admin_creates_entry_and_public_sees_only_allowlisted_fields(client, github):
    sign_in(client, github)
    resp = _create(client, cover_image_url="https://media.licdn.com/dms/image/abc?e=1&v=beta")
    assert resp.status_code == 201, resp.text
    entry = resp.json()["entry"]
    assert entry["url"] == POST, "tracking query and fragment are dropped"
    assert entry["tags"] == ["RAG", "agents", "LLM"], "hash stripped, case-insensitive dedup"
    assert entry["is_visible"] is True
    assert entry["cover_image_url"].endswith("?e=1&v=beta"), "image query strings are kept (signed CDN links)"

    hidden = _create(client, url=f"{POST}-2", title="Hidden one", is_visible=False)
    assert hidden.status_code == 201

    client.cookies.clear()
    pub = client.get("/public/writing")
    assert pub.status_code == 200
    assert pub.headers["cache-control"] == "public, max-age=60"
    entries = pub.json()["entries"]
    assert [e["title"] for e in entries] == ["Shipping an agentic RAG pipeline"], "hidden entries never public"
    assert set(entries[0]) == PUBLIC_FIELDS
    assert "created_by_github_user_id" not in pub.text and "is_visible" not in pub.text


def test_public_order_is_newest_first(client, github):
    sign_in(client, github)
    _create(client, url=f"{POST}-old", title="Old", published_on="2025-01-02")
    _create(client, url=f"{POST}-new", title="New", published_on="2026-02-03")
    client.cookies.clear()
    assert [e["title"] for e in client.get("/public/writing").json()["entries"]] == ["New", "Old"]


@pytest.mark.parametrize(
    ("overrides", "why"),
    [
        ({"url": "http://www.linkedin.com/posts/x"}, "http"),
        ({"url": "javascript:alert(1)"}, "scheme"),
        ({"url": "https://evil.example/www.linkedin.com/posts/x"}, "wrong host"),
        ({"url": "https://linkedin.com.evil.example/posts/x"}, "suffix trick"),
        ({"url": "https://user:pw@www.linkedin.com/posts/x"}, "credentials"),
        ({"url": "https://medium.com/@someone/story"}, "medium link on a linkedin entry"),
        ({"platform": "medium", "url": POST}, "linkedin link on a medium entry"),
        ({"title": "   "}, "blank title"),
        ({"title": "x" * 201}, "long title"),
        ({"excerpt": "x" * 601}, "long excerpt"),
        ({"category": "crypto"}, "unknown topic"),
        ({"platform": "twitter"}, "unknown platform"),
        ({"cover_image_url": "http://cdn.example/a.png"}, "http cover"),
        ({"reading_minutes": 0}, "reading time"),
        ({"published_on": (date.today() + timedelta(days=2)).isoformat()}, "future date"),
    ],
)
def test_invalid_entries_are_rejected(client, github, overrides, why):
    sign_in(client, github)
    assert _create(client, **overrides).status_code == 422, why


def test_medium_subdomains_are_accepted(client, github):
    sign_in(client, github)
    resp = _create(client, platform="medium", url="https://someone.medium.com/a-story-abc123?source=rss")
    assert resp.status_code == 201, resp.text
    assert resp.json()["entry"]["url"] == "https://someone.medium.com/a-story-abc123"


def test_duplicate_post_is_refused(client, github):
    sign_in(client, github)
    assert _create(client).status_code == 201
    dup = _create(client, url=f"{POST}/?trk=public_post")
    assert dup.status_code == 409


def test_update_hide_and_delete(client, github):
    sign_in(client, github)
    entry_id = _create(client).json()["entry"]["id"]

    resp = client.patch(f"/writing/{entry_id}", json={"title": "Renamed", "is_visible": False}, headers=CSRF)
    assert resp.status_code == 200, resp.text
    assert resp.json()["entry"]["title"] == "Renamed"
    assert client.get("/public/writing").json()["entries"] == []

    assert client.patch(f"/writing/{entry_id}", json={"url": "https://evil.example/x"}, headers=CSRF).status_code == 422
    assert client.patch(f"/writing/{entry_id}", json={"title": None}, headers=CSRF).status_code == 422
    cleared = client.patch(f"/writing/{entry_id}", json={"cover_image_url": None}, headers=CSRF)
    assert cleared.status_code == 200 and cleared.json()["entry"]["cover_image_url"] is None

    other = _create(client, url=f"{POST}-other").json()["entry"]["id"]
    clash = client.patch(f"/writing/{other}", json={"url": POST}, headers=CSRF)
    assert clash.status_code == 409

    assert client.delete(f"/writing/{entry_id}", headers=CSRF).status_code == 204
    assert client.delete(f"/writing/{entry_id}", headers=CSRF).status_code == 404
    assert [e["id"] for e in client.get("/writing").json()["entries"]] == [other]


def test_mutations_need_csrf_header(client, github):
    sign_in(client, github)
    assert client.post("/writing", json=_entry()).status_code == 403
    assert client.get("/writing").json()["entries"] == []


def test_viewer_can_read_but_not_write(client, github):
    sign_in(client, github)
    entry_id = _create(client).json()["entry"]["id"]
    client.cookies.clear()
    sign_in(client, github, user_id=VIEWER_ID, login="octo-viewer")
    assert len(client.get("/writing").json()["entries"]) == 1
    assert _create(client, url=f"{POST}-viewer").status_code == 403
    assert client.patch(f"/writing/{entry_id}", json={"title": "x"}, headers=CSRF).status_code == 403
    assert client.delete(f"/writing/{entry_id}", headers=CSRF).status_code == 403


def test_anonymous_cannot_list_admin_entries(client):
    assert client.get("/writing").status_code == 401
