"""Admin sessions and role-based access control.

Identity comes from GitHub OAuth. Roles come from allowlists of numeric
GitHub user IDs in the environment:
  admin  — may connect GitHub, import, sync, change tracking, disconnect.
  viewer — read-only access to the admin console.
Anyone else is refused at sign-in and never gets a session.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import AdminSession
from app.security.crypto import new_token, sha256_hex

SESSION_COOKIE = "sos_session"
OAUTH_STATE_COOKIE = "sos_oauth_state"
CSRF_HEADER = "x-sos-csrf"

Role = Literal["admin", "viewer"]


@dataclass(frozen=True)
class Principal:
    session_id: int
    github_user_id: int
    github_login: str
    role: Role


def role_for(settings: Settings, github_user_id: int) -> Role | None:
    if github_user_id in settings.admin_github_user_ids:
        return "admin"
    if github_user_id in settings.viewer_github_user_ids:
        return "viewer"
    return None


def create_session(db: Session, settings: Settings, github_user_id: int, login: str, role: Role) -> str:
    token = new_token()
    db.add(
        AdminSession(
            token_hash=sha256_hex(token),
            github_user_id=github_user_id,
            github_login=login,
            role=role,
            expires_at=datetime.now(UTC) + timedelta(hours=settings.session_ttl_hours),
        )
    )
    db.commit()
    return token


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def resolve_session(db: Session, token: str | None) -> Principal | None:
    if not token or len(token) > 200:
        return None
    row = db.scalar(select(AdminSession).where(AdminSession.token_hash == sha256_hex(token)))
    if row is None or row.revoked_at is not None or _aware(row.expires_at) <= datetime.now(UTC):
        return None
    settings = get_settings()
    # Re-check the allowlist on every request so removing an ID takes effect immediately.
    current = role_for(settings, row.github_user_id)
    if current is None:
        return None
    return Principal(row.id, row.github_user_id, row.github_login, current)


def revoke_session(db: Session, session_id: int) -> None:
    row = db.get(AdminSession, session_id)
    if row and row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        db.commit()


def revoke_user_sessions(db: Session, github_user_id: int) -> None:
    now = datetime.now(UTC)
    for row in db.scalars(
        select(AdminSession).where(AdminSession.github_user_id == github_user_id, AdminSession.revoked_at.is_(None))
    ):
        row.revoked_at = now
    db.commit()


def _check_csrf(request: Request, settings: Settings) -> None:
    """State-changing requests need a custom header (forces a CORS preflight,
    which this API never grants) and, when present, a same-origin Origin."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.headers.get(CSRF_HEADER) != "1":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing CSRF header.")
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != settings.app_origin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cross-origin request refused.")


def current_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    settings = get_settings()
    principal = resolve_session(db, request.cookies.get(SESSION_COOKIE))
    if principal is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in required.")
    _check_csrf(request, settings)
    return principal


def require_admin(principal: Principal = Depends(current_principal)) -> Principal:
    if principal.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin role required.")
    return principal
