"""Job types: enqueue helpers, handlers, failure hooks and error classification."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import or_, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.activity.ingestion import sync_activity
from app.activity.profile import ProfileUnavailable, sync_profile
from app.config import Settings
from app.github.client import GitHubError
from app.intelligence import documentation_versioning_service as versioning
from app.intelligence.pipeline import execute_documentation, mark_documentation_failed, safe_error
from app.jobs import queue
from app.jobs.context import JobTimeout
from app.models import (
    ACTIVE_JOB_STATUSES,
    DocumentationVersion,
    GitHubActivity,
    GitHubRepository,
    Job,
    ProjectFeature,
    RepositoryScan,
)
from app.progress.service import run_progress
from app.security.crypto import TokenCipherError
from app.services import integrations
from app.services.repositories import ScanAlreadyActive, enqueue_scan
from app.services.sync import PermanentJobError, execute_scan, mark_scan_failed, safe_message

SessionFactory = Callable[[], Session]


# -- enqueueing ------------------------------------------------------------------


def enqueue_scan_job(
    db: Session, settings: Settings, repo: GitHubRepository, trigger: str, created_by: str | None
) -> tuple[RepositoryScan, Job]:
    """Create the scan record and its job. Raises ScanAlreadyActive / JobAlreadyActive."""
    scan = enqueue_scan(db, repo, trigger)
    try:
        job = queue.enqueue(
            db,
            settings,
            "scan",
            repository_id=repo.id,
            payload={"scan_id": scan.id},
            idempotency_key=f"scan:{repo.id}",
            created_by=created_by,
        )
    except queue.JobAlreadyActive:
        mark_scan_failed(scan.id, "Superseded: a scan job for this repository is already active.")
        raise
    return scan, job


def enqueue_documentation_job(
    db: Session, settings: Settings, repo: GitHubRepository, trigger: str, created_by: str | None
) -> tuple[DocumentationVersion, Job]:
    version = versioning.create_version(db, repo, trigger)
    try:
        job = queue.enqueue(
            db,
            settings,
            "documentation",
            repository_id=repo.id,
            payload={"version_id": version.id},
            idempotency_key=f"documentation:{repo.id}",
            created_by=created_by,
            priority=200,
        )
    except queue.JobAlreadyActive:
        mark_documentation_failed(version.id, "Superseded: a documentation job for this repository is already active.")
        raise
    return version, job


# -- handlers --------------------------------------------------------------------


def _follow_up(settings: Settings, job_id: int | None) -> None:
    """Inline mode has no worker: run jobs enqueued by another job immediately."""
    if job_id and settings.jobs_execution.lower() == "inline":
        from app.jobs.runner import run_inline

        run_inline(job_id)


def enqueue_activity_job(
    db: Session, settings: Settings, repository_id: int, *, full: bool = False, created_by: str | None = None
) -> Job:
    return queue.enqueue(
        db,
        settings,
        "activity",
        repository_id=repository_id,
        payload={"repository_id": repository_id, "full": full},
        idempotency_key=f"activity:{repository_id}",
        created_by=created_by,
        priority=150,
    )


def enqueue_progress_job(
    db: Session,
    settings: Settings,
    repository_id: int,
    *,
    trigger: str,
    changed_files: list[str] | None = None,
    created_by: str | None = None,
) -> Job:
    return queue.enqueue(
        db,
        settings,
        "progress",
        repository_id=repository_id,
        payload={"repository_id": repository_id, "trigger": trigger, "changed_files": (changed_files or [])[:2000]},
        idempotency_key=f"progress:{repository_id}",
        created_by=created_by,
        priority=180,
    )


def _changed_since_previous_scan(db: Session, repository_id: int, scan_id: int) -> list[str]:
    """Files touched by commits recorded since the previous successful scan (from ingested activity)."""
    previous = db.scalar(
        select(RepositoryScan)
        .where(
            RepositoryScan.repository_id == repository_id,
            RepositoryScan.status == "succeeded",
            RepositoryScan.id != scan_id,
        )
        .order_by(RepositoryScan.finished_at.desc())
        .limit(1)
    )
    q = select(GitHubActivity.changed_files).where(
        GitHubActivity.repository_id == repository_id, GitHubActivity.activity_type == "commit"
    )
    if previous is not None and previous.finished_at is not None:
        # Ingestion time as well as commit time: author dates can predate the previous scan (rebases, late pushes).
        since = previous.finished_at - timedelta(hours=1)
        q = q.where(or_(GitHubActivity.occurred_at >= since, GitHubActivity.created_at >= since))
    else:
        q = q.where(GitHubActivity.occurred_at >= datetime.now(UTC) - timedelta(days=7))
    out: list[str] = []
    for files in db.scalars(q):
        out += list(files or [])
    return list(dict.fromkeys(out))


def handle_scan(ctx: Any, payload: dict[str, Any], settings: Settings, factory: SessionFactory) -> dict[str, Any]:
    result = execute_scan(int(payload["scan_id"]), settings=settings, session_factory=factory, ctx=ctx)
    if result.get("already_done"):
        return result
    with factory() as db:
        repo = db.get(GitHubRepository, result["repository_id"])
        if repo is None:
            return result
        # Regenerate documentation affected by a new commit (only when documentation already exists).
        if settings.docs_auto_regenerate and versioning.should_regenerate_after_scan(
            db, repo, result.get("commit_sha")
        ):
            try:
                _, job = enqueue_documentation_job(db, settings, repo, "scan", "system:post-scan")
                result["documentation_job_id"] = job.id
            except (queue.JobAlreadyActive, versioning.DocumentationBusy, versioning.InvalidTransition):
                pass
        # Re-assess tracked features of this repository against the new code.
        has_features = db.scalar(select(ProjectFeature.id).where(ProjectFeature.repository_id == repo.id).limit(1))
        if has_features:
            try:
                job = enqueue_progress_job(
                    db,
                    settings,
                    repo.id,
                    trigger="scan",
                    changed_files=_changed_since_previous_scan(db, repo.id, int(payload["scan_id"])),
                    created_by="system:post-scan",
                )
                result["progress_job_id"] = job.id
            except queue.JobAlreadyActive:
                pass
    _follow_up(settings, result.get("documentation_job_id"))
    _follow_up(settings, result.get("progress_job_id"))
    return result


def handle_activity(ctx: Any, payload: dict[str, Any], settings: Settings, factory: SessionFactory) -> dict[str, Any]:
    repo_id = int(payload["repository_id"])
    result = sync_activity(repo_id, full=bool(payload.get("full")), settings=settings, session_factory=factory, ctx=ctx)
    follow: int | None = None
    with factory() as db:
        repo = db.get(GitHubRepository, repo_id)
        if repo is not None and repo.tracking_enabled and repo.connection_status == "connected":
            if result.get("head_changed"):
                # The default branch moved since the last scan: rescan (which re-assesses progress).
                try:
                    _, job = enqueue_scan_job(db, settings, repo, "scheduled", "system:activity")
                    follow, result["scan_job_id"] = job.id, job.id
                except (ScanAlreadyActive, queue.JobAlreadyActive):
                    pass
            elif sum((result.get("new") or {}).values()) and db.scalar(
                select(ProjectFeature.id).where(ProjectFeature.repository_id == repo_id).limit(1)
            ):
                # New PRs/issues/CI results can change suggestions without a code change.
                try:
                    job = enqueue_progress_job(db, settings, repo_id, trigger="scheduled", created_by="system:activity")
                    follow, result["progress_job_id"] = job.id, job.id
                except queue.JobAlreadyActive:
                    pass
    _follow_up(settings, follow)
    return result


def handle_progress(ctx: Any, payload: dict[str, Any], settings: Settings, factory: SessionFactory) -> dict[str, Any]:
    return run_progress(
        payload.get("repository_id"),
        feature_ids=payload.get("feature_ids"),
        trigger=str(payload.get("trigger") or "manual"),
        changed_files=payload.get("changed_files"),
        settings=settings,
        session_factory=factory,
        ctx=ctx,
    )


def handle_profile(ctx: Any, payload: dict[str, Any], settings: Settings, factory: SessionFactory) -> dict[str, Any]:
    return sync_profile(settings, factory)


def profile_message(exc: Exception) -> str:
    if isinstance(exc, ProfileUnavailable):
        return str(exc)
    return safe_message(exc)


def _no_record(payload: dict[str, Any], message: str, exc: BaseException | None, factory: SessionFactory) -> None:
    """Activity/progress failures live on the job record itself."""


def fail_scan(payload: dict[str, Any], message: str, exc: BaseException | None, factory: SessionFactory) -> None:
    mark_scan_failed(
        int(payload["scan_id"]),
        message,
        not_found=isinstance(exc, GitHubError) and exc.is_not_found,
        session_factory=factory,
    )


def handle_documentation(
    ctx: Any, payload: dict[str, Any], settings: Settings, factory: SessionFactory
) -> dict[str, Any]:
    return execute_documentation(int(payload["version_id"]), settings=settings, session_factory=factory, ctx=ctx)


def fail_documentation(
    payload: dict[str, Any], message: str, exc: BaseException | None, factory: SessionFactory
) -> None:
    mark_documentation_failed(int(payload["version_id"]), message, session_factory=factory)


@dataclass(frozen=True)
class JobType:
    handler: Callable[[Any, dict[str, Any], Settings, SessionFactory], dict[str, Any]]
    on_failure: Callable[[dict[str, Any], str, BaseException | None, SessionFactory], None]
    message: Callable[[Exception], str]


JOB_TYPES: dict[str, JobType] = {
    "scan": JobType(handle_scan, fail_scan, safe_message),
    "documentation": JobType(handle_documentation, fail_documentation, safe_error),
    "activity": JobType(handle_activity, _no_record, safe_message),
    "progress": JobType(handle_progress, _no_record, safe_message),
    "profile": JobType(handle_profile, _no_record, profile_message),
}


def classify(exc: Exception) -> bool:
    """True when retrying could succeed."""
    if isinstance(exc, JobTimeout):
        return True
    if isinstance(exc, GitHubError):
        return exc.status == 429 or exc.status >= 500 or "rate limit" in exc.message.lower()
    if isinstance(
        exc,
        (
            integrations.IntegrationUnavailable,
            ProfileUnavailable,
            TokenCipherError,
            PermanentJobError,
            versioning.InvalidTransition,
            KeyError,
            ValueError,
        ),
    ):
        return False
    if isinstance(exc, (httpx.TransportError, OperationalError)):
        return True
    return True


# -- reconciliation ------------------------------------------------------------------


def reconcile_orphans(db: Session, settings: Settings) -> int:
    """Scans / documentation versions left queued or running with no active job (e.g. created before
    the job system, or whose job was deleted) are marked failed once they are older than the stale window."""
    active = db.scalars(select(Job).where(Job.status.in_(ACTIVE_JOB_STATUSES))).all()
    scan_ids = {int(str(j.payload.get("scan_id"))) for j in active if j.payload.get("scan_id") is not None}
    version_ids = {int(str(j.payload.get("version_id"))) for j in active if j.payload.get("version_id") is not None}
    cutoff = datetime.now(UTC) - timedelta(seconds=settings.job_stale_seconds)
    count = 0
    for scan in db.scalars(
        select(RepositoryScan).where(
            RepositoryScan.status.in_(("queued", "running")), RepositoryScan.created_at < cutoff
        )
    ):
        if scan.id not in scan_ids:
            mark_scan_failed(scan.id, "Scan interrupted and no job remains to resume it.")
            count += 1
    for v in db.scalars(
        select(DocumentationVersion).where(
            DocumentationVersion.status.in_(("queued", "running")), DocumentationVersion.created_at < cutoff
        )
    ):
        if v.id not in version_ids:
            mark_documentation_failed(v.id, "Generation interrupted and no job remains to resume it.")
            count += 1
    return count
