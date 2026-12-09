"""Whole-profile GitHub contribution calendar.

The repository-level activity sync only sees repositories imported into SARVESH PATIL. This module reads
the same calendar GitHub shows on the profile page, through the official GraphQL API
(`user.contributionsCollection`), and stores a snapshot per login in `github_profile_contributions`.

Privacy: the query asks for counts, dates and an `isPrivate` flag only. Repository names, messages,
links and files are never requested, so they cannot be stored or published.

Private share: GitHub reports private work in two ways. Contributions in private repositories the token
can see come per repository (with dates); contributions it cannot see come as one undated number
(`restrictedContributionsCount`). Dated private contributions are counted per day; when GitHub truncates
a private repository's list (over PER_REPO_LIMIT active days), `split_complete` is recorded as False so
the per-day split is never presented as exact.
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.github.client import GitHubClient
from app.jobs import queue
from app.models import GitHubIntegration, GitHubProfileContributions, Job
from app.security.crypto import get_cipher
from app.services import integrations

log = logging.getLogger("sarvesh_os.profile")

SessionFactory = Callable[[], Session]
LOGIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38})$")
WINDOW_DAYS = 365  # GitHub caps contributionsCollection at one year
PER_REPO_LIMIT = 100  # GraphQL page size for each repository's contribution list
MAX_REPOSITORIES = 100  # GraphQL maximum for *ContributionsByRepository

# Contribution kinds that GitHub lists per repository, with the field holding the count of each node.
_KINDS = {
    "commits": ("commitContributionsByRepository", "totalCommitContributions", "commitCount"),
    "issues": ("issueContributionsByRepository", "totalIssueContributions", None),
    "pullRequests": ("pullRequestContributionsByRepository", "totalPullRequestContributions", None),
    "reviews": ("pullRequestReviewContributionsByRepository", "totalPullRequestReviewContributions", None),
}


def _by_repository(field: str, count_field: str | None) -> str:
    node = f"occurredAt {count_field}" if count_field else "occurredAt"
    return (
        f"{field}(maxRepositories: {MAX_REPOSITORIES}) {{ repository {{ isPrivate }} "
        f"contributions(first: {PER_REPO_LIMIT}) {{ totalCount pageInfo {{ hasNextPage }} nodes {{ {node} }} }} }}"
    )


QUERY = (
    "query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) { "
    "contributionsCollection(from: $from, to: $to) { "
    "contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } "
    "restrictedContributionsCount totalRepositoryContributions "
    + " ".join(total for _, total, _ in _KINDS.values())
    + " "
    + " ".join(_by_repository(field, count) for field, _, count in _KINDS.values())
    + " } } }"
)


class ProfileUnavailable(Exception):
    """No profile login or no usable admin credentials."""


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _day(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return (
            datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC).date()
            if "T" in value
            else date.fromisoformat(value)
        )
    except ValueError:
        return None


def parse_collection(collection: dict[str, Any]) -> dict[str, Any]:
    """Turn a contributionsCollection into stored numbers. Pure function; unit-tested directly."""
    days: dict[str, int] = {}
    for week in (collection.get("contributionCalendar") or {}).get("weeks") or []:
        for d in week.get("contributionDays") or []:
            day = _day(d.get("date"))
            if day is not None:
                days[day.isoformat()] = _int(d.get("contributionCount"))
    total = sum(days.values())

    restricted = _int(collection.get("restrictedContributionsCount"))
    private_days: Counter[str] = Counter()
    split_complete = True
    by_type: dict[str, dict[str, int]] = {}
    for kind, (field, total_field, count_field) in _KINDS.items():
        private = 0
        for entry in collection.get(field) or []:
            if not (entry.get("repository") or {}).get("isPrivate"):
                continue
            contributions = entry.get("contributions") or {}
            nodes = contributions.get("nodes") or []
            dated = 0
            for node in nodes:
                n = _int(node.get(count_field)) if count_field else 1
                day = _day(node.get("occurredAt"))
                if day is not None and n:
                    private_days[day.isoformat()] += n
                dated += n
            if (contributions.get("pageInfo") or {}).get("hasNextPage"):
                split_complete = False
            # Non-commit kinds: totalCount is exact even when the node list was truncated.
            private += dated if count_field else max(dated, _int(contributions.get("totalCount")))
        by_type[kind] = {"total": _int(collection.get(total_field)), "private": private}
    if len(collection.get(_KINDS["commits"][0]) or []) >= MAX_REPOSITORIES:
        split_complete = False  # more repositories than GitHub lists
    by_type["repositories"] = {"total": _int(collection.get("totalRepositoryContributions")), "private": 0}

    # A private day share can never exceed that day's total (time-zone edges, truncated lists).
    clamped = {d: min(n, days.get(d, 0)) for d, n in private_days.items() if days.get(d, 0)}
    dated_private = sum(clamped.values())
    private_total = min(total, dated_private + restricted)
    return {
        "days": days,
        "private_days": clamped,
        "total": total,
        "private": private_total,
        "restricted": min(restricted, private_total),
        "split_complete": split_complete,
        "by_type": by_type,
    }


def _admin_integration(db: Session, settings: Settings) -> GitHubIntegration | None:
    candidates = db.scalars(
        select(GitHubIntegration)
        .where(
            GitHubIntegration.status == "active",
            GitHubIntegration.github_user_id.in_(settings.admin_github_user_ids or [-1]),
        )
        .order_by(GitHubIntegration.id)
    ).all()
    wanted = settings.github_profile_login.strip().lower()
    for integration in candidates:
        if not wanted or integration.github_login.lower() == wanted:
            return integration
    return candidates[0] if candidates else None


def profile_login(db: Session, settings: Settings) -> str | None:
    login = settings.github_profile_login.strip().lower()
    if not login:
        integration = _admin_integration(db, settings)
        login = integration.github_login.lower() if integration else ""
    return login if LOGIN_RE.match(login) else None


def sync_profile(settings: Settings, factory: SessionFactory, now: datetime | None = None) -> dict[str, Any]:
    """Fetch the profile calendar and store it. Idempotent: a re-run replaces the snapshot."""
    now = now or datetime.now(UTC)
    to_day = now.date()
    from_day = to_day - timedelta(days=WINDOW_DAYS - 1)
    with factory() as db:
        login = profile_login(db, settings)
        integration = _admin_integration(db, settings)
        if login is None or integration is None:
            raise ProfileUnavailable(
                "No GitHub profile to read: connect GitHub as an admin or set GITHUB_PROFILE_LOGIN."
            )
        row = db.get(GitHubProfileContributions, login) or GitHubProfileContributions(login=login)
        row.last_attempt_at = now
        db.add(row)
        db.commit()
        try:
            client: GitHubClient = integrations.client_for(db, settings, get_cipher(), integration)
            with client:
                data = client.graphql(
                    QUERY,
                    {
                        "login": login,
                        "from": datetime.combine(from_day, time.min, UTC).isoformat(),
                        "to": now.isoformat(),
                    },
                )
            user = data.get("user")
            if not isinstance(user, dict):
                raise ProfileUnavailable(f"GitHub user {login!r} was not found.")
            parsed = parse_collection(user.get("contributionsCollection") or {})
        except Exception as exc:
            row.last_error = str(exc)[:500]
            db.commit()
            raise
        row.days = parsed["days"]
        row.private_days = parsed["private_days"]
        row.total_contributions = parsed["total"]
        row.private_contributions = parsed["private"]
        row.restricted_contributions = parsed["restricted"]
        row.split_complete = parsed["split_complete"]
        row.by_type = parsed["by_type"]
        row.window_start, row.window_end = from_day, to_day
        row.fetched_at = now
        row.last_error = None
        db.commit()
    log.info(
        "profile contributions refreshed", extra={"status": f"{parsed['total']} total, {parsed['private']} private"}
    )
    return {
        "login": login,
        "total": parsed["total"],
        "private": parsed["private"],
        "split_complete": parsed["split_complete"],
    }


def enqueue_profile_job(db: Session, settings: Settings, *, created_by: str | None) -> Job:
    return queue.enqueue(
        db,
        settings,
        "profile",
        repository_id=None,
        payload={},
        idempotency_key="profile",
        created_by=created_by,
        priority=160,
    )


def _aware(dt: datetime | None) -> datetime | None:
    return dt.replace(tzinfo=UTC) if dt is not None and dt.tzinfo is None else dt


def schedule_profile(db: Session, settings: Settings, now: datetime | None = None) -> int | None:
    """Queue a refresh when the last attempt is older than GITHUB_PROFILE_SYNC_INTERVAL_MINUTES.
    Uses the last *attempt*, so a failing profile is retried on the interval, not in a tight loop."""
    if settings.github_profile_sync_interval_minutes <= 0:
        return None
    now = now or datetime.now(UTC)
    login = profile_login(db, settings)
    if login is None or _admin_integration(db, settings) is None:
        return None
    row = db.get(GitHubProfileContributions, login)
    last = _aware(row.last_attempt_at) if row else None
    if last is not None and now - last < timedelta(minutes=settings.github_profile_sync_interval_minutes):
        return None
    try:
        return enqueue_profile_job(db, settings, created_by="system:scheduler").id
    except queue.JobAlreadyActive:
        return None
