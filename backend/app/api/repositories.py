"""Repository discovery, import, tracking, sync, scans and file structure."""

from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.serializers import repository_out, scan_out
from app.config import Settings, get_settings
from app.db import get_db
from app.github.client import GitHubError
from app.jobs.dispatch import dispatch
from app.jobs.handlers import enqueue_scan_job
from app.jobs.queue import JobAlreadyActive
from app.models import (
    GitHubIntegration,
    GitHubRepository,
    RepositoryBranch,
    RepositoryDependency,
    RepositoryFile,
    RepositoryLanguage,
    RepositoryScan,
)
from app.security.auth import Principal, current_principal, require_admin
from app.security.crypto import TokenCipherError, get_cipher
from app.services import integrations
from app.services.repositories import ScanAlreadyActive, import_repositories, list_available

router = APIRouter(tags=["repositories"])


class ImportRequest(BaseModel):
    github_repo_ids: list[int] = Field(min_length=1, max_length=50)


class RepositoryUpdate(BaseModel):
    tracking_enabled: bool | None = None
    show_on_portfolio: bool | None = None


def _active_integration(db: Session, principal: Principal) -> GitHubIntegration:
    integration = integrations.get_integration(db, principal.github_user_id)
    if integration is None or integration.status == "disconnected":
        raise HTTPException(status.HTTP_409_CONFLICT, "Connect GitHub first.")
    return integration


def _github_call(db: Session, integration: GitHubIntegration, exc: Exception) -> HTTPException:
    if isinstance(exc, integrations.IntegrationUnavailable):
        return HTTPException(status.HTTP_409_CONFLICT, str(exc))
    if isinstance(exc, TokenCipherError):
        return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    if isinstance(exc, GitHubError):
        integrations.record_error(
            db, integration, f"GitHub API {exc.status}: {exc.message}", status="error" if exc.is_auth_error else None
        )
        return HTTPException(status.HTTP_502_BAD_GATEWAY, f"GitHub API error {exc.status}: {exc.message}")
    raise exc


def _repo_or_404(db: Session, repository_id: int) -> GitHubRepository:
    repo = db.get(GitHubRepository, repository_id)
    if repo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Repository not found.")
    return repo


@router.get("/github/repositories")
def available_repositories(
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Live list of repositories this GitHub connection can read (manual refresh = call again)."""
    integration = _active_integration(db, principal)
    try:
        with integrations.client_for(db, settings, get_cipher(), integration) as client:
            items = list_available(db, client, integration, settings.discovery_max_pages * 100)
    except (GitHubError, integrations.IntegrationUnavailable, TokenCipherError) as exc:
        raise _github_call(db, integration, exc) from exc
    if integration.status == "error":
        integration.status, integration.last_error = "active", None
        db.commit()
    return {"repositories": items, "truncated": len(items) >= settings.discovery_max_pages * 100}


@router.post("/repositories/import", status_code=status.HTTP_201_CREATED)
def import_selected(
    body: ImportRequest,
    background: BackgroundTasks,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    integration = _active_integration(db, principal)
    try:
        with integrations.client_for(db, settings, get_cipher(), integration) as client:
            imported, failures = import_repositories(db, client, integration, body.github_repo_ids)
    except (GitHubError, integrations.IntegrationUnavailable, TokenCipherError) as exc:
        raise _github_call(db, integration, exc) from exc
    job_ids: dict[int, int] = {}
    for repo in imported:
        try:
            _, job = enqueue_scan_job(db, settings, repo, "import", principal.github_login)
            job_ids[repo.id] = job.id
            dispatch(background, settings, job.id)
        except (ScanAlreadyActive, JobAlreadyActive):
            pass
    return {"imported": [{**repository_out(r), "job_id": job_ids.get(r.id)} for r in imported], "failed": failures}


@router.get("/repositories")
def list_repositories(_: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict[str, Any]:
    repos = db.scalars(select(GitHubRepository).order_by(GitHubRepository.full_name)).all()
    return {"repositories": [repository_out(r) for r in repos]}


@router.get("/repositories/{repository_id}")
def repository_detail(
    repository_id: int, _: Principal = Depends(current_principal), db: Session = Depends(get_db)
) -> dict[str, Any]:
    repo = _repo_or_404(db, repository_id)
    meta = repo.metadata_record
    branches = db.scalars(
        select(RepositoryBranch)
        .where(RepositoryBranch.repository_id == repo.id)
        .order_by(RepositoryBranch.is_default.desc(), RepositoryBranch.name)
        .limit(100)
    ).all()
    languages = db.scalars(
        select(RepositoryLanguage)
        .where(RepositoryLanguage.repository_id == repo.id)
        .order_by(RepositoryLanguage.bytes.desc())
    ).all()
    branch_count = db.scalar(select(func.count()).where(RepositoryBranch.repository_id == repo.id)) or 0
    latest = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.created_at.desc(), RepositoryScan.id.desc())
        .limit(1)
    )
    return {
        "repository": repository_out(repo),
        "metadata": None
        if meta is None
        else {
            "homepage": meta.homepage,
            "license": meta.license_spdx,
            "size_kb": meta.size_kb,
            "head_commit_sha": meta.head_commit_sha,
            "tags": meta.tags,
            "releases": meta.releases,
            "contributors": meta.contributors,
            "readme_path": meta.readme_path,
            "readme_excerpt": meta.readme_excerpt,
        },
        "profile": meta.profile if meta else None,
        "branches": [
            {"name": b.name, "commit_sha": b.commit_sha, "is_default": b.is_default, "is_protected": b.is_protected}
            for b in branches
        ],
        "branch_count": branch_count,
        "languages": [
            {"language": lang.language, "bytes": lang.bytes, "percentage": float(lang.percentage)} for lang in languages
        ],
        "latest_scan": scan_out(latest) if latest else None,
    }


@router.patch("/repositories/{repository_id}")
def update_repository(
    repository_id: int, body: RepositoryUpdate, _: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    repo = _repo_or_404(db, repository_id)
    if body.tracking_enabled is None and body.show_on_portfolio is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Nothing to update.")
    if body.tracking_enabled is not None:
        repo.tracking_enabled = body.tracking_enabled
    if body.show_on_portfolio is not None:
        repo.show_on_portfolio = body.show_on_portfolio
    db.commit()
    return {"repository": repository_out(repo)}


@router.delete("/repositories/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_repository(repository_id: int, _: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> None:
    repo = _repo_or_404(db, repository_id)
    db.delete(repo)
    db.commit()


@router.post("/repositories/{repository_id}/sync", status_code=status.HTTP_202_ACCEPTED)
def trigger_sync(
    repository_id: int,
    background: BackgroundTasks,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    repo = _repo_or_404(db, repository_id)
    if repo.integration.status == "disconnected":
        raise HTTPException(status.HTTP_409_CONFLICT, "GitHub is disconnected; reconnect to sync.")
    try:
        scan, job = enqueue_scan_job(db, settings, repo, "manual", principal.github_login)
    except (ScanAlreadyActive, JobAlreadyActive) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "A scan is already queued or running.") from exc
    dispatch(background, settings, job.id)
    return {"scan": scan_out(scan), "job_id": job.id}


@router.get("/repositories/{repository_id}/scans")
def scan_history(
    repository_id: int,
    limit: int = Query(25, ge=1, le=100),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _repo_or_404(db, repository_id)
    scans = db.scalars(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repository_id)
        .order_by(RepositoryScan.created_at.desc(), RepositoryScan.id.desc())
        .limit(limit)
    ).all()
    return {"scans": [scan_out(s) for s in scans]}


@router.get("/repositories/{repository_id}/tree")
def file_tree(
    repository_id: int,
    path: str = Query("", max_length=1000),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Immediate children (directories + files) of `path` in the latest scan."""
    _repo_or_404(db, repository_id)
    prefix = path.strip("/")
    if ".." in prefix.split("/"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid path.")
    like = (prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "/%") if prefix else "%"
    rows = db.execute(
        select(
            RepositoryFile.path,
            RepositoryFile.directory,
            RepositoryFile.name,
            RepositoryFile.size_bytes,
            RepositoryFile.category,
            RepositoryFile.language,
            RepositoryFile.is_excluded,
            RepositoryFile.exclusion_reason,
            RepositoryFile.inspected,
        ).where(RepositoryFile.repository_id == repository_id, RepositoryFile.path.like(like, escape="\\"))
    ).all()
    dirs: Counter[str] = Counter()
    files = []
    depth = len(prefix.split("/")) if prefix else 0
    for r in rows:
        parts = r.path.split("/")
        if len(parts) == depth + 1:
            files.append(
                {
                    "path": r.path,
                    "name": r.name,
                    "size_bytes": r.size_bytes,
                    "category": r.category,
                    "language": r.language,
                    "is_excluded": r.is_excluded,
                    "exclusion_reason": r.exclusion_reason,
                    "inspected": r.inspected,
                }
            )
        elif len(parts) > depth + 1:
            dirs["/".join(parts[: depth + 1])] += 1
    return {
        "path": prefix,
        "directories": [{"path": d, "name": d.rsplit("/", 1)[-1], "file_count": n} for d, n in sorted(dirs.items())],
        "files": sorted(files, key=lambda f: f["name"].lower()),
    }


@router.get("/repositories/{repository_id}/dependencies")
def dependencies(
    repository_id: int, _: Principal = Depends(current_principal), db: Session = Depends(get_db)
) -> dict[str, Any]:
    _repo_or_404(db, repository_id)
    deps = db.scalars(
        select(RepositoryDependency)
        .where(RepositoryDependency.repository_id == repository_id)
        .order_by(RepositoryDependency.manifest_path, RepositoryDependency.dependency_type, RepositoryDependency.name)
    ).all()
    return {
        "dependencies": [
            {
                "ecosystem": d.ecosystem,
                "name": d.name,
                "version_spec": d.version_spec,
                "manifest_path": d.manifest_path,
                "dependency_type": d.dependency_type,
            }
            for d in deps
        ]
    }
