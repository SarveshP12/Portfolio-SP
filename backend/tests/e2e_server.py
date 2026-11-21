"""Backend for the Playwright browser tests (test harness — never used in production).

Creates a throwaway SQLite database, seeds it through the real HTTP API with the fake
GitHub (import → scan → documentation → second commit → approve/publish → activity → features),
writes the admin session cookie to a JSON file for the browser tests, then serves the API
with uvicorn. Every GitHub call (including live ones made while the browser tests run)
goes to the in-process fake, so no network or credentials are involved.

    python -m tests.e2e_server --port 8765 --app-url http://localhost:3100 --out ../e2e/.state
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--app-url", default="http://localhost:3100")
    parser.add_argument("--out", default="../e2e/.state")
    args = parser.parse_args()

    out = Path(args.out).resolve()
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    from cryptography.fernet import Fernet

    os.environ.update(
        {
            "SOS_ENV_FILE": "",  # never read backend/.env
            "DATABASE_URL": f"sqlite:///{(out / 'e2e.db').as_posix()}",
            "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode(),
            "GITHUB_CLIENT_ID": "Iv1.testclient",
            "GITHUB_CLIENT_SECRET": "test-client-secret",
            "GITHUB_WEBHOOK_SECRET": "test-webhook-secret",
            "ADMIN_GITHUB_USER_IDS": "1001",
            "VIEWER_GITHUB_USER_IDS": "2002",
            "APP_URL": args.app_url,
            "JOBS_EXECUTION": "inline",
            "LOG_FORMAT": "text",
            "LLM_PROVIDER": "none",
            "SESSION_TTL_HOURS": "12",
            "ACTIVITY_SYNC_INTERVAL_MINUTES": "0",
            # As in production: direct requests without the secret are refused, so the site's
            # server-side fetches and the /api/backend proxy must both send it.
            "PROXY_SHARED_SECRET": "e2e-proxy-secret",
        }
    )

    from fastapi.testclient import TestClient

    from app.db import Base, get_engine
    from app.github import client as gh_client
    from app.main import create_app
    from tests.fake_github import REPO_ID, FakeGitHub

    Base.metadata.create_all(get_engine())
    fake = FakeGitHub()
    fake.public_repo = True
    gh_client.set_transport(fake.transport())
    csrf = {"x-sos-csrf": "1"}
    app = create_app()
    # Seeding talks to the API directly, so it presents the proxy secret like the site does.
    with TestClient(app, base_url=args.app_url, headers={"x-sos-proxy-secret": "e2e-proxy-secret"}) as c:
        start = c.get("/auth/github/login", follow_redirects=False)
        state = start.headers["location"].split("state=")[1].split("&")[0]
        c.get(f"/auth/github/callback?code=abc&state={state}", follow_redirects=False)
        cookie = c.cookies.get("sos_session")
        repo_id = c.post("/repositories/import", json={"github_repo_ids": [REPO_ID]}, headers=csrf).json()["imported"][
            0
        ]["id"]
        c.patch(f"/repositories/{repo_id}", json={"show_on_portfolio": True}, headers=csrf)
        v1 = c.post(f"/repositories/{repo_id}/documentation", headers=csrf).json()["version"]
        c.post(f"/documentation/{v1['id']}/approve", headers=csrf)
        c.post(f"/documentation/{v1['id']}/publish", headers=csrf)
        # A second commit → rescan → documentation v2 (draft, in the approval queue) + graph v2.
        fake.set_file(
            "backend/app/billing.py",
            "from app.models import Item\n\n\ndef invoice(item: Item):\n    return describe(item)\n\n\n"
            "def describe(item):\n    return str(item)\n",
        )
        c.post(f"/repositories/{repo_id}/sync", headers=csrf)
        c.post(f"/repositories/{repo_id}/activity/sync", json={"full": True}, headers=csrf)
        # One signed webhook delivery, so the admin deliveries panel has a real row.
        from app.security.webhooks import compute_signature

        ping = json.dumps({"zen": "Keep it logically awesome."}).encode()
        c.post(
            "/webhooks/github",
            content=ping,
            headers={
                "content-type": "application/json",
                "x-github-event": "ping",
                "x-github-delivery": "e2e-ping-1",
                "x-hub-signature-256": compute_signature("test-webhook-secret", ping),
            },
        )
        # Features for a hand-written case study, linked to the repository.
        slug = "turbofan-engine-digital-twin"
        ids = []
        for title, kw in [
            ("Item catalogue API", ["item", "catalogue"]),
            ("Telemetry ingestion", ["telemetry"]),
            ("Payments", ["payments"]),
            ("Internal experiment", ["zzz-never-matches"]),
        ]:
            body = {
                "title": title,
                "repository_id": repo_id,
                "keywords": kw,
                "description": f"{title} for the demo project.",
                "priority": "high",
            }
            ids.append(c.post(f"/projects/{slug}/features", json=body, headers=csrf).json()["feature"]["id"])
        c.post(f"/projects/{slug}/milestones", json={"title": "MVP", "status": "in_progress"}, headers=csrf)
        c.post(f"/projects/{slug}/assess", headers=csrf)
        c.post(f"/features/{ids[0]}/accept", json={"note": "Verified in review."}, headers=csrf)
        c.post(f"/features/{ids[2]}/status", json={"status": "planned", "note": "Not started."}, headers=csrf)
        # Writing: one visible LinkedIn post (rendered by the built site) and one hidden (must never appear).
        for title, visible in [("E2E seeded LinkedIn post", True), ("E2E hidden LinkedIn post", False)]:
            entry = {
                "platform": "linkedin",
                "url": f"https://www.linkedin.com/posts/e2e-{'visible' if visible else 'hidden'}-activity-1",
                "title": title,
                "excerpt": "Seeded by the browser-test backend.",
                "category": "software",
                "tags": ["testing"],
                "published_on": "2026-01-15",
                "is_visible": visible,
            }
            assert c.post("/writing", json=entry, headers=csrf).status_code == 201
    (out / "state.json").write_text(
        json.dumps(
            {"cookie": cookie, "repository_id": repo_id, "project_slug": f"github-{repo_id}", "case_study_slug": slug}
        )
    )
    print(f"e2e backend seeded (repository {repo_id}); serving on {args.port}", flush=True)

    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
