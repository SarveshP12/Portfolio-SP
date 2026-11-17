"""Versioned knowledge graphs: scan → modify code → rescan; both versions are kept and comparable."""

from __future__ import annotations

from sqlalchemy import select

from app.db import get_sessionmaker
from app.llm import factory
from app.models import DocumentationVersion, GraphVersion
from tests.conftest import CSRF, sign_in
from tests.fake_github import REPO_ID


def test_graph_versions_are_retained_and_comparable(client, github):
    factory.set_provider_override(lambda: None)
    try:
        github.public_repo = True
        sign_in(client, github)
        repo_id = client.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=CSRF).json()[
            "imported"
        ][0]["id"]
        assert client.post(f"/repositories/{repo_id}/documentation", headers=CSRF).status_code == 202
        first_sha = github.head_sha

        # A commit that adds a module, changes an existing function and deletes a test file.
        github.set_files(
            {
                "backend/app/billing.py": "from app.models import Item\n\n\ndef invoice(item: Item):\n"
                "    return describe(item)\n\n\ndef describe(item):\n    return str(item)\n",
                "backend/app/main.py": github.files["backend/app/main.py"].decode()
                + "\n\ndef shutdown_hook():\n    return None\n",
            }
        )
        github.remove_file("backend/tests/test_main.py")
        client.post(f"/repositories/{repo_id}/sync", headers=CSRF)  # docs exist → regenerated → new graph

        versions = client.get(f"/repositories/{repo_id}/graph/versions").json()["versions"]
        assert [v["version_number"] for v in versions] == [2, 1]  # nothing deleted
        v2, v1 = versions
        assert v1["commit_sha"] == first_sha and v2["commit_sha"] == github.head_sha != first_sha
        assert v2["base_version_id"] == v1["id"] and v2["created_at"] and v1["analysis_version"]

        diff = client.get(f"/repositories/{repo_id}/graph/compare?from=1&to=2").json()
        added = {n["key"] for n in diff["nodes"]["added"]}
        removed = {n["key"] for n in diff["nodes"]["removed"]}
        assert {
            "sym:backend/app/billing.py#invoice",
            "sym:backend/app/billing.py#describe",
            "sym:backend/app/main.py#shutdown_hook",
        } <= added
        assert "file:backend/tests/test_main.py" in removed
        assert any(k.startswith("sym:backend/tests/test_main.py#") for k in removed)
        assert diff["summary"]["nodes"]["added"] >= 3 and diff["summary"]["nodes"]["removed"] >= 1
        added_edges = {e["key"] for e in diff["edges"]["added"]}
        assert "calls|sym:backend/app/billing.py#invoice|sym:backend/app/billing.py#describe" in added_edges
        # Reverse comparison is symmetric.
        back = client.get(f"/repositories/{repo_id}/graph/compare?from=2&to=1").json()
        assert {n["key"] for n in back["nodes"]["removed"]} == added

        # Historical versions stay inspectable, with their own change log and evidence (call sites).
        old = client.get(f"/graph/versions/{v1['id']}").json()
        assert old["version"]["commit_sha"] == first_sha and sum(old["nodes_by_kind"].values()) > 0
        new = client.get(f"/graph/versions/{v2['id']}?change=added").json()
        assert new["changes"] and all(c["change"] == "added" for c in new["changes"])
        sites = client.get(f"/graph/versions/{v2['id']}/call-sites?file=backend/app/billing.py").json()
        assert any(
            s["callee_symbol"] == "describe" and s["line"] == 5 and s["analysis_version"] for s in sites["call_sites"]
        )

        # Each documentation version points at the graph version it was generated from.
        with get_sessionmaker()() as db:
            docs = db.scalars(select(DocumentationVersion).order_by(DocumentationVersion.version_number)).all()
            graphs = {g.id: g.commit_sha for g in db.scalars(select(GraphVersion))}
            assert [graphs[d.graph_version_id] for d in docs] == [d.commit_sha for d in docs]
            assert len({d.graph_version_id for d in docs}) == 2
    finally:
        factory.set_provider_override(None)
