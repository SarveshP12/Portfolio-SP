"""Sign-in with GitHub (which is also how GitHub is connected), session, disconnect."""

from __future__ import annotations

import contextlib
import hmac
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.api.serializers import integration_out
from app.config import Settings, get_settings
from app.db import get_db
from app.github import oauth
from app.github.client import GitHubClient, GitHubError
from app.security.auth import (
    OAUTH_STATE_COOKIE,
    SESSION_COOKIE,
    Principal,
    create_session,
    current_principal,
    require_admin,
    revoke_session,
    revoke_user_sessions,
    role_for,
)
from app.security.crypto import TokenCipherError, get_cipher, new_token
from app.services import integrations

router = APIRouter(prefix="/auth", tags=["auth"])
integration_router = APIRouter(prefix="/integrations/github", tags=["integration"])
log = logging.getLogger("sarvesh_os.auth")


def _admin_redirect(settings: Settings, error: str | None = None) -> RedirectResponse:
    target = f"{settings.app_url.rstrip('/')}/admin"
    if error:
        target += f"?error={error}"
    resp = RedirectResponse(target, status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
    return resp


@router.get("/github/login")
def github_login(settings: Settings = Depends(get_settings)) -> RedirectResponse:
    if not settings.github_configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "GitHub OAuth is not configured on the server.")
    state, verifier = new_token(24), new_token(48)
    resp = RedirectResponse(oauth.authorize_url(settings, state, verifier), status_code=status.HTTP_302_FOUND)
    resp.set_cookie(
        OAUTH_STATE_COOKIE,
        f"{state}.{verifier}",
        max_age=600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return resp


@router.get("/github/callback")
def github_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    if error:
        return _admin_redirect(settings, "github_denied")
    cookie = request.cookies.get(OAUTH_STATE_COOKIE, "")
    expected_state, _, verifier = cookie.partition(".")
    if not code or not state or not expected_state or not hmac.compare_digest(state, expected_state):
        return _admin_redirect(settings, "invalid_state")

    try:
        tokens = oauth.exchange_code(settings, code, verifier)
        with GitHubClient(tokens.access_token, settings.github_api_url) as gh:
            user = gh.get_authenticated_user()
    except GitHubError as exc:
        log.warning("OAuth exchange failed: %s", exc.status)
        return _admin_redirect(settings, "exchange_failed")

    user_id, login = int(user["id"]), str(user.get("login", ""))
    role = role_for(settings, user_id)
    if role is None:
        # Not on the allowlist: do not keep the token, and revoke the grant.
        with contextlib.suppress(Exception):  # best effort
            oauth.revoke_grant(settings, tokens.access_token)
        return _admin_redirect(settings, "not_authorised")

    if role == "admin":
        try:
            integrations.store_tokens(db, get_cipher(), user_id, login, tokens)
        except TokenCipherError:
            return _admin_redirect(settings, "encryption_not_configured")
    session_token = create_session(db, settings, user_id, login, role)
    resp = _admin_redirect(settings)
    resp.set_cookie(
        SESSION_COOKIE,
        session_token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return resp


@router.get("/me")
def me(principal: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict:
    integration = integrations.get_integration(db, principal.github_user_id)
    return {
        "user": {"github_user_id": principal.github_user_id, "github_login": principal.github_login},
        "role": principal.role,
        "integration": integration_out(integration),
    }


@router.post("/logout")
def logout(principal: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> JSONResponse:
    revoke_session(db, principal.session_id)
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


@integration_router.get("")
def integration_status(principal: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict:
    return {"integration": integration_out(integrations.get_integration(db, principal.github_user_id))}


@integration_router.post("/disconnect")
def disconnect(
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    integration = integrations.get_integration(db, principal.github_user_id)
    if integration is None or integration.status == "disconnected":
        raise HTTPException(status.HTTP_409_CONFLICT, "GitHub is not connected.")
    try:
        cipher = get_cipher()
    except TokenCipherError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    revoked = integrations.disconnect(db, settings, cipher, integration)
    # Signing in is how GitHub is connected, so disconnecting also signs out.
    revoke_user_sessions(db, principal.github_user_id)
    resp = JSONResponse({"ok": True, "revoked_on_github": revoked})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp
