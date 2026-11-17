"""Handling of verified GitHub webhook events."""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.ingestion import ingest_push_payload
from app.config import Settings
from app.jobs.handlers import enqueue_activity_job, enqueue_scan_job
from app.jobs.queue import JobAlreadyActive
from app.models import GitHubIntegration, GitHubRepository
from app.services.repositories import ScanAlreadyActive, apply_remote


def _repos_by_github_id(db: Session, repo_id: Any) -> list[GitHubRepository]:
    if not isinstance(repo_id, int):
        return []
    return list(db.scalars(select(GitHubRepository).where(GitHubRepository.github_repo_id == repo_id)))


def handle_event(db: Session, event: str, payload: dict[str, Any], settings: Settings) -> tuple[str, list[int]]:
    """Returns (outcome, job_ids_to_dispatch)."""
    action = payload.get("action")
    repo_payload = payload.get("repository") if isinstance(payload.get("repository"), dict) else None

    if event == "ping":
        return "pong", []

    if event == "push" and repo_payload:
        jobs: list[int] = []
        recorded = 0
        for repo in _repos_by_github_id(db, repo_payload.get("id")):
            integration = repo.integration
            if not repo.tracking_enabled or repo.connection_status != "connected" or integration.status != "active":
                continue
            # Activity is recorded for every branch, straight from the payload.
            ingest_push_payload(db, repo, payload)
            recorded += 1
            if payload.get("ref") != f"refs/heads/{repo.default_branch}":
                continue
            try:
                _, job = enqueue_scan_job(db, settings, repo, "webhook", "github:webhook")
                jobs.append(job.id)  # the scan re-assesses tracked features when it finishes
            except (ScanAlreadyActive, JobAlreadyActive):
                pass
        if not recorded:
            return "ignored", []
        return f"recorded push; queued {len(jobs)} scan(s)", jobs

    if event in ("pull_request", "issues", "release", "workflow_run") and repo_payload:
        jobs = []
        for repo in _repos_by_github_id(db, repo_payload.get("id")):
            if (
                not repo.tracking_enabled
                or repo.connection_status != "connected"
                or repo.integration.status != "active"
            ):
                continue
            with contextlib.suppress(JobAlreadyActive):
                jobs.append(enqueue_activity_job(db, settings, repo.id, created_by=f"github:{event}").id)
        return (f"{event}: queued {len(jobs)} activity sync(s)" if jobs else "ignored"), jobs

    if event == "repository" and repo_payload:
        repos = _repos_by_github_id(db, repo_payload.get("id"))
        for repo in repos:
            if action == "deleted":
                repo.connection_status = "inaccessible"
                repo.last_sync_error = "Repository was deleted on GitHub."
            elif action == "transferred":
                apply_remote(repo, repo_payload)
                repo.connection_status = "inaccessible"
                repo.last_sync_error = "Repository was transferred; re-sync to confirm access."
            elif "id" in repo_payload and "full_name" in repo_payload:
                apply_remote(repo, repo_payload)
        db.commit()
        return f"repository {action}: updated {len(repos)}", []

    if event == "installation_repositories":
        updated = 0
        for key, status in (("repositories_removed", "inaccessible"), ("repositories_added", "connected")):
            for item in payload.get(key) or []:
                for repo in _repos_by_github_id(db, (item or {}).get("id")):
                    repo.connection_status = status
                    updated += 1
        db.commit()
        return f"installation repositories {action}: updated {updated}", []

    if event == "installation" and action in ("deleted", "suspend"):
        updated = 0
        for item in payload.get("repositories") or []:
            for repo in _repos_by_github_id(db, (item or {}).get("id")):
                repo.connection_status = "inaccessible"
                updated += 1
        db.commit()
        return f"installation {action}: updated {updated}", []

    if event == "github_app_authorization" and action == "revoked":
        sender_id = (payload.get("sender") or {}).get("id")
        revoked_for = db.scalar(select(GitHubIntegration).where(GitHubIntegration.github_user_id == sender_id))
        if revoked_for:
            revoked_for.access_token_encrypted = None
            revoked_for.refresh_token_encrypted = None
            revoked_for.status = "disconnected"
            revoked_for.disconnected_at = datetime.now(UTC)
            revoked_for.last_error = "Authorization was revoked on GitHub."
            for repo in revoked_for.repositories:
                repo.connection_status = "disconnected"
            db.commit()
            return "authorization revoked", []
        return "ignored", []

    return "ignored", []
