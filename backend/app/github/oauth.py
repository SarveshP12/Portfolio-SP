"""GitHub OAuth web flow (works for GitHub Apps and classic OAuth Apps).

GitHub App (recommended): permissions are fine-grained and read-only
(Metadata: read, Contents: read); the user chooses which repositories the app
is installed on. User tokens expire after 8 h and are refreshed here.
OAuth App: scopes come from GITHUB_OAUTH_SCOPES (empty = public data only).
"""

from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from app.config import Settings
from app.github.client import GitHubError, build_http_client


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    refresh_token: str | None
    expires_at: datetime | None
    refresh_token_expires_at: datetime | None
    scopes: str | None


def pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def authorize_url(settings: Settings, state: str, verifier: str) -> str:
    params = {
        "client_id": settings.github_client_id,
        "redirect_uri": settings.oauth_callback_url,
        "state": state,
        "allow_signup": "false",
        "code_challenge": pkce_challenge(verifier),
        "code_challenge_method": "S256",
    }
    if settings.github_oauth_scopes.strip():
        params["scope"] = settings.github_oauth_scopes.strip()
    return f"{settings.github_web_url.rstrip('/')}/login/oauth/authorize?{urlencode(params)}"


def _token_set(payload: dict[str, Any]) -> TokenSet:
    if "error" in payload or not payload.get("access_token"):
        # error_description is GitHub's text; never includes secrets.
        raise GitHubError(400, str(payload.get("error_description") or payload.get("error") or "token exchange failed"))
    now = datetime.now(UTC)
    expires_in = payload.get("expires_in")
    refresh_in = payload.get("refresh_token_expires_in")
    return TokenSet(
        access_token=payload["access_token"],
        refresh_token=payload.get("refresh_token") or None,
        expires_at=now + timedelta(seconds=int(expires_in)) if expires_in else None,
        refresh_token_expires_at=now + timedelta(seconds=int(refresh_in)) if refresh_in else None,
        scopes=payload.get("scope") or None,
    )


def _post_token(settings: Settings, data: dict[str, str]) -> TokenSet:
    with build_http_client() as http:
        resp = http.post(
            f"{settings.github_web_url.rstrip('/')}/login/oauth/access_token",
            data={"client_id": settings.github_client_id, "client_secret": settings.github_client_secret, **data},
            headers={"Accept": "application/json"},
        )
    if resp.status_code >= 400:
        raise GitHubError(resp.status_code, "token endpoint error")
    return _token_set(resp.json())


def exchange_code(settings: Settings, code: str, verifier: str) -> TokenSet:
    return _post_token(settings, {"code": code, "redirect_uri": settings.oauth_callback_url, "code_verifier": verifier})


def refresh(settings: Settings, refresh_token: str) -> TokenSet:
    return _post_token(settings, {"grant_type": "refresh_token", "refresh_token": refresh_token})


def revoke_grant(settings: Settings, access_token: str) -> bool:
    """DELETE /applications/{client_id}/grant — revokes the app's authorisation
    for this user, invalidating all of its tokens. Returns True on success."""
    with build_http_client() as http:
        resp = http.request(
            "DELETE",
            f"{settings.github_api_url.rstrip('/')}/applications/{settings.github_client_id}/grant",
            auth=(settings.github_client_id, settings.github_client_secret),
            json={"access_token": access_token},
            headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
        )
    # 404 = already revoked / token unknown: the goal state is reached either way.
    return resp.status_code in (204, 404)
