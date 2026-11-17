"""Repository synchronisation + scan pipeline.

    metadata → languages → branches/tags/releases/contributors → git tree
    → classify every path → fetch small allowlisted files → static analysis
    → persist files, dependencies, languages, metadata, scan record

Safety:
  * Read-only GitHub API calls; repository code is never executed.
  * Sensitive paths (keys, .env, credentials) are recorded as excluded and
    never downloaded. Files above SCAN_MAX_FILE_BYTES are never downloaded.
  * Hard caps on tree entries, fetched files and total fetched bytes.
  * Fetched content is held in memory for analysis only; the sole piece of
    file content persisted is a redacted README excerpt.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_sessionmaker
from app.discovery.classifier import classify
from app.discovery.manifests import parse_manifest
from app.discovery.profile import TreeFile, analyse, select_primary_files, select_source_files
from app.discovery.sensitive import contains_private_key, redact
from app.github.client import GitHubClient, GitHubError
from app.models import (
    GitHubRepository,
    RepositoryBranch,
    RepositoryDependency,
    RepositoryFile,
    RepositoryLanguage,
    RepositoryMetadata,
    RepositoryScan,
)
from app.security.crypto import TokenCipher, get_cipher
from app.services import integrations
from app.services.repositories import apply_remote

log = logging.getLogger("sarvesh_os.sync")
README_EXCERPT_CHARS = 20_000


class _Budget:
    def __init__(self, settings: Settings) -> None:
        self.files_left = settings.scan_max_inspected_files
        self.bytes_left = settings.scan_max_total_bytes
        self.fetched_bytes = 0
        self.limits: set[str] = set()

    def allow(self, size: int) -> bool:
        if self.files_left <= 0:
            self.limits.add("max_inspected_files")
            return False
        if size > self.bytes_left:
            self.limits.add("max_total_bytes")
            return False
        return True

    def spend(self, size: int) -> None:
        self.files_left -= 1
        self.bytes_left -= size
        self.fetched_bytes += size


def _decode(raw: bytes) -> str | None:
    if b"\x00" in raw[:8192]:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1") if len(raw) < 64_000 else None


def _fetch(
    client: GitHubClient,
    full_name: str,
    files: list[TreeFile],
    budget: _Budget,
    contents: dict[str, str],
    warnings: list[str],
    inspected: set[str],
    excluded_late: dict[str, str],
) -> None:
    for f in files:
        path = f.meta.path
        if path in contents or not f.sha or not budget.allow(f.size):
            continue
        try:
            raw = client.get_blob(full_name, f.sha)
        except GitHubError as exc:
            warnings.append(f"{path}: could not fetch ({exc.status})")
            continue
        budget.spend(len(raw))
        text = _decode(raw)
        if text is None:
            continue
        if contains_private_key(text):
            excluded_late[path] = "contains private key material"
            continue
        contents[path] = text
        inspected.add(path)


def _optional(warnings: list[str], label: str, fn: Callable[[], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    try:
        return fn()
    except GitHubError as exc:
        warnings.append(f"{label} unavailable ({exc.status}: {exc.message})")
        return []


class PermanentJobError(Exception):
    """A failure retrying cannot fix (missing records, invalid state)."""


def _stage(ctx: Any, name: str) -> None:
    if ctx is not None:
        ctx.stage(name)


def execute_scan(
    scan_id: int,
    *,
    settings: Settings | None = None,
    cipher: TokenCipher | None = None,
    session_factory: Callable[[], Session] | None = None,
    ctx: Any = None,
) -> dict[str, Any]:
    """Run (or re-run) one scan. Raises on failure: the job runner decides
    whether to retry. Idempotent: persisted results are replaced as a whole."""
    settings = settings or get_settings()
    factory = session_factory or get_sessionmaker()
    db = factory()
    try:
        scan = db.get(RepositoryScan, scan_id)
        if scan is None:
            raise PermanentJobError("The scan record no longer exists.")
        repo = db.get(GitHubRepository, scan.repository_id)
        if repo is None:
            raise PermanentJobError("The repository no longer exists.")
        if scan.status == "succeeded":
            return {"scan_id": scan.id, "repository_id": repo.id, "commit_sha": scan.commit_sha, "already_done": True}
        scan.status, scan.error, scan.finished_at = "running", None, None
        scan.started_at = scan.started_at or datetime.now(UTC)
        repo.sync_status = "running"
        db.commit()
        _execute(db, settings, cipher or get_cipher(), scan, repo, ctx)
        return {
            "scan_id": scan.id,
            "repository_id": repo.id,
            "commit_sha": scan.commit_sha,
            "files_recorded": scan.files_recorded,
            "files_inspected": scan.files_inspected,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def mark_scan_failed(
    scan_id: int, message: str, *, not_found: bool = False, session_factory: Callable[[], Session] | None = None
) -> None:
    """Final failure (after retries): record it on the scan and the repository."""
    factory = session_factory or get_sessionmaker()
    with factory() as db:
        scan = db.get(RepositoryScan, scan_id)
        repo = db.get(GitHubRepository, scan.repository_id) if scan else None
        if scan is None or repo is None:
            return
        finished = datetime.now(UTC)
        scan.status, scan.error, scan.finished_at = "failed", message, finished
        scan.started_at = scan.started_at or finished
        repo.sync_status, repo.last_sync_error, repo.last_synced_at = "failed", message, finished
        if not_found:
            repo.connection_status = "inaccessible"
        db.commit()


def safe_message(exc: Exception) -> str:
    if isinstance(exc, GitHubError):
        return f"GitHub API error {exc.status}: {exc.message}"
    if isinstance(exc, (integrations.IntegrationUnavailable, PermanentJobError)):
        return str(exc)
    return f"Internal error during scan ({type(exc).__name__})."


def _walk_tree(
    client: GitHubClient, full_name: str, root_sha: str, max_requests: int
) -> tuple[list[dict[str, Any]], bool]:
    """Page through a tree GitHub truncated: list each directory, fetching
    subtrees recursively where GitHub allows. Returns (blobs, complete)."""
    blobs: list[dict[str, Any]] = []
    pending: list[tuple[str, str]] = [("", root_sha)]
    requests = 0
    while pending:
        if requests >= max_requests:
            return blobs, False
        prefix, sha = pending.pop()
        recursive = bool(prefix)  # the root is listed flat; subtrees are tried recursively first
        tree = client.get_tree(full_name, sha, recursive=recursive)
        requests += 1
        if recursive and tree.get("truncated"):
            tree = client.get_tree(full_name, sha, recursive=False)
            requests += 1
            recursive = False
        for entry in tree.get("tree", []):
            path = f"{prefix}{entry.get('path')}"
            if entry.get("type") == "blob":
                blobs.append({**entry, "path": path})
            elif entry.get("type") == "tree" and not recursive:
                pending.append((f"{path}/", entry["sha"]))
    return blobs, True


def _execute(
    db: Session,
    settings: Settings,
    cipher: TokenCipher,
    scan: RepositoryScan,
    repo: GitHubRepository,
    ctx: Any = None,
) -> None:
    integration = repo.integration
    warnings: list[str] = []
    _stage(ctx, "metadata")
    with integrations.client_for(db, settings, cipher, integration) as client:
        # Metadata — by numeric ID, so renames/transfers are followed.
        remote = client.get_repository_by_id(repo.github_repo_id)
        apply_remote(repo, remote)
        repo.connection_status = "connected"
        full_name = repo.full_name
        branch = repo.default_branch
        if not branch:
            raise GitHubError(409, "repository has no default branch (empty repository?)")

        languages = client.get_languages(full_name)
        branches = _optional(warnings, "branches", lambda: client.list_branches(full_name, settings.scan_max_branches))
        tags = _optional(warnings, "tags", lambda: client.list_tags(full_name, settings.scan_max_tags))
        releases = _optional(warnings, "releases", lambda: client.list_releases(full_name, settings.scan_max_releases))
        contributors = _optional(
            warnings, "contributors", lambda: client.list_contributors(full_name, settings.scan_max_contributors)
        )

        head = next((b for b in branches if b.get("name") == branch), None)
        head_sha = (head or {}).get("commit", {}).get("sha")
        if not head_sha:
            head_sha = client.get_branch(full_name, branch)["commit"]["sha"]
        _stage(ctx, "tree")
        tree = client.get_tree(full_name, head_sha)

        limits: set[str] = set()
        truncated = bool(tree.get("truncated"))
        if truncated:
            # Large repository: page through subtrees instead of accepting a partial listing.
            raw_blobs, complete = _walk_tree(client, full_name, head_sha, settings.scan_tree_max_requests)
            truncated = not complete
            if truncated:
                limits.add("tree_requests")
                warnings.append("Tree listing stopped at SCAN_TREE_MAX_REQUESTS; file listing is partial.")
        else:
            raw_blobs = [e for e in tree.get("tree", []) if e.get("type") == "blob"]
        blobs = [e for e in raw_blobs if isinstance(e.get("path"), str)]
        total_entries = len(blobs)
        if settings.scan_max_tree_entries and total_entries > settings.scan_max_tree_entries:
            limits.add("max_tree_entries")
            blobs = blobs[: settings.scan_max_tree_entries]
        if ctx is not None:
            ctx.progress(0, total_entries)

        files: list[TreeFile] = []
        for entry in blobs:
            meta = classify(entry["path"])
            size = int(entry.get("size") or 0)
            if (
                not meta.is_excluded
                and size > settings.scan_max_file_bytes
                and meta.category in ("manifest", "ci", "config", "deployment", "api_definition", "source", "readme")
            ):
                limits.add("max_file_bytes")
            files.append(TreeFile(meta, size, entry.get("sha")))

        _stage(ctx, "inspect")
        budget = _Budget(settings)
        contents: dict[str, str] = {}
        inspected: set[str] = set()
        excluded_late: dict[str, str] = {}
        primary = select_primary_files(files, settings.scan_max_file_bytes)
        _fetch(client, full_name, primary, budget, contents, warnings, inspected, excluded_late)

        declared = [
            d for p, t in contents.items() if (r := parse_manifest(p, t)) and not r.error for d in r.dependencies
        ]
        secondary = select_source_files(files, declared, settings.scan_max_file_bytes, settings.scan_max_python_files)
        _fetch(client, full_name, secondary, budget, contents, warnings, inspected, excluded_late)
        limits |= budget.limits

    analysis = analyse(files, contents, languages, head_sha)
    warnings.extend(analysis.warnings)
    _stage(ctx, "persist")

    # ---- persist -----------------------------------------------------------
    db.execute(delete(RepositoryFile).where(RepositoryFile.repository_id == repo.id))
    db.execute(delete(RepositoryDependency).where(RepositoryDependency.repository_id == repo.id))
    db.execute(delete(RepositoryLanguage).where(RepositoryLanguage.repository_id == repo.id))
    db.execute(delete(RepositoryBranch).where(RepositoryBranch.repository_id == repo.id))
    db.flush()

    db.add_all(
        RepositoryFile(
            repository_id=repo.id,
            scan_id=scan.id,
            path=f.meta.path,
            directory=f.meta.directory,
            name=f.meta.name,
            extension=f.meta.extension,
            size_bytes=max(f.size, 0),
            blob_sha=f.sha,
            category="sensitive" if f.meta.path in excluded_late else f.meta.category,
            language=f.meta.language,
            is_excluded=f.meta.is_excluded or f.meta.path in excluded_late,
            exclusion_reason=excluded_late.get(f.meta.path, f.meta.exclusion_reason),
            inspected=f.meta.path in inspected,
        )
        for f in files
    )
    excluded_count = sum(1 for f in files if f.meta.is_excluded or f.meta.path in excluded_late)

    db.add_all(
        RepositoryDependency(
            repository_id=repo.id,
            scan_id=scan.id,
            ecosystem=d.ecosystem,
            name=d.name[:300],
            version_spec=(d.version_spec or None) and d.version_spec[:200],
            manifest_path=d.manifest_path,
            dependency_type=d.dependency_type,
        )
        for d in analysis.dependencies
    )
    total = sum(languages.values()) or 1
    db.add_all(
        RepositoryLanguage(repository_id=repo.id, language=name, bytes=b, percentage=round(100 * b / total, 2))
        for name, b in languages.items()
    )
    db.add_all(
        RepositoryBranch(
            repository_id=repo.id,
            name=b["name"],
            commit_sha=(b.get("commit") or {}).get("sha"),
            is_default=b["name"] == branch,
            is_protected=bool(b.get("protected")),
        )
        for b in branches
        if isinstance(b.get("name"), str)
    )

    record = repo.metadata_record or RepositoryMetadata(repository_id=repo.id)
    if repo.metadata_record is None:
        db.add(record)
    license_info = remote.get("license") or {}
    record.homepage = remote.get("homepage") or None
    record.license_spdx = license_info.get("spdx_id") if isinstance(license_info, dict) else None
    record.size_kb = remote.get("size")
    record.tags = [{"name": t.get("name"), "sha": (t.get("commit") or {}).get("sha")} for t in tags]
    record.releases = [
        {
            "name": r.get("name"),
            "tag": r.get("tag_name"),
            "published_at": r.get("published_at"),
            "prerelease": bool(r.get("prerelease")),
            "draft": bool(r.get("draft")),
            "url": r.get("html_url"),
        }
        for r in releases
    ]
    record.contributors = [
        {"login": c.get("login"), "contributions": c.get("contributions"), "type": c.get("type")}
        for c in contributors
        if c.get("login")
    ]
    readme_path = analysis.profile["documentation"]["readme"]
    record.readme_path = readme_path
    record.readme_excerpt = redact(contents[readme_path][:README_EXCERPT_CHARS]) if readme_path in contents else None
    record.head_commit_sha = head_sha
    record.profile = analysis.profile

    finished = datetime.now(UTC)
    scan.status = "succeeded"
    scan.commit_sha = head_sha
    scan.branch = branch
    scan.files_total = total_entries
    scan.files_recorded = len(files)
    scan.files_inspected = len(inspected)
    scan.files_excluded = excluded_count
    scan.bytes_fetched = budget.fetched_bytes
    scan.tree_truncated = truncated
    scan.limits_hit = sorted(limits)
    scan.warnings = warnings[:100]
    scan.profile = analysis.profile
    scan.finished_at = finished

    repo.sync_status = "succeeded"
    repo.last_sync_error = None
    repo.last_synced_at = finished
    repo.last_successful_sync_at = finished
    db.commit()
    if ctx is not None:
        ctx.progress(len(files), total_entries)
