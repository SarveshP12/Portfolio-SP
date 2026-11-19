"""Engineering activity: private dashboard data, manual sync, and the public aggregate."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.activity.profile import enqueue_profile_job, profile_login
from app.api.serializers import iso
from app.config import Settings, get_settings
from app.db import get_db
from app.jobs.dispatch import dispatch
from app.jobs.handlers import enqueue_activity_job
from app.jobs.queue import JobAlreadyActive
from app.models import (
    ACTIVITY_TYPES,
    ActivitySyncState,
    GitHubActivity,
    GitHubProfileContributions,
    GitHubRepository,
)
from app.security.auth import Principal, current_principal, require_admin

router = APIRouter(tags=["activity"])
public_router = APIRouter(prefix="/public", tags=["public"])

# What counts towards the contribution heatmap.
CONTRIBUTION_TYPES = ("commit", "pull_request", "pull_request_merged", "issue", "release")
PUBLIC_EVENT_TYPES = ("commit", "pull_request_merged", "release")
MAX_RANGE_DAYS = 730


class SyncRequest(BaseModel):
    full: bool = False


def _parse_day(value: str | None, default: date) -> date:
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Dates must be YYYY-MM-DD.") from exc


def _calendar(
    counts: dict[date, int], start: date, end: date, private: dict[date, int] | None = None
) -> dict[str, Any]:
    """GitHub layout: weeks run Sunday → Saturday, oldest first. `count` is the day's total; with `private`
    given, each day also carries the anonymous private share of that total."""
    first = start - timedelta(days=(start.weekday() + 1) % 7)
    last = end + timedelta(days=(5 - end.weekday()) % 7)
    weeks: list[list[dict[str, Any]]] = []
    day = first
    while day <= last:
        week = []
        for _ in range(7):
            in_range = start <= day <= end
            cell: dict[str, Any] = {"date": day.isoformat(), "count": counts.get(day, 0) if in_range else 0}
            if private is not None:
                cell["private"] = private.get(day, 0) if in_range else 0
            week.append(cell)
            day += timedelta(days=1)
        weeks.append(week)
    out: dict[str, Any] = {"weeks": weeks, "total": sum(v for d, v in counts.items() if start <= d <= end)}
    if private is not None:
        out["private"] = sum(v for d, v in private.items() if start <= d <= end)
    return out


def _day(dt: datetime) -> date:
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).astimezone(UTC).date()


def _event_out(a: GitHubActivity, repo_name: str) -> dict[str, Any]:
    return {
        "id": a.id,
        "type": a.activity_type,
        "repository_id": a.repository_id,
        "repository": repo_name,
        "title": a.title,
        "state": a.state,
        "occurred_at": iso(a.occurred_at),
        "url": a.url,
        "commit_sha": a.commit_sha,
        "branch": a.branch,
        "actor": a.actor_login,
        "changed_files": len(a.changed_files or []),
        "source": a.source,
    }


@router.get("/activity/summary")
def activity_summary(
    repository_id: int | None = Query(None),
    start: str | None = Query(None, alias="from"),
    end: str | None = Query(None, alias="to"),
    types: str | None = Query(None, description="comma-separated activity types"),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    end_day = _parse_day(end, today)
    start_day = _parse_day(start, end_day - timedelta(days=364))
    if start_day > end_day or (end_day - start_day).days > MAX_RANGE_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Range must be 0–{MAX_RANGE_DAYS} days.")
    wanted = tuple(t for t in (types or "").split(",") if t) or ACTIVITY_TYPES
    if any(t not in ACTIVITY_TYPES for t in wanted):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Types must be among {', '.join(ACTIVITY_TYPES)}.")
    q = select(GitHubActivity).where(
        GitHubActivity.occurred_at >= datetime.combine(start_day, datetime.min.time(), UTC),
        GitHubActivity.occurred_at < datetime.combine(end_day + timedelta(days=1), datetime.min.time(), UTC),
        GitHubActivity.activity_type.in_(wanted),
    )
    if repository_id is not None:
        q = q.where(GitHubActivity.repository_id == repository_id)
    rows = db.scalars(q.order_by(GitHubActivity.occurred_at.desc())).all()
    repos = {r.id: r for r in db.scalars(select(GitHubRepository))}

    per_day: Counter[date] = Counter()
    by_type: Counter[str] = Counter()
    by_repo: Counter[int] = Counter()
    weekly: dict[str, Counter[str]] = defaultdict(Counter)
    monthly: dict[str, Counter[str]] = defaultdict(Counter)
    for a in rows:
        d = _day(a.occurred_at)
        by_type[a.activity_type] += 1
        by_repo[a.repository_id] += 1
        if a.activity_type in CONTRIBUTION_TYPES:
            per_day[d] += 1
        iso_year, iso_week, _weekday = d.isocalendar()
        weekly[f"{iso_year}-W{iso_week:02d}"][a.activity_type] += 1
        monthly[d.strftime("%Y-%m")][a.activity_type] += 1
    states = {s.repository_id: s for s in db.scalars(select(ActivitySyncState))}
    return {
        "source": "github",
        "range": {"from": start_day.isoformat(), "to": end_day.isoformat()},
        "filters": {"repository_id": repository_id, "types": list(wanted)},
        "calendar": _calendar(per_day, start_day, end_day),
        "totals": {"events": len(rows), "by_type": dict(by_type), "active_days": len(per_day)},
        "weekly": [{"week": k, "counts": dict(v), "total": sum(v.values())} for k, v in sorted(weekly.items())][-26:],
        "monthly": [{"month": k, "counts": dict(v), "total": sum(v.values())} for k, v in sorted(monthly.items())][
            -24:
        ],
        "repositories": [
            {
                "id": rid,
                "name": repos[rid].full_name if rid in repos else str(rid),
                "events": n,
                "last_sync": iso(states[rid].last_incremental_at) if rid in states else None,
                "sync_warnings": states[rid].warnings if rid in states else [],
            }
            for rid, n in by_repo.most_common()
        ],
        "recent": [
            _event_out(a, repos[a.repository_id].full_name if a.repository_id in repos else "?") for a in rows[:60]
        ],
        "sync": [
            {
                "repository_id": s.repository_id,
                "last_incremental_at": iso(s.last_incremental_at),
                "last_full_at": iso(s.last_full_at),
                "last_error": s.last_error,
                "warnings": s.warnings,
            }
            for s in states.values()
        ],
    }


@router.post("/repositories/{repository_id}/activity/sync", status_code=status.HTTP_202_ACCEPTED)
def sync_now(
    repository_id: int,
    body: SyncRequest,
    background: BackgroundTasks,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if db.get(GitHubRepository, repository_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Repository not found.")
    try:
        job = enqueue_activity_job(db, settings, repository_id, full=body.full, created_by=principal.github_login)
    except JobAlreadyActive as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An activity sync for this repository is already active."
        ) from exc
    dispatch(background, settings, job.id)
    return {"job_id": job.id}


@router.get("/activity/profile")
def profile_status(
    _: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Whole-profile contribution snapshot: which login, when it was refreshed, totals and the last error."""
    login = profile_login(db, settings)
    row = db.get(GitHubProfileContributions, login) if login else None
    return {
        "login": login,
        "interval_minutes": settings.github_profile_sync_interval_minutes,
        "fetched_at": iso(row.fetched_at) if row else None,
        "last_attempt_at": iso(row.last_attempt_at) if row else None,
        "last_error": row.last_error if row else None,
        "total_contributions": row.total_contributions if row else 0,
        "private_contributions": row.private_contributions if row else 0,
        "restricted_contributions": row.restricted_contributions if row else 0,
        "split_complete": row.split_complete if row else True,
        "by_type": row.by_type if row else {},
    }


@router.post("/activity/profile/sync", status_code=status.HTTP_202_ACCEPTED)
def profile_sync_now(
    background: BackgroundTasks,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if profile_login(db, settings) is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "No GitHub profile to read: connect GitHub as an admin.")
    try:
        job = enqueue_profile_job(db, settings, created_by=principal.github_login)
    except JobAlreadyActive as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "A profile refresh is already active.") from exc
    dispatch(background, settings, job.id)
    return {"job_id": job.id}


# -- public -------------------------------------------------------------------------------


def _public_repos(db: Session) -> dict[int, GitHubRepository]:
    return {
        r.id: r
        for r in db.scalars(
            select(GitHubRepository).where(
                GitHubRepository.show_on_portfolio.is_(True),
                GitHubRepository.visibility == "public",
                GitHubRepository.is_private.is_(False),
                GitHubRepository.connection_status != "inaccessible",
            )
        )
    }


def _private_contribution_days(db: Session, start_day: date) -> Counter[date]:
    """Per-day contribution counts from private repositories. Only the timestamp column is read, so no
    name, message, link, file or branch of a private repository can reach the response."""
    private_ids = select(GitHubRepository.id).where(
        or_(GitHubRepository.is_private.is_(True), GitHubRepository.visibility != "public"),
        GitHubRepository.tracking_enabled.is_(True),
        GitHubRepository.connection_status != "inaccessible",
    )
    times = db.scalars(
        select(GitHubActivity.occurred_at).where(
            GitHubActivity.repository_id.in_(private_ids),
            GitHubActivity.occurred_at >= datetime.combine(start_day, datetime.min.time(), UTC),
            GitHubActivity.activity_type.in_(CONTRIBUTION_TYPES),
        )
    ).all()
    return Counter(_day(t) for t in times)


ProfileView = tuple[Counter[date], Counter[date] | None, int, int, dict[str, dict[str, int]], datetime]


def _profile_days(db: Session, settings: Settings, start_day: date, today: date) -> ProfileView | None:
    """From the whole-profile snapshot: days, per-day private share (None = not exact), public total, private
    total, by-type counts and refresh time. None when it cannot be shown under the current setting."""
    login = profile_login(db, settings)
    row = db.get(GitHubProfileContributions, login) if login else None
    if row is None or row.fetched_at is None:
        return None

    def window(values: dict[str, int]) -> Counter[date]:
        out: Counter[date] = Counter()
        for key, n in (values or {}).items():
            try:
                d = date.fromisoformat(key)
            except ValueError:
                continue
            if start_day <= d <= today and isinstance(n, int) and n > 0:
                out[d] = n
        return out

    days, private_days = window(row.days), window(row.private_days)
    total = sum(days.values())
    exact = row.split_complete and row.restricted_contributions == 0
    by_type = row.by_type or {}
    if settings.public_include_private_contributions:
        private_total = min(row.private_contributions, total)
        return days, private_days if exact else None, total - private_total, private_total, by_type, row.fetched_at
    if row.private_contributions == 0:
        return days, None, total, 0, by_type, row.fetched_at
    if not exact:
        return None  # private work cannot be separated per day: never publish it mixed in
    public_days: Counter[date] = Counter()
    for d, n in days.items():
        if n - private_days.get(d, 0) > 0:
            public_days[d] = n - private_days.get(d, 0)
    return public_days, None, sum(public_days.values()), 0, by_type, row.fetched_at


def _public_count(by_type: dict[str, dict[str, int]], kind: str) -> int:
    counts = by_type.get(kind) or {}
    return max(0, int(counts.get("total", 0)) - int(counts.get("private", 0)))


MAX_PUBLIC_EVENTS = 7  # recent activity list on the homepage
MAX_PUBLIC_REPOSITORIES = 12  # every portfolio-visible repository, bounded


@public_router.get("/activity")
def public_activity(
    response: Response, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> dict[str, Any]:
    """Real activity of public, portfolio-visible repositories — in the EngineeringActivity shape the homepage
    renders. Issue titles, private repositories and branch details are never included. With
    PUBLIC_INCLUDE_PRIVATE_CONTRIBUTIONS, private activity adds anonymous per-day counts to the heatmap (each
    day's `private` share is reported beside its total) and the contribution total only."""
    repos = _public_repos(db)
    response.headers["Cache-Control"] = "public, max-age=300"
    today = datetime.now(UTC).date()
    start_day = today - timedelta(days=364)
    private_days: Counter[date] = (
        _private_contribution_days(db, start_day) if settings.public_include_private_contributions else Counter()
    )
    private_total = sum(private_days.values())
    profile = _profile_days(db, settings, start_day, today)
    if not repos and not private_total and profile is None:
        return {"source": "none"}
    rows = (
        []
        if not repos
        else db.scalars(
            select(GitHubActivity)
            .where(
                GitHubActivity.repository_id.in_(list(repos)),
                GitHubActivity.occurred_at >= datetime.combine(start_day, datetime.min.time(), UTC),
                GitHubActivity.activity_type.in_(CONTRIBUTION_TYPES),
            )
            .order_by(GitHubActivity.occurred_at.desc())
        ).all()
    )
    if not rows and not private_total and profile is None:
        return {"source": "none"}
    per_day: Counter[date] = Counter(_day(a.occurred_at) for a in rows) + private_days
    public_total = len(rows)
    split: Counter[date] | None = private_days if settings.public_include_private_contributions else None
    by_type: dict[str, dict[str, int]] = {}
    profile_fetched: datetime | None = None
    if profile is not None:  # the whole GitHub profile, not only imported repositories
        per_day, split, public_total, private_total, by_type, profile_fetched = profile
    prs = len({(a.repository_id, a.external_id) for a in rows if a.activity_type == "pull_request"})
    issues = sum(1 for a in rows if a.activity_type == "issue")
    if by_type:
        prs, issues = _public_count(by_type, "pullRequests"), _public_count(by_type, "issues")
    events = []
    type_map = {"commit": "commit", "pull_request_merged": "pull-request", "release": "release"}
    for a in rows:
        if a.activity_type not in PUBLIC_EVENT_TYPES:
            continue
        events.append(
            {
                "id": f"gh-{a.id}",
                "type": type_map[a.activity_type],
                "repository": repos[a.repository_id].name,
                "description": a.title or a.activity_type.replace("_", " "),
                "date": _day(a.occurred_at).isoformat(),
                "href": a.url,
            }
        )
        if len(events) >= MAX_PUBLIC_EVENTS:
            break
    return {
        "source": "github",
        "calendar": _calendar(per_day, start_day, today, split),
        "stats": [
            {
                "id": "contributions",
                "label": "Contributions",
                "value": public_total + private_total,
                "caption": f"{public_total:,} public · {private_total:,} private"
                if private_total
                else "last 12 months",
            },
            {
                "id": "repositories",
                "label": "Active repositories",
                "value": len({a.repository_id for a in rows}),
                "caption": "public, last 12 months",
            },
            {"id": "pullRequests", "label": "Pull requests", "value": prs, "caption": "public, last 12 months"},
            {"id": "issues", "label": "Issues", "value": issues, "caption": "public, last 12 months"},
            {
                "id": "stars",
                "label": "Stars",
                "value": sum(r.stargazers_count for r in repos.values()),
                "caption": "across shown repositories",
            },
        ],
        "events": events,
        "repositories": [
            {
                "name": r.name,
                "description": r.description or "",
                "language": r.primary_language,
                "stars": r.stargazers_count,
                # Date-only, like every other date in the EngineeringActivity shape.
                "updatedAt": _day(r.pushed_at).isoformat() if r.pushed_at else None,
                "url": r.html_url,
            }
            for r in sorted(
                repos.values(), key=lambda r: r.pushed_at or datetime.min.replace(tzinfo=UTC), reverse=True
            )[:MAX_PUBLIC_REPOSITORIES]
        ],
        "public_contributions": public_total,
        "private_contributions": private_total,
        "contributions_source": "profile" if profile is not None else "repositories",
        "profile_fetched_at": iso(profile_fetched) if profile_fetched else None,
        "generated_at": iso(datetime.now(UTC)),
    }
