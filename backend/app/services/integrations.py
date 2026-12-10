"""GitHub integration lifecycle: connect, credential access/refresh, disconnect."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.github import oauth
from app.github.client import GitHubClient, GitHubError
from app.models import GitHubIntegration, GitHubRepository
from app.security.crypto import TokenCipher

REFRESH_MARGIN = timedelta(minutes=5)


class IntegrationUnavailable(Exception):
    """No usable credentials; the user must (re)connect GitHub."""


def _aware(dt: datetime | None) -> datetime | None:
    return dt.replace(tzinfo=UTC) if dt is not None and dt.tzinfo is None else dt


def get_integration(db: Session, github_user_id: int) -> GitHubIntegration | None:
    return db.scalar(select(GitHubIntegration).where(GitHubIntegration.github_user_id == github_user_id))


def store_tokens(
    db: Session, cipher: TokenCipher, github_user_id: int, login: str, tokens: oauth.TokenSet
) -> GitHubIntegration:
    integration = get_integration(db, github_user_id)
    now = datetime.now(UTC)
    if integration is None:
        integration = GitHubIntegration(github_user_id=github_user_id, github_login=login)
        db.add(integration)
    integration.github_login = login
    integration.status = "active"
    integration.access_token_encrypted = cipher.encrypt(tokens.access_token)
    integration.refresh_token_encrypted = cipher.encrypt(tokens.refresh_token) if tokens.refresh_token else None
    integration.token_expires_at = tokens.expires_at
    integration.refresh_token_expires_at = tokens.refresh_token_expires_at
    integration.scopes = tokens.scopes
    integration.connected_at = now
    integration.disconnected_at = None
    integration.last_error = None
    integration.last_error_at = None
    db.flush()
    # Reconnecting restores repositories that were marked disconnected.
    db.execute(
        update(GitHubRepository)
        .where(GitHubRepository.integration_id == integration.id, GitHubRepository.connection_status == "disconnected")
        .values(connection_status="connected")
    )
    db.commit()
    return integration


def record_error(db: Session, integration: GitHubIntegration, message: str, *, status: str | None = None) -> None:
    integration.last_error = message[:500]
    integration.last_error_at = datetime.now(UTC)
    if status:
        integration.status = status
    db.commit()


def access_token(db: Session, settings: Settings, cipher: TokenCipher, integration: GitHubIntegration) -> str:
    """Return a valid access token, refreshing an expiring GitHub App token."""
    access_token_encrypted = integration.access_token_encrypted
    if integration.status == "disconnected" or access_token_encrypted is None:
        raise IntegrationUnavailable("GitHub is not connected.")
    expires = _aware(integration.token_expires_at)
    if expires is None:
        return cipher.decrypt(access_token_encrypted)
    if expires - REFRESH_MARGIN <= datetime.now(UTC):
        # GitHub rotates refresh tokens. Serialize refreshes so parallel jobs cannot
        # both exchange the same token; reload after acquiring the lock in case another
        # worker already refreshed this integration.
        refreshed = db.scalar(
            select(GitHubIntegration)
            .where(GitHubIntegration.id == integration.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if refreshed is None or refreshed.status == "disconnected" or refreshed.access_token_encrypted is None:
            raise IntegrationUnavailable("GitHub is not connected.")
        integration = refreshed
        access_token_encrypted = refreshed.access_token_encrypted
        expires = _aware(refreshed.token_expires_at)
    if expires is None or expires - REFRESH_MARGIN > datetime.now(UTC):
        return cipher.decrypt(access_token_encrypted)
    refresh_expires = _aware(integration.refresh_token_expires_at)
    if not integration.refresh_token_encrypted or (refresh_expires and refresh_expires <= datetime.now(UTC)):
        record_error(db, integration, "GitHub token expired; reconnect GitHub.", status="error")
        raise IntegrationUnavailable("GitHub token expired; reconnect GitHub.")
    try:
        tokens = oauth.refresh(settings, cipher.decrypt(integration.refresh_token_encrypted))
    except GitHubError as exc:
        record_error(db, integration, f"Token refresh failed: {exc.message}", status="error")
        raise IntegrationUnavailable("GitHub token refresh failed; reconnect GitHub.") from exc
    store_tokens(db, cipher, integration.github_user_id, integration.github_login, tokens)
    return tokens.access_token


def client_for(db: Session, settings: Settings, cipher: TokenCipher, integration: GitHubIntegration) -> GitHubClient:
    return GitHubClient(access_token(db, settings, cipher, integration), settings.github_api_url)


def disconnect(db: Session, settings: Settings, cipher: TokenCipher, integration: GitHubIntegration) -> bool:
    """Revoke the grant on GitHub (best effort), then delete credentials locally.
    Local deletion always happens. Returns whether GitHub confirmed revocation."""
    revoked = False
    if integration.access_token_encrypted and settings.github_configured:
        try:
            revoked = oauth.revoke_grant(settings, cipher.decrypt(integration.access_token_encrypted))
        except Exception:  # noqa: BLE001 - revocation is best effort; local wipe still proceeds
            revoked = False
    integration.access_token_encrypted = None
    integration.refresh_token_encrypted = None
    integration.token_expires_at = None
    integration.refresh_token_expires_at = None
    integration.status = "disconnected"
    integration.disconnected_at = datetime.now(UTC)
    integration.last_error = (
        None
        if revoked
        else "Local credentials deleted; GitHub did not confirm revocation. "
        "You can also revoke access under GitHub → Settings → Applications."
    )
    db.execute(
        update(GitHubRepository)
        .where(GitHubRepository.integration_id == integration.id)
        .values(connection_status="disconnected")
    )
    db.commit()
    return revoked
