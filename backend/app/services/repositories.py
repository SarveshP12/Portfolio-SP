"""Repository discovery (live from GitHub) and registration (import)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.github.client import GitHubClient
from app.models import GitHubIntegration, GitHubRepository, RepositoryScan


def parse_ts(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def summarise_remote(repo: dict[str, Any]) -> dict[str, Any]:
    """The subset of a GitHub repository payload exposed to the admin UI."""
    owner = repo.get("owner") or {}
    return {
        "github_repo_id": repo["id"],
        "full_name": repo.get("full_name"),
        "name": repo.get("name"),
        "owner_login": owner.get("login"),
        "description": repo.get("description"),
        "html_url": repo.get("html_url"),
        "visibility": repo.get("visibility") or ("private" if repo.get("private") else "public"),
        "is_private": bool(repo.get("private")),
        "is_fork": bool(repo.get("fork")),
        "is_archived": bool(repo.get("archived")),
        "default_branch": repo.get("default_branch"),
        "language": repo.get("language"),
        "topics": list(repo.get("topics") or [])[:30],
        "stargazers_count": int(repo.get("stargazers_count") or 0),
        "forks_count": int(repo.get("forks_count") or 0),
        "pushed_at": repo.get("pushed_at"),
        "updated_at": repo.get("updated_at"),
    }


def apply_remote(record: GitHubRepository, repo: dict[str, Any]) -> None:
    s = summarise_remote(repo)
    record.github_repo_id = s["github_repo_id"]
    record.owner_login = s["owner_login"] or ""
    record.name = s["name"] or ""
    record.full_name = s["full_name"] or ""
    record.description = s["description"]
    record.html_url = s["html_url"] or ""
    record.visibility = s["visibility"] if s["visibility"] in ("public", "private", "internal") else "private"
    record.is_private = s["is_private"]
    record.is_fork = s["is_fork"]
    record.is_archived = s["is_archived"]
    record.default_branch = s["default_branch"]
    record.primary_language = s["language"]
    record.topics = s["topics"]
    record.stargazers_count = s["stargazers_count"]
    record.forks_count = s["forks_count"]
    record.pushed_at = parse_ts(s["pushed_at"])
    record.github_updated_at = parse_ts(s["updated_at"])


def list_available(
    db: Session, client: GitHubClient, integration: GitHubIntegration, max_items: int
) -> list[dict[str, Any]]:
    remote = client.list_accessible_repositories(max_items)
    imported = {
        r.github_repo_id: r
        for r in db.scalars(select(GitHubRepository).where(GitHubRepository.integration_id == integration.id))
    }
    out = []
    for repo in remote:
        item = summarise_remote(repo)
        local = imported.get(repo["id"])
        item["imported_repository_id"] = local.id if local else None
        out.append(item)
    return out


def import_repositories(
    db: Session, client: GitHubClient, integration: GitHubIntegration, repo_ids: list[int]
) -> tuple[list[GitHubRepository], list[dict[str, Any]]]:
    """Register repositories by GitHub ID. Metadata is fetched from GitHub with
    the user's token — never taken from the request — so only repositories the
    token can read can be imported. Returns (imported, failures)."""
    imported: list[GitHubRepository] = []
    failures: list[dict[str, Any]] = []
    for repo_id in dict.fromkeys(repo_ids):
        try:
            remote = client.get_repository_by_id(repo_id)
        except Exception as exc:  # noqa: BLE001 - reported per repository
            failures.append({"github_repo_id": repo_id, "error": str(exc)[:300]})
            continue
        record = db.scalar(
            select(GitHubRepository).where(
                GitHubRepository.integration_id == integration.id, GitHubRepository.github_repo_id == repo_id
            )
        )
        if record is None:
            record = GitHubRepository(integration_id=integration.id, imported_at=datetime.now(UTC))
            db.add(record)
        apply_remote(record, remote)
        record.connection_status = "connected"
        record.tracking_enabled = True
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            failures.append({"github_repo_id": repo_id, "error": "conflict while saving"})
            continue
        imported.append(record)
    return imported, failures


class ScanAlreadyActive(Exception):
    pass


def enqueue_scan(db: Session, repository: GitHubRepository, trigger: str) -> RepositoryScan:
    """Create a queued scan. The partial unique index guarantees at most one
    queued/running scan per repository, even under concurrent requests."""
    scan = RepositoryScan(
        repository_id=repository.id, trigger=trigger, status="queued", branch=repository.default_branch
    )
    db.add(scan)
    repository.sync_status = "queued"
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ScanAlreadyActive from exc
    return scan
