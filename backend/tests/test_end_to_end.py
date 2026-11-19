"""End-to-end workflow through the HTTP API (fake GitHub, fake/absent LLM):

sign in → connect GitHub → import → scan → track jobs → multi-language parsing → knowledge graph →
documentation → diagrams → source evidence → modify + resync → compare graph versions →
approval queue → approve + publish → public page data → ask the assistant → verify citations.

Interrupted-job recovery is exercised separately with real worker processes (test_job_recovery.py).
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select

from app.api import assistant as assistant_api
from app.api.assistant import reset_rate_limits
from app.config import get_settings
from app.db import get_sessionmaker
from app.llm import factory
from app.llm.base import LLMError, LLMResult, LLMUsage
from app.models import CodeFile
from tests.conftest import CSRF, sign_in
from tests.fake_github import REPO_ID

GO_SERVICE = """package main

import "net/http"

func listItems(w http.ResponseWriter, r *http.Request) {}

func main() {
	http.HandleFunc("/items", listItems)
}
"""
JAVA_SERVICE = """package demo;

@RestController
public class ItemController {
    @GetMapping("/api/items")
    public String list() { return "[]"; }
}
"""


class CitingLLM:
    """Answers with one grounded sentence, one citing a passage it was not given, one uncited."""

    name = "fake/assistant"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate_json(self, *, system: str, prompt: str, schema: dict[str, Any], max_tokens: int) -> LLMResult:
        self.prompts.append(prompt)
        if "passages" not in prompt:
            raise LLMError("documentation narrative not faked here")
        import json

        first = json.loads(prompt)["passages"][0]["id"]
        return LLMResult(
            {
                "answerable": True,
                "sentences": [
                    {"text": "The API is described in the documentation.", "citations": [first]},
                    {"text": "It handles a billion requests.", "citations": ["P999"]},
                    {"text": "Uncited claim.", "citations": []},
                ],
            },
            "fake/assistant",
            LLMUsage(),
        )


@pytest.fixture(autouse=True)
def _reset():
    reset_rate_limits()
    factory.set_provider_override(lambda: None)
    yield
    factory.set_provider_override(None)


def test_complete_workflow(client, github, monkeypatch):
    # 1–2. Authenticate as administrator via GitHub OAuth (this also connects the GitHub integration).
    github.public_repo = True
    github.set_files(
        {
            "services/inventory/main.go": GO_SERVICE,
            "services/catalog/src/main/java/demo/ItemController.java": JAVA_SERVICE,
        }
    )
    assert sign_in(client, github).status_code in (302, 303)
    me = client.get("/auth/me").json()
    assert me["role"] == "admin"

    # 3–4. Import a repository; the import starts a scan.
    repo_id = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF).json()["imported"][
        0
    ]["id"]
    assert client.post(f"/repositories/{repo_id}/sync", headers=CSRF).status_code == 202

    # 5. Track the background jobs.
    jobs = client.get(f"/jobs?repository_id={repo_id}").json()["jobs"]
    assert jobs and all(j["status"] == "completed" for j in jobs if j["job_type"] == "scan")

    # 8. Generate documentation (runs analysis → graph → sections as a durable job).
    resp = client.post(f"/repositories/{repo_id}/documentation", headers=CSRF)
    assert resp.status_code == 202
    v1 = client.get(f"/documentation/{resp.json()['version']['id']}").json()
    assert v1["version"]["status"] in ("succeeded", "partial")
    doc_job = client.get(f"/jobs?repository_id={repo_id}&type=documentation").json()["jobs"][0]
    assert doc_job["status"] == "completed" and doc_job["files_total"]

    # 6. Multi-language parsing: Python, TypeScript, Go and Java files were analysed with their parsers.
    with get_sessionmaker()() as db:
        langs = {r.path: (r.language, r.parser) for r in db.scalars(select(CodeFile))}
    assert langs["services/inventory/main.go"][0] == "Go"
    assert langs["services/catalog/src/main/java/demo/ItemController.java"][0] == "Java"
    assert langs["backend/app/main.py"][0] == "Python" and langs["src/lib/db.ts"][0] == "TypeScript"

    # 7. Knowledge graph, including symbols from every language.
    graph = client.get(f"/repositories/{repo_id}/graph?limit=2000").json()
    names = {n["name"] for n in graph["nodes"]}
    assert {"listItems", "ItemController"} <= names
    routes = {n["name"] for n in client.get(f"/repositories/{repo_id}/graph?kind=endpoint").json()["nodes"]}
    assert any("/items" in r for r in routes) and any("/api/items" in r for r in routes)

    # 9. Diagrams (architecture + database) are generated as evidence-backed claims.
    diagrams = [c for s in v1["sections"] for c in s["claims"] if c["kind"] == "diagram"]
    kinds = {c["data"].get("diagram") or c["subsection_key"] for c in diagrams}
    assert diagrams and any("architecture" in k for k in kinds) and any("database" in k or "data" in k for k in kinds)
    assert all(c["evidence"] for c in diagrams)

    # 10. Source evidence: verified claims point at files that exist at the documented commit.
    verified = [c for s in v1["sections"] for c in s["claims"] if c["classification"] == "verified"]
    assert verified
    for c in verified:
        for ev in c["evidence"]:
            if ev.get("path") and ev["source"] == "code":
                exists = ev["path"] in github.files or any(
                    f.startswith(ev["path"].rstrip("/") + "/") for f in github.files
                )  # file or directory
                assert exists and ev["commit_sha"] == v1["version"]["commit_sha"], ev

    # 11. Modify the repository and synchronise again (docs exist → regenerated automatically).
    github.set_file(
        "services/inventory/main.go",
        GO_SERVICE.replace("func main() {", "func health(w http.ResponseWriter, r *http.Request) {}\n\nfunc main() {"),
    )
    client.post(f"/repositories/{repo_id}/sync", headers=CSRF)

    # 12. Compare historical graph versions.
    versions = client.get(f"/repositories/{repo_id}/graph/versions").json()["versions"]
    assert [v["version_number"] for v in versions] == [2, 1]
    diff = client.get(f"/repositories/{repo_id}/graph/compare?from=1&to=2").json()
    assert "sym:services/inventory/main.go#health" in {n["key"] for n in diff["nodes"]["added"]}

    # 14–15. Approval queue: the newest version is a draft; approve and publish it.
    docs = client.get(f"/repositories/{repo_id}/documentation").json()["versions"]
    latest = docs[0]
    assert latest["approval_status"] == "draft"
    assert client.get(f"/public/repositories/{repo_id}/documentation").status_code == 404  # not yet public
    assert client.post(f"/documentation/{latest['id']}/approve", headers=CSRF).status_code == 200
    assert client.post(f"/documentation/{latest['id']}/publish", headers=CSRF).status_code == 200

    # 16. Approved content is public (as an anonymous visitor).
    client.cookies.clear()
    public = client.get(f"/public/repositories/{repo_id}/documentation").json()
    assert public["version"]["commit_sha"] == github.head_sha
    public_claims = {c["text"] for s in public["sections"] for c in s["claims"]}

    # 17–18. Ask the assistant; every citation is a published claim with real source evidence.
    slug = f"github-{repo_id}"
    out = client.post(f"/public/projects/{slug}/ask", json={"question": "Which API endpoints does it expose?"}).json()
    assert out["available"] and out["mode"] == "extractive" and out["answer"]
    _check_citations(out, public_claims, github)
    assert any("endpoint" in c["text"].lower() or "/items" in c["text"] for c in out["citations"])

    llm = CitingLLM()
    factory.set_provider_override(lambda: llm)
    out = client.post(f"/public/projects/{slug}/ask", json={"question": "Which API endpoints does it expose?"}).json()
    assert out["mode"] == "llm" and out["dropped_sentences"] == 2  # invented + uncited sentences removed
    assert [s["text"] for s in out["answer"]] == ["The API is described in the documentation."]
    _check_citations(out, public_claims, github)
    assert "supersecretvalue" not in llm.prompts[-1]  # only published claims are ever sent

    # Site-wide model budget: once spent, answers fall back to extractive with no model call.
    calls = len(llm.prompts)
    monkeypatch.setenv("ASSISTANT_LLM_CALLS_PER_MINUTE", "1")
    get_settings.cache_clear()
    capped = client.post(f"/public/projects/{slug}/ask", json={"question": "Which API endpoints does it expose?"})
    assert capped.status_code == 200 and capped.json()["mode"] == "extractive" and capped.json()["answer"]
    assert len(llm.prompts) == calls
    monkeypatch.delenv("ASSISTANT_LLM_CALLS_PER_MINUTE")
    get_settings.cache_clear()

    off_topic = client.post(f"/public/projects/{slug}/ask", json={"question": "zebra quantum lasagna"}).json()
    assert off_topic["mode"] == "none" and not off_topic["answer"] and not off_topic["citations"]


def _check_citations(out: dict[str, Any], public_claims: set[str], github) -> None:
    ids = {c["id"] for c in out["citations"]}
    for sentence in out["answer"]:
        assert sentence["citations"] and set(sentence["citations"]) <= ids
    for c in out["citations"]:
        assert c["text"] in public_claims
        if c["path"] and c["start_line"]:
            source = github.files[c["path"]].decode()
            assert c["start_line"] <= len(source.splitlines()) + 1
            assert c["url"].startswith(f"https://github.com/octo-admin/demo/blob/{c['commit_sha']}/{c['path']}")


def test_assistant_never_uses_private_or_unpublished_sources(client, github):
    github.public_repo = False
    sign_in(client, github)
    repo_id = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF).json()["imported"][
        0
    ]["id"]
    v = client.post(f"/repositories/{repo_id}/documentation", headers=CSRF).json()["version"]
    client.post(f"/documentation/{v['id']}/approve", headers=CSRF)
    client.post(f"/documentation/{v['id']}/publish", headers=CSRF)
    client.cookies.clear()
    out = client.post(f"/public/projects/github-{repo_id}/ask", json={"question": "What endpoints exist?"}).json()
    assert out == {
        "available": False,
        "mode": "none",
        "answer": [],
        "citations": [],
        "sources": [],
        "message": "This project has no approved documentation to answer questions from yet.",
    }


def test_assistant_validation_and_rate_limit(client, github):
    assert client.post("/public/projects/BAD SLUG/ask", json={"question": "hello?"}).status_code in (404, 422)
    assert client.post("/public/projects/x/ask", json={"question": "a" * 501}).status_code == 422
    codes = [
        client.post("/public/projects/nothing/ask", json={"question": "what is it?"}).status_code for _ in range(12)
    ]
    assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]


def test_rate_limiter_does_not_reset_everyone_when_full(monkeypatch):
    """Rotating client addresses (e.g. a spoofed X-Forwarded-For) must not wipe other clients' limits."""
    monkeypatch.setattr(assistant_api, "MAX_TRACKED_CLIENTS", 5)
    for _ in range(assistant_api.RATE_LIMIT):
        assert not assistant_api._rate_limited("victim")
    assert assistant_api._rate_limited("victim")
    for i in range(10):  # fill the table with fresh, active keys
        assistant_api._rate_limited(f"rotating-{i}")
    assert assistant_api._rate_limited("victim")  # still limited: nothing was cleared
    assert assistant_api._rate_limited("brand-new")  # table full of active clients: fail closed
