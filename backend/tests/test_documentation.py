"""Documentation engine end to end: analysis → graph → evidence → sections → versions → publishing."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select

from app.db import get_sessionmaker
from app.intelligence.documentation_generation_service import validate_llm_claims
from app.intelligence.evidence_extraction_service import FactSheet
from app.llm import factory
from app.llm.base import LLMError, LLMResult, LLMUsage
from app.models import CodeFile, DocumentationClaim
from tests.conftest import CSRF, sign_in
from tests.fake_github import REPO_ID


def _setup(client, github, public: bool = True) -> int:
    github.public_repo = public
    sign_in(client, github)
    resp = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF)
    assert resp.status_code == 201, resp.text
    return resp.json()["imported"][0]["id"]


def _generate(client, repo_id: int) -> dict[str, Any]:
    resp = client.post(f"/repositories/{repo_id}/documentation", headers=CSRF)
    assert resp.status_code == 202, resp.text
    version_id = resp.json()["version"]["id"]
    doc = client.get(f"/documentation/{version_id}").json()
    assert doc["version"]["status"] in ("succeeded", "partial"), doc["version"]
    return doc


def _claims(doc: dict[str, Any], section: str, sub: str | None = None) -> list[dict[str, Any]]:
    s = next(s for s in doc["sections"] if s["key"] == section)
    return [c for c in s["claims"] if sub is None or c["subsection_key"] == sub]


@pytest.fixture(autouse=True)
def _no_llm():
    factory.set_provider_override(lambda: None)
    yield
    factory.set_provider_override(None)


def test_static_documentation_is_evidence_backed(client, github):
    repo_id = _setup(client, github)
    doc = _generate(client, repo_id)
    version = doc["version"]
    assert version["status"] == "succeeded" and version["generator"] == "static-analysis"
    assert version["commit_sha"] == github.head_sha
    assert [s["key"] for s in doc["sections"]] == [
        "overview",
        "architecture",
        "codebase",
        "engineering",
        "ai_ml",
        "diagrams",
    ]
    diagrams = {c["subsection_key"]: c for c in _claims(doc, "diagrams") if c["kind"] == "diagram"}
    assert (
        diagrams["database"]["data"]["mermaid"].startswith("erDiagram")
        and "items" in diagrams["database"]["data"]["mermaid"]
    )
    assert diagrams["api_flow"]["data"]["mermaid"].startswith("flowchart") and diagrams["api_flow"]["evidence"]

    # Every verified/inferred claim carries evidence pinned to the commit; gaps are explicit.
    for section in doc["sections"]:
        for c in section["claims"]:
            if c["classification"] in ("verified", "inferred"):
                assert c["evidence"], c
                for e in c["evidence"]:
                    assert e["commit_sha"] == github.head_sha
                    assert e["path"] or e["source"] == "metadata"
            assert c["confidence"] in ("high", "medium", "low")

    api = {
        (c["data"]["method"], c["data"]["route"]) for c in _claims(doc, "codebase", "api") if c["kind"] == "endpoint"
    }
    assert {("GET", "/health"), ("POST", "/items/"), ("GET", "/api/health")} <= api
    health = next(c for c in _claims(doc, "codebase", "api") if c["data"].get("route") == "/health")
    assert health["evidence"][0]["path"] == "backend/app/main.py" and health["evidence"][0]["start_line"]

    models = {c["data"]["name"] for c in _claims(doc, "codebase", "data_models") if c["kind"] == "entity"}
    assert {"Item", "t"} <= models  # SQLAlchemy model + SQL migration table
    item = next(c for c in _claims(doc, "codebase", "data_models") if c["data"].get("name") == "Item")
    assert item["data"]["table"] == "items" and item["evidence"][0]["start_line"] > 1

    db_claims = " ".join(c["text"] for c in _claims(doc, "architecture", "database"))
    assert "`items`" in db_claims  # read/write call sites from TS (supabase) and Python (session.query)

    env = {c["data"]["name"] for c in _claims(doc, "engineering", "environment") if c["kind"] == "env_var"}
    assert {"NEXT_PUBLIC_SUPABASE_URL", "SUPABASE_ANON_KEY", "DATABASE_URL"} <= env
    assert "replace-me-example-value" not in str(doc) and "user:pass" not in str(doc)

    commands = {c["data"].get("command") for c in _claims(doc, "engineering") if c["kind"] == "command"}
    assert {"npm install", "npm run build", "npm run test", "pytest"} <= commands
    ci = _claims(doc, "engineering", "ci")
    assert ci[0]["kind"] == "workflow" and set(ci[0]["data"]["triggers"]) == {"push", "pull_request"}

    ai = next(s for s in doc["sections"] if s["key"] == "ai_ml")
    assert ai["status"] == "succeeded"
    assert any("read_csv" in c["text"] for c in _claims(doc, "ai_ml", "datasets"))
    assert any("accuracy_score" in c["text"] for c in _claims(doc, "ai_ml", "evaluation"))
    assert any(c["classification"] == "missing" for c in _claims(doc, "overview", "target_users"))

    # Never fetched for analysis: secrets, binaries, oversized or unparseable files.
    fetched = set(github.requested_blobs)
    for path in (".env", "certs/server.pem", "public/logo.png", "config/settings.json", "data/huge.json"):
        assert path not in fetched, path
    assert {"src/lib/db.ts", "notebooks/train.ipynb", "backend/app/models.py"} <= fetched
    with get_sessionmaker()() as db:
        stored = {c.path for c in db.scalars(select(CodeFile))}
        assert ".env" not in stored and "certs/server.pem" not in stored
        assert "backend/app/main.py" in stored and "notebooks/train.ipynb" in stored
        # Only extracted structure is persisted, never source text.
        main = db.scalar(select(CodeFile).where(CodeFile.path == "backend/app/main.py"))
        assert 'uvicorn.run("app.main:app")' not in str(main.analysis)

    md = client.get(f"/documentation/{version['id']}/markdown")
    assert md.status_code == 200 and md.text.startswith("# octo-admin/demo")
    assert f"blob/{github.head_sha}/backend/app/main.py#L" in md.text


def test_knowledge_graph(client, github):
    repo_id = _setup(client, github)
    _generate(client, repo_id)
    g = client.get(f"/repositories/{repo_id}/graph", params={"limit": 2000}).json()
    nodes, edges = g["counts"]["nodes"], g["counts"]["edges"]
    for kind in (
        "module",
        "file",
        "class",
        "function",
        "component",
        "endpoint",
        "entity",
        "dependency",
        "external_service",
    ):
        assert nodes.get(kind), kind
    for kind in ("contains", "imports", "calls", "exposes", "reads_from", "writes_to", "inherits_from", "depends_on"):
        assert edges.get(kind), kind
    by_id = {n["id"]: n for n in g["nodes"]}
    imports = {
        (by_id[e["source"]]["name"], by_id[e["target"]]["name"])
        for e in g["edges"]
        if e["kind"] == "imports" and e["target"] in by_id
    }
    assert ("src/app/items/page.tsx", "src/lib/db.ts") in imports  # "@/lib/db" alias resolved
    assert ("backend/app/main.py", "backend/app/models.py") in imports  # relative Python import resolved
    assert all(e["file_path"] for e in g["edges"] if e["kind"] in ("imports", "calls", "exposes"))


def test_versioning_reuse_and_change_detection(client, github):
    repo_id = _setup(client, github)
    v1 = _generate(client, repo_id)["version"]

    # Same commit → nothing regenerated.
    client.post(f"/repositories/{repo_id}/sync", headers=CSRF)
    v2 = _generate(client, repo_id)["version"]
    assert (v2["version_number"], v2["sections_reused"], v2["sections_regenerated"]) == (2, 6, 0)
    assert v2["changed_files"]["modified"] == 0 and v2["changed_files"]["base_version"] == 1

    # New commit touching one backend file → affected sections regenerate, history is preserved.
    github.set_file(
        "backend/app/main.py",
        github.files["backend/app/main.py"].decode() + '\n@app.get("/status")\ndef status():\n    return {}\n',
    )
    client.post(f"/repositories/{repo_id}/sync", headers=CSRF)  # auto-regenerates (docs exist, commit moved)
    versions = client.get(f"/repositories/{repo_id}/documentation").json()["versions"]
    v3 = versions[0]
    assert v3["version_number"] == 3 and v3["trigger"] == "scan" and v3["commit_sha"] == github.head_sha
    assert v3["changed_files"]["modified"] == 1 and v3["changed_files"]["sample"] == ["backend/app/main.py"]
    assert 0 < v3["sections_regenerated"] < 6 and v3["sections_reused"] >= 1
    doc3 = client.get(f"/documentation/{v3['id']}").json()
    assert ("GET", "/status") in {
        (c["data"].get("method"), c["data"].get("route")) for c in _claims(doc3, "codebase", "api")
    }
    reused = [s for s in doc3["sections"] if s["status"] == "reused"]
    assert all(e["commit_sha"] == github.head_sha for s in reused for c in s["claims"] for e in c["evidence"])
    old = client.get(f"/documentation/{v1['id']}").json()
    assert old["version"]["commit_sha"] != github.head_sha  # earlier version untouched
    with get_sessionmaker()() as db:
        assert db.scalar(select(DocumentationClaim).limit(1)) is not None


def test_approval_and_publishing(client, github):
    repo_id = _setup(client, github)
    v = _generate(client, repo_id)["version"]
    assert client.get(f"/public/repositories/{repo_id}/documentation").status_code == 404
    assert client.post(f"/documentation/{v['id']}/publish", headers=CSRF).status_code == 409  # approve first
    assert (
        client.post(f"/documentation/{v['id']}/approve", headers=CSRF).json()["version"]["approval_status"]
        == "approved"
    )
    assert (
        client.post(f"/documentation/{v['id']}/publish", headers=CSRF).json()["version"]["approval_status"]
        == "published"
    )

    client.cookies.clear()
    pub = client.get(f"/public/repositories/{repo_id}/documentation")
    assert pub.status_code == 200
    body = pub.json()
    assert body["version"]["number"] == 1 and {s["key"] for s in body["sections"]} >= {"overview", "codebase"}
    assert "warnings" not in str(body.keys())
    listing = client.get("/public/repositories").json()["repositories"]
    assert listing[0]["has_documentation"] is True


def test_private_repository_docs_never_public(client, github):
    repo_id = _setup(client, github, public=False)
    v = _generate(client, repo_id)["version"]
    client.post(f"/documentation/{v['id']}/approve", headers=CSRF)
    client.post(f"/documentation/{v['id']}/publish", headers=CSRF)
    assert client.get(f"/public/repositories/{repo_id}/documentation").status_code == 404


def test_requires_successful_sync_and_admin(client, github):
    repo_id = _setup(client, github)
    assert client.post(f"/repositories/{repo_id}/documentation").status_code == 403  # CSRF header missing
    client.cookies.clear()
    assert client.post(f"/repositories/{repo_id}/documentation", headers=CSRF).status_code == 401


class FakeLLM:
    name = "fake/model"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.prompts: list[str] = []

    def generate_json(self, *, system: str, prompt: str, schema: dict[str, Any], max_tokens: int) -> LLMResult:
        import json

        self.prompts.append(prompt)
        if self.fail:
            raise LLMError("The model declined to generate this section.")
        facts = json.loads(prompt)["facts"]
        keys = schema["properties"]["subsections"]["items"]["properties"]["key"]["enum"]
        code_fact = next(f["id"] for f in facts if f["source"] in ("code", "structure", "manifest"))
        readme_fact = next((f["id"] for f in facts if f["source"] in ("readme", "metadata")), code_fact)
        return LLMResult(
            {
                "subsections": [
                    {
                        "key": keys[0],
                        "claims": [
                            {
                                "text": "Grounded narrative claim.",
                                "classification": "verified",
                                "confidence": "high",
                                "evidence_ids": [code_fact],
                            },
                            {
                                "text": "Claim citing nothing real.",
                                "classification": "verified",
                                "confidence": "high",
                                "evidence_ids": ["F_does_not_exist"],
                            },
                            {
                                "text": "Serves 9000 requests per second.",
                                "classification": "verified",
                                "confidence": "high",
                                "evidence_ids": [code_fact],
                            },
                            {
                                "text": "Author-stated purpose.",
                                "classification": "verified",
                                "confidence": "high",
                                "evidence_ids": [readme_fact],
                            },
                        ],
                    }
                ]
            },
            "fake/model",
            LLMUsage(),
        )


def test_llm_claims_are_validated(client, github):
    llm = FakeLLM()
    factory.set_provider_override(lambda: llm)
    repo_id = _setup(client, github)
    doc = _generate(client, repo_id)
    assert doc["version"]["generator"] == "fake/model"
    llm_claims = [c for s in doc["sections"] for c in s["claims"] if c["origin"] == "llm"]
    texts = {c["text"] for c in llm_claims}
    assert "Grounded narrative claim." in texts
    assert "Claim citing nothing real." not in texts
    assert "Serves 9000 requests per second." not in texts
    stated = next(c for c in llm_claims if c["text"] == "Author-stated purpose.")
    assert (stated["classification"], stated["confidence"]) == ("inferred", "medium")
    overview = next(s for s in doc["sections"] if s["key"] == "overview")
    assert any("dropped" in w for w in overview["warnings"])
    # The model only ever saw the fact sheet — never raw file contents.
    assert all("uvicorn.run(" not in p and "def health" not in p for p in llm.prompts)


def test_llm_failure_keeps_static_documentation(client, github):
    factory.set_provider_override(lambda: FakeLLM(fail=True))
    repo_id = _setup(client, github)
    doc = _generate(client, repo_id)
    assert doc["version"]["status"] == "partial"
    overview = next(s for s in doc["sections"] if s["key"] == "overview")
    assert overview["status"] == "partial" and "declined" in overview["error"]
    assert any(c["classification"] == "verified" for c in overview["claims"])


def test_validator_unit():
    sheet = FactSheet("abc", "o/r")
    f = sheet.add("endpoint", "GET /x is declared in a.py", "code", path="a.py", start=3)
    claims, warnings = validate_llm_claims(
        {
            "subsections": [
                {
                    "key": "api",
                    "claims": [
                        {
                            "text": "Has 3 endpoints",
                            "classification": "verified",
                            "confidence": "high",
                            "evidence_ids": [f.id],
                        },
                        {
                            "text": "Exposes GET /x",
                            "classification": "verified",
                            "confidence": "high",
                            "evidence_ids": [f.id],
                        },
                        {
                            "text": "Wrong key",
                            "classification": "verified",
                            "confidence": "high",
                            "evidence_ids": [f.id],
                        },
                    ],
                },
                {
                    "key": "unknown",
                    "claims": [
                        {"text": "x", "classification": "verified", "confidence": "high", "evidence_ids": [f.id]}
                    ],
                },
            ]
        },
        {f.id: f},
        ["api"],
    )
    assert [c.text for c in claims] == ["Exposes GET /x", "Wrong key"]
    assert any("numbers" in w for w in warnings)
