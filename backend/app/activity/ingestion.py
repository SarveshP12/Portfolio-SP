"""GitHub activity ingestion.

Sources:
  * API sync (incremental via per-type cursors; full sync re-reads a window)
      commits on the default branch (+ changed files for new commits),
      pull requests (+ merges), issues, releases, workflow runs, branch heads
  * push webhooks: commits (with added/modified/removed paths) and the branch
    update are recorded immediately from the payload, no API call needed

Every row carries the repository ID, a timestamp and — where one exists — a
commit SHA. Upserts are keyed by (repository, type, external id), so
re-ingesting the same activity is idempotent. Titles/messages pass through the
secret redactor. Nothing here is exposed publicly without aggregation (see
app/api/activity.py).
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_sessionmaker
from app.discovery.sensitive import redact
from app.github.client import GitHubClient, GitHubError
from app.models import ActivitySyncState, GitHubActivity, GitHubRepository, RepositoryBranch
from app.security.crypto import get_cipher
from app.services import integrations

log = logging.getLogger("sarvesh_os.activity")
MAX_CHANGED_FILES = 300
CURSOR_OVERLAP = timedelta(minutes=10)  # re-read a little to tolerate clock skew / late indexing


def parse_ts(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _title(text: Any, limit: int = 300) -> str | None:
    if not isinstance(text, str) or not text.strip():
        return None
    return redact(text.strip().splitlines()[0])[:limit]


def upsert_activity(
    db: Session, repository_id: int, activity_type: str, external_id: str, occurred_at: datetime, **fields: Any
) -> bool:
    """Insert or refresh one activity row. Returns True when it was new."""
    row = db.scalar(
        select(GitHubActivity).where(
            GitHubActivity.repository_id == repository_id,
            GitHubActivity.activity_type == activity_type,
            GitHubActivity.external_id == external_id,
        )
    )
    is_new = row is None
    if row is None:
        row = GitHubActivity(
            repository_id=repository_id,
            activity_type=activity_type,
            external_id=external_id[:200],
            occurred_at=occurred_at,
        )
        db.add(row)
    row.occurred_at = occurred_at
    for k, v in fields.items():
        if v is not None or k in ("state",):
            setattr(row, k, v)
    return is_new


def _state(db: Session, repo_id: int) -> ActivitySyncState:
    state = db.get(ActivitySyncState, repo_id)
    if state is None:
        state = ActivitySyncState(repository_id=repo_id, cursors={})
        db.add(state)
        db.flush()
    return state


def ingest_push_payload(db: Session, repo: GitHubRepository, payload: dict[str, Any]) -> list[str]:
    """Record commits and the branch update from a push webhook. Returns changed file paths."""
    ref = str(payload.get("ref") or "")
    branch = ref.removeprefix("refs/heads/") if ref.startswith("refs/heads/") else None
    changed: list[str] = []
    for c in payload.get("commits") or []:
        if not isinstance(c, dict) or not c.get("id"):
            continue
        files = [*(c.get("added") or []), *(c.get("modified") or []), *(c.get("removed") or [])]
        files = [f for f in files if isinstance(f, str)][:MAX_CHANGED_FILES]
        changed += files
        author = c.get("author") or {}
        upsert_activity(
            db,
            repo.id,
            "commit",
            str(c["id"]),
            parse_ts(c.get("timestamp")) or datetime.now(UTC),
            actor_login=author.get("username"),
            title=_title(c.get("message")),
            url=c.get("url"),
            commit_sha=str(c["id"])[:64],
            branch=branch,
            changed_files=files,
            source="webhook",
            data={
                "added": len(c.get("added") or []),
                "modified": len(c.get("modified") or []),
                "removed": len(c.get("removed") or []),
            },
        )
    after = str(payload.get("after") or "")
    if branch and after and set(after) != {"0"}:
        pusher = (payload.get("pusher") or {}).get("name")
        head = payload.get("head_commit") or {}
        upsert_activity(
            db,
            repo.id,
            "branch_update",
            f"{branch}:{after}",
            parse_ts(head.get("timestamp")) or datetime.now(UTC),
            actor_login=(payload.get("sender") or {}).get("login") or pusher,
            title=f"Push to {branch}",
            commit_sha=after[:64],
            branch=branch,
            state="forced" if payload.get("forced") else "pushed",
            url=payload.get("compare"),
            source="webhook",
            data={"before": payload.get("before"), "commits": len(payload.get("commits") or [])},
        )
    db.commit()
    return list(dict.fromkeys(changed))


def sync_activity(
    repository_id: int,
    *,
    full: bool = False,
    settings: Settings | None = None,
    session_factory: Callable[[], Session] | None = None,
    ctx: Any = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    db = (session_factory or get_sessionmaker())()
    try:
        repo = db.get(GitHubRepository, repository_id)
        if repo is None:
            raise integrations.IntegrationUnavailable("Repository no longer exists.")
        state = _state(db, repo.id)
        db.commit()
        with integrations.client_for(db, settings, get_cipher(), repo.integration) as client:
            result = _sync(db, settings, client, repo, state, full, ctx)
        state.last_error = None
        db.commit()
        return result
    except Exception as exc:
        db.rollback()
        st = db.get(ActivitySyncState, repository_id)
        if st is not None:
            st.last_error = f"{type(exc).__name__}: {getattr(exc, 'message', '')}"[:300]
            db.commit()
        raise
    finally:
        db.close()


def _sync(
    db: Session,
    settings: Settings,
    client: GitHubClient,
    repo: GitHubRepository,
    state: ActivitySyncState,
    full: bool,
    ctx: Any,
) -> dict[str, Any]:
    now = datetime.now(UTC)
    window_start = now - timedelta(days=settings.activity_full_sync_days)
    cursors = dict(state.cursors or {})

    def since(kind: str) -> datetime:
        if full or kind not in cursors:
            return window_start
        return max(window_start, (parse_ts(cursors[kind]) or window_start) - CURSOR_OVERLAP)

    counts: Counter[str] = Counter()
    warnings: list[str] = []
    latest: dict[str, datetime] = {}
    full_name, branch, cap = repo.full_name, repo.default_branch, settings.activity_max_items

    def note_latest(kind: str, ts: datetime | None) -> None:
        if ts and (kind not in latest or ts > latest[kind]):
            latest[kind] = ts

    def step(name: str) -> None:
        if ctx is not None:
            ctx.stage(f"activity: {name}")

    # Commits (+ changed files for commits not seen before).
    step("commits")
    details_left = settings.activity_commit_detail_max
    try:
        for c in client.list_commits(full_name, branch, _iso(since("commits")), cap):
            sha = c.get("sha")
            meta = c.get("commit") or {}
            ts = parse_ts((meta.get("author") or {}).get("date")) or parse_ts((meta.get("committer") or {}).get("date"))
            if not sha or ts is None:
                continue
            existing = db.scalar(
                select(GitHubActivity).where(
                    GitHubActivity.repository_id == repo.id,
                    GitHubActivity.activity_type == "commit",
                    GitHubActivity.external_id == sha,
                )
            )
            files: list[str] | None = None
            additions = deletions = None
            if (existing is None or not existing.changed_files) and details_left > 0:
                details_left -= 1
                try:
                    detail = client.get_commit(full_name, sha)
                    files = [f.get("filename") for f in detail.get("files") or [] if f.get("filename")][
                        :MAX_CHANGED_FILES
                    ]
                    stats = detail.get("stats") or {}
                    additions, deletions = stats.get("additions"), stats.get("deletions")
                except GitHubError as exc:
                    warnings.append(f"commit {sha[:7]} details unavailable ({exc.status})")
            counts["commit"] += upsert_activity(
                db,
                repo.id,
                "commit",
                sha,
                ts,
                actor_login=(c.get("author") or {}).get("login"),
                title=_title(meta.get("message")),
                url=c.get("html_url"),
                commit_sha=sha,
                branch=branch,
                changed_files=files,
                additions=additions,
                deletions=deletions,
                source="api",
                data={"parents": len(c.get("parents") or [])},
            )
            note_latest("commits", ts)
        db.commit()
    except GitHubError as exc:
        warnings.append(f"commits unavailable ({exc.status}: {exc.message})")
        if exc.is_auth_error:
            raise

    # Pull requests (and merges).
    step("pull requests")
    try:
        for pr in client.list_pulls_updated_since(full_name, _iso(since("pulls")), cap):
            number = str(pr.get("number"))
            created = parse_ts(pr.get("created_at"))
            if created is None:
                continue
            merged_at = parse_ts(pr.get("merged_at"))
            pr_state = "merged" if merged_at else str(pr.get("state"))
            common = {
                "actor_login": (pr.get("user") or {}).get("login"),
                "title": _title(pr.get("title")),
                "url": pr.get("html_url"),
                "branch": (pr.get("base") or {}).get("ref"),
                "source": "api",
            }
            data = {
                "number": pr.get("number"),
                "draft": bool(pr.get("draft")),
                "head": (pr.get("head") or {}).get("ref"),
                "updated_at": pr.get("updated_at"),
                "closed_at": pr.get("closed_at"),
            }
            counts["pull_request"] += upsert_activity(
                db,
                repo.id,
                "pull_request",
                number,
                created,
                state=pr_state,
                commit_sha=(pr.get("head") or {}).get("sha"),
                data=data,
                **common,
            )
            if merged_at:
                counts["pull_request_merged"] += upsert_activity(
                    db,
                    repo.id,
                    "pull_request_merged",
                    number,
                    merged_at,
                    state="merged",
                    commit_sha=pr.get("merge_commit_sha"),
                    data=data,
                    **common,
                )
            note_latest("pulls", parse_ts(pr.get("updated_at")))
        db.commit()
    except GitHubError as exc:
        warnings.append(f"pull requests unavailable ({exc.status}: {exc.message})")

    # Issues (stored for the private console; never shown publicly by title).
    step("issues")
    try:
        for issue in client.list_issues_since(full_name, _iso(since("issues")), cap):
            created = parse_ts(issue.get("created_at"))
            if created is None:
                continue
            counts["issue"] += upsert_activity(
                db,
                repo.id,
                "issue",
                str(issue.get("number")),
                created,
                actor_login=(issue.get("user") or {}).get("login"),
                title=_title(issue.get("title")),
                url=issue.get("html_url"),
                state=str(issue.get("state")),
                source="api",
                data={
                    "number": issue.get("number"),
                    "labels": [lbl.get("name") for lbl in issue.get("labels") or [] if isinstance(lbl, dict)][:20],
                    "closed_at": issue.get("closed_at"),
                    "updated_at": issue.get("updated_at"),
                },
            )
            note_latest("issues", parse_ts(issue.get("updated_at")))
        db.commit()
    except GitHubError as exc:
        warnings.append(f"issues unavailable ({exc.status}: {exc.message})")

    # Releases.
    step("releases")
    try:
        for rel in client.list_releases(full_name, settings.scan_max_releases):
            published = parse_ts(rel.get("published_at")) or parse_ts(rel.get("created_at"))
            if published is None or rel.get("draft"):
                continue
            counts["release"] += upsert_activity(
                db,
                repo.id,
                "release",
                str(rel.get("id")),
                published,
                actor_login=(rel.get("author") or {}).get("login"),
                title=_title(rel.get("name") or rel.get("tag_name")),
                url=rel.get("html_url"),
                state="prerelease" if rel.get("prerelease") else "published",
                source="api",
                data={"tag": rel.get("tag_name"), "target": rel.get("target_commitish")},
            )
        db.commit()
    except GitHubError as exc:
        warnings.append(f"releases unavailable ({exc.status}: {exc.message})")

    # Workflow runs (CI/CD results). GitHub Apps need the "Actions: read" permission.
    step("workflow runs")
    try:
        for run in client.list_workflow_runs(full_name, since("workflows").date().isoformat(), cap):
            created = parse_ts(run.get("created_at"))
            if created is None:
                continue
            counts["workflow_run"] += upsert_activity(
                db,
                repo.id,
                "workflow_run",
                str(run.get("id")),
                created,
                actor_login=(run.get("actor") or {}).get("login"),
                title=_title(run.get("name")),
                url=run.get("html_url"),
                commit_sha=run.get("head_sha"),
                branch=run.get("head_branch"),
                state=run.get("conclusion") or run.get("status"),
                source="api",
                data={
                    "event": run.get("event"),
                    "status": run.get("status"),
                    "conclusion": run.get("conclusion"),
                    "run_attempt": run.get("run_attempt"),
                    "workflow_id": run.get("workflow_id"),
                    "updated_at": run.get("updated_at"),
                },
            )
            note_latest("workflows", created)
        db.commit()
    except GitHubError as exc:
        warnings.append(f"workflow runs unavailable ({exc.status}: {exc.message})")

    # Branch heads: record moves since the last observation.
    step("branches")
    head_sha = None
    try:
        known = dict(cursors.get("branch_heads") or {})
        if not known:
            known = {
                b.name: b.commit_sha
                for b in db.scalars(select(RepositoryBranch).where(RepositoryBranch.repository_id == repo.id))
            }
        heads = {}
        for b in client.list_branches(full_name, settings.scan_max_branches):
            name, sha = b.get("name"), (b.get("commit") or {}).get("sha")
            if not name or not sha:
                continue
            heads[name] = sha
            if name == branch:
                head_sha = sha
            if known.get(name) and known[name] != sha:
                counts["branch_update"] += upsert_activity(
                    db,
                    repo.id,
                    "branch_update",
                    f"{name}:{sha}",
                    now,
                    title=f"{name} moved to {sha[:7]}",
                    commit_sha=sha,
                    branch=name,
                    state="moved",
                    source="api",
                    data={"previous": known[name]},
                )
        cursors["branch_heads"] = heads
        db.commit()
    except GitHubError as exc:
        warnings.append(f"branches unavailable ({exc.status}: {exc.message})")

    for kind, ts in latest.items():
        cursors[kind] = _iso(ts)
    state.cursors = cursors
    state.warnings = warnings[:50]
    if full:
        state.last_full_at = now
    state.last_incremental_at = now
    scanned = repo.metadata_record.head_commit_sha if repo.metadata_record else None
    head_changed = bool(head_sha) and head_sha != scanned
    state.last_head_sha = head_sha
    db.commit()
    return {
        "repository_id": repo.id,
        "full": full,
        "new": dict(counts),
        "warnings": warnings,
        "head_sha": head_sha,
        "head_changed": head_changed,
    }
