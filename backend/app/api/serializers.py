"""Response shapes. Credentials are never part of any serializer."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.models import GitHubIntegration, GitHubRepository, RepositoryScan


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).isoformat()


def integration_out(i: GitHubIntegration | None) -> dict[str, Any] | None:
    if i is None:
        return None
    return {
        "github_login": i.github_login,
        "status": i.status,
        "has_credentials": i.access_token_encrypted is not None,
        "scopes": i.scopes,
        "token_expires_at": iso(i.token_expires_at),
        "connected_at": iso(i.connected_at),
        "disconnected_at": iso(i.disconnected_at),
        "last_error": i.last_error,
        "last_error_at": iso(i.last_error_at),
    }


def repository_out(r: GitHubRepository) -> dict[str, Any]:
    return {
        "id": r.id,
        "github_repo_id": r.github_repo_id,
        "full_name": r.full_name,
        "name": r.name,
        "owner_login": r.owner_login,
        "description": r.description,
        "html_url": r.html_url,
        "visibility": r.visibility,
        "is_private": r.is_private,
        "is_fork": r.is_fork,
        "is_archived": r.is_archived,
        "default_branch": r.default_branch,
        "primary_language": r.primary_language,
        "topics": r.topics or [],
        "stargazers_count": r.stargazers_count,
        "forks_count": r.forks_count,
        "pushed_at": iso(r.pushed_at),
        "github_updated_at": iso(r.github_updated_at),
        "tracking_enabled": r.tracking_enabled,
        "show_on_portfolio": r.show_on_portfolio,
        "portfolio_eligible": r.visibility == "public" and not r.is_private,
        "connection_status": r.connection_status,
        "sync_status": r.sync_status,
        "last_sync_error": r.last_sync_error,
        "last_synced_at": iso(r.last_synced_at),
        "last_successful_sync_at": iso(r.last_successful_sync_at),
        "imported_at": iso(r.imported_at),
    }


def scan_out(s: RepositoryScan, include_profile: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": s.id,
        "trigger": s.trigger,
        "status": s.status,
        "branch": s.branch,
        "commit_sha": s.commit_sha,
        "files_total": s.files_total,
        "files_recorded": s.files_recorded,
        "files_inspected": s.files_inspected,
        "files_excluded": s.files_excluded,
        "bytes_fetched": s.bytes_fetched,
        "tree_truncated": s.tree_truncated,
        "limits_hit": s.limits_hit or [],
        "warnings": s.warnings or [],
        "error": s.error,
        "started_at": iso(s.started_at),
        "finished_at": iso(s.finished_at),
        "created_at": iso(s.created_at),
    }
    if include_profile:
        out["profile"] = s.profile
    return out
