"""In-memory fake of the GitHub endpoints the backend uses."""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any
from urllib.parse import parse_qs

import httpx

PACKAGE_JSON = json.dumps(
    {
        "name": "demo",
        "scripts": {"dev": "next dev", "build": "next build", "start": "next start", "test": "jest"},
        "dependencies": {"next": "16.0.0", "react": "19.0.0", "@supabase/supabase-js": "^2", "stripe": "^14"},
        "devDependencies": {"jest": "^29", "typescript": "^5"},
    }
)
PYPROJECT = """
[project]
name = "demo-api"
dependencies = ["fastapi>=0.115", "SQLAlchemy[asyncio]>=2", "psycopg[binary]", "openai"]
[project.optional-dependencies]
dev = ["pytest>=8"]
[project.scripts]
demo-api = "app.cli:main"
"""
MAIN_PY = """
from fastapi import FastAPI, APIRouter
import uvicorn
from .models import Item

app = FastAPI()
router = APIRouter(prefix="/items")

@app.get("/health")
def health():
    return {"ok": True}

@router.post("/")
async def create_item():
    # Create an item.
    return session.query(Item).all()

if __name__ == "__main__":
    uvicorn.run("app.main:app")
"""
WORKFLOW = """name: CI
on:
  push:
  pull_request:
jobs:
  test:
    runs-on: ubuntu-latest
"""
DOCKERFILE = 'FROM python:3.12-slim\nCOPY . .\nCMD ["uvicorn", "app.main:app"]\n'
COMPOSE = "services:\n  db:\n    image: postgres:16\n  cache:\n    image: redis:7\n"
README = "# Demo\n\nDeploy key: ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghij0123\n"
ROUTE_TS = "export async function GET() { return Response.json({ ok: true }) }\n"

MODELS_PY = '''"""Database models."""
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Item(Base):
    """A catalogue item."""

    __tablename__ = "items"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
'''
DB_TS = """import { createClient } from "@supabase/supabase-js";

export const supabase = createClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.SUPABASE_ANON_KEY!);

/** Load all items for the dashboard. */
export async function listItems() {
  return supabase.from("items").select("*");
}

export async function addItem(name: string) {
  return supabase.from("items").insert({ name });
}
"""
PAGE_TSX = """import { listItems } from "@/lib/db";

export default async function Page() {
  const items = await listItems();
  return <main>{String(items)}</main>;
}
"""
NOTEBOOK_CODE = [
    "import pandas as pd",
    "from sklearn.linear_model import LogisticRegression",
    "from sklearn.metrics import accuracy_score",
    "df = pd.read_csv('data/train.csv')",
    "model = LogisticRegression()",
    "model.fit(df[['a']], df['y'])",
    "print(accuracy_score(df['y'], model.predict(df[['a']])))",
]
NOTEBOOK = json.dumps(
    {
        "cells": [
            {"cell_type": "markdown", "source": ["# Training"]},
            {"cell_type": "code", "source": [line + "\n" for line in NOTEBOOK_CODE]},
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
)
ENV_EXAMPLE = "# Example configuration\nSUPABASE_ANON_KEY=replace-me-example-value\nDATABASE_URL=postgres://user:pass@localhost/db\n"

FILES: dict[str, str | bytes] = {
    "backend/app/models.py": MODELS_PY,
    "src/lib/db.ts": DB_TS,
    "src/app/items/page.tsx": PAGE_TSX,
    "notebooks/train.ipynb": NOTEBOOK,
    ".env.example": ENV_EXAMPLE,
    "README.md": README,
    "package.json": PACKAGE_JSON,
    "backend/pyproject.toml": PYPROJECT,
    "backend/app/main.py": MAIN_PY,
    "backend/tests/test_main.py": "def test_ok():\n    assert True\n",
    "backend/tests/test_items.py": (
        "from app.models import Item\n\n\ndef test_item_table():\n    assert Item.__tablename__\n"
    ),
    "src/app/layout.tsx": "export default function L() { return null }\n",
    "src/app/page.tsx": "export default function P() { return null }\n",
    "src/app/api/health/route.ts": ROUTE_TS,
    ".github/workflows/ci.yml": WORKFLOW,
    "Dockerfile": DOCKERFILE,
    "docker-compose.yml": COMPOSE,
    "supabase/migrations/0001_init.sql": "create table t (id int);\n",
    "openapi.yaml": "openapi: 3.1.0\n",
    ".env": "SECRET=supersecretvalue\n",
    "certs/server.pem": "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\n",
    "config/settings.json": '{"note": "-----BEGIN RSA PRIVATE KEY----- hidden"}',
    "node_modules/left-pad/index.js": "module.exports = 1\n",
    "public/logo.png": b"\x89PNG\r\n\x1a\n\x00\x00",
    "data/huge.json": "[" + ",".join(["1"] * 5000) + "]",
}

REPO_ID = 555
HEAD_SHA = "a" * 40


def _sha(content: bytes) -> str:
    return hashlib.sha1(content).hexdigest()  # noqa: S324 - mimics git object ids


class FakeGitHub:
    def __init__(self) -> None:
        self.current_user: dict[str, Any] = {"id": 1001, "login": "octo-admin"}
        self.requested_blobs: list[str] = []
        self.revoked_tokens: list[str] = []
        self.token_counter = 0
        self.issue_expiring_tokens = False
        self.used_refresh_tokens: set[str] = set()
        self.fail_repo_lookup = False
        self.public_repo = False
        # GraphQL user.contributionsCollection served at POST /graphql (None = user not found).
        self.contributions: dict[str, Any] | None = None
        self.graphql_requests: list[dict[str, Any]] = []
        self.graphql_errors: list[dict[str, Any]] | None = None
        now = "2026-11-10T10:00:00Z"
        # Activity fixtures (commits, PRs, issues, CI) for the activity/progress engine.
        self.commits: list[dict[str, Any]] = [
            {
                "sha": "c" * 40,
                "message": "Add item catalogue endpoints\n\nDetails",
                "date": "2026-11-09T09:00:00Z",
                "login": "octo-admin",
                "files": ["backend/app/main.py", "backend/app/models.py"],
            },
            {
                "sha": "d" * 40,
                "message": "WIP payments integration groundwork",
                "date": "2026-11-10T09:00:00Z",
                "login": "octo-admin",
                "files": ["README.md"],
            },
        ]
        self.pulls: list[dict[str, Any]] = [
            {
                "number": 7,
                "title": "Item catalogue API",
                "state": "closed",
                "created_at": "2026-11-08T08:00:00Z",
                "updated_at": now,
                "merged_at": "2026-11-09T12:00:00Z",
                "user": {"login": "octo-admin"},
                "head": {"ref": "feat/items", "sha": "c" * 40},
                "base": {"ref": "main"},
                "merge_commit_sha": "c" * 40,
                "html_url": "https://github.com/octo-admin/demo/pull/7",
                "draft": False,
            },
        ]
        self.issues: list[dict[str, Any]] = [
            {
                "number": 9,
                "title": "Report export is blocked on vendor API access",
                "state": "open",
                "created_at": "2026-11-05T08:00:00Z",
                "updated_at": now,
                "user": {"login": "octo-admin"},
                "labels": [{"name": "blocked"}],
                "html_url": "https://github.com/octo-admin/demo/issues/9",
            },
            {
                "number": 10,
                "title": "Private roadmap note",
                "state": "open",
                "created_at": "2026-11-06T08:00:00Z",
                "updated_at": now,
                "user": {"login": "octo-admin"},
                "labels": [],
                "html_url": "https://github.com/octo-admin/demo/issues/10",
            },
        ]
        self.runs: list[dict[str, Any]] = [
            {
                "id": 501,
                "name": "CI",
                "head_branch": "main",
                "head_sha": "c" * 40,
                "event": "push",
                "status": "completed",
                "conclusion": "success",
                "created_at": "2026-11-09T09:05:00Z",
                "updated_at": "2026-11-09T09:09:00Z",
                "actor": {"login": "octo-admin"},
                "html_url": "https://github.com/octo-admin/demo/actions/runs/501",
                "run_attempt": 1,
                "workflow_id": 1,
            },
        ]
        self.files = {k: (v.encode() if isinstance(v, str) else v) for k, v in FILES.items()}
        self.by_sha = {_sha(v): (k, v) for k, v in self.files.items()}
        self.head_sha = HEAD_SHA

    def set_file(self, path: str, content: str) -> None:
        """Simulate a new commit that adds or changes one file."""
        self.files[path] = content.encode()
        self.by_sha = {_sha(v): (k, v) for k, v in self.files.items()}
        self.head_sha = hashlib.sha1(repr(sorted(self.by_sha)).encode()).hexdigest()  # noqa: S324

    def remove_file(self, path: str) -> None:
        """Simulate a commit deleting one file."""
        self.files.pop(path)
        self.set_files({})

    def set_files(self, files: dict[str, str]) -> None:
        """Bulk variant of set_file (one new commit adding/changing many files)."""
        for path, content in files.items():
            self.files[path] = content.encode()
        self.by_sha = {_sha(v): (k, v) for k, v in self.files.items()}
        self.head_sha = hashlib.sha1(repr(sorted(self.by_sha)).encode()).hexdigest()  # noqa: S324

    def repo_payload(self) -> dict[str, Any]:
        return {
            "id": REPO_ID,
            "name": "demo",
            "full_name": "octo-admin/demo",
            "owner": {"login": "octo-admin"},
            "description": "Demo repository",
            "html_url": "https://github.com/octo-admin/demo",
            "private": not self.public_repo,
            "visibility": "public" if self.public_repo else "private",
            "fork": False,
            "archived": False,
            "default_branch": "main",
            "language": "TypeScript",
            "topics": ["ai", "nextjs"],
            "stargazers_count": 3,
            "forks_count": 1,
            "pushed_at": "2026-11-01T10:00:00Z",
            "updated_at": "2026-11-02T10:00:00Z",
            "homepage": "https://example.test",
            "size": 120,
            "license": {"spdx_id": "MIT"},
        }

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        host = request.url.host
        if host == "github.com" and path == "/login/oauth/access_token":
            form = parse_qs(request.content.decode())
            assert form["client_secret"] == ["test-client-secret"]
            if form.get("grant_type") == ["refresh_token"]:
                # Like GitHub: a refresh token works once, then it is rotated out.
                used = form["refresh_token"][0]
                if used in self.used_refresh_tokens:
                    return httpx.Response(200, json={"error": "bad_refresh_token"})
                self.used_refresh_tokens.add(used)
            self.token_counter += 1
            body: dict[str, Any] = {
                "access_token": f"ghu_token{self.token_counter}",
                "token_type": "bearer",
                "scope": "",
            }
            if self.issue_expiring_tokens:
                body.update(
                    {
                        "expires_in": 28800,
                        "refresh_token": f"ghr_refresh{self.token_counter}",
                        "refresh_token_expires_in": 15897600,
                    }
                )
            return httpx.Response(200, json=body)

        if request.method == "DELETE" and path.startswith("/applications/"):
            self.revoked_tokens.append(json.loads(request.content)["access_token"])
            return httpx.Response(204)

        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer ghu_"):
            return httpx.Response(401, json={"message": "Bad credentials"})

        if path == "/graphql" and request.method == "POST":
            body = json.loads(request.content)
            self.graphql_requests.append(body)
            if self.graphql_errors:
                return httpx.Response(200, json={"errors": self.graphql_errors})
            user = None if self.contributions is None else {"contributionsCollection": self.contributions}
            return httpx.Response(200, json={"data": {"user": user}})
        if path == "/user":
            return httpx.Response(200, json=self.current_user)
        if path == "/user/repos":
            return httpx.Response(200, json=[self.repo_payload()])
        if path == f"/repositories/{REPO_ID}":
            if self.fail_repo_lookup:
                return httpx.Response(404, json={"message": "Not Found"})
            return httpx.Response(200, json=self.repo_payload())
        if path.startswith("/repositories/"):
            return httpx.Response(404, json={"message": "Not Found"})

        base = "/repos/octo-admin/demo"
        if path == f"{base}/commits":
            since = request.url.params.get("since") or ""
            return httpx.Response(
                200,
                json=[
                    {
                        "sha": c["sha"],
                        "html_url": f"https://github.com/octo-admin/demo/commit/{c['sha']}",
                        "author": {"login": c["login"]},
                        "parents": [{}],
                        "commit": {
                            "message": c["message"],
                            "author": {"date": c["date"]},
                            "committer": {"date": c["date"]},
                        },
                    }
                    for c in self.commits
                    if c["date"] >= since
                ],
            )
        if path.startswith(f"{base}/commits/"):
            sha = path.rsplit("/", 1)[1]
            c = next((c for c in self.commits if c["sha"] == sha), None)
            if c is None:
                return httpx.Response(404, json={"message": "No commit found"})
            return httpx.Response(
                200,
                json={
                    "sha": sha,
                    "files": [{"filename": f} for f in c["files"]],
                    "stats": {"additions": 10, "deletions": 2},
                },
            )
        if path == f"{base}/pulls":
            return httpx.Response(200, json=self.pulls)
        if path == f"{base}/issues":
            return httpx.Response(200, json=self.issues)
        if path == f"{base}/actions/runs":
            return httpx.Response(200, json={"total_count": len(self.runs), "workflow_runs": self.runs})
        if path == f"{base}/languages":
            return httpx.Response(200, json={"TypeScript": 6000, "Python": 3000, "Dockerfile": 100})
        if path == f"{base}/branches":
            return httpx.Response(
                200,
                json=[
                    {"name": "main", "commit": {"sha": self.head_sha}, "protected": True},
                    {"name": "feature/x", "commit": {"sha": "b" * 40}, "protected": False},
                ],
            )
        if path == f"{base}/tags":
            return httpx.Response(200, json=[{"name": "v1.0.0", "commit": {"sha": HEAD_SHA}}])
        if path == f"{base}/releases":
            return httpx.Response(
                200,
                json=[
                    {
                        "name": "First",
                        "tag_name": "v1.0.0",
                        "published_at": "2026-10-01T00:00:00Z",
                        "prerelease": False,
                        "draft": False,
                        "html_url": "https://x",
                    }
                ],
            )
        if path == f"{base}/contributors":
            return httpx.Response(403, json={"message": "too large to list"})
        if path == f"{base}/git/trees/{self.head_sha}":
            tree = [{"path": k, "type": "blob", "sha": _sha(v), "size": len(v)} for k, v in self.files.items()]
            tree.append({"path": "src", "type": "tree", "sha": "c" * 40})
            return httpx.Response(200, json={"sha": self.head_sha, "tree": tree, "truncated": False})
        if path.startswith(f"{base}/git/blobs/"):
            sha = path.rsplit("/", 1)[1]
            name, content = self.by_sha[sha]
            self.requested_blobs.append(name)
            return httpx.Response(
                200, json={"encoding": "base64", "content": base64.b64encode(content).decode(), "size": len(content)}
            )
        return httpx.Response(404, json={"message": f"unhandled {path}"})
