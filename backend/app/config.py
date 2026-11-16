"""Runtime configuration. Every secret comes from the environment (see .env.example)."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _parse_id_list(value: object) -> list[int]:
    if value is None or value == "":
        return []
    if isinstance(value, int):
        return [value]
    if isinstance(value, list):
        return [int(v) for v in value]
    return [int(part) for part in str(value).replace(" ", "").split(",") if part]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = Field(default="development")
    database_url: str = Field(default="sqlite:///./local.db")

    # Public origin of the Next.js app. The backend is reached through its
    # /api/backend proxy, so cookies are first-party on this origin.
    app_url: str = Field(default="http://localhost:3000")
    # Path prefix the Next.js proxy mounts the backend under.
    public_api_prefix: str = Field(default="/api/backend")

    # GitHub App (recommended) or OAuth App credentials.
    github_client_id: str = ""
    github_client_secret: str = ""
    # Only used by classic OAuth Apps. GitHub Apps ignore scopes and use the
    # app's fine-grained permissions instead. Empty = public data only.
    github_oauth_scopes: str = ""
    github_webhook_secret: str = ""
    github_api_url: str = "https://api.github.com"
    github_web_url: str = "https://github.com"

    # Fernet key (urlsafe base64, 32 bytes) used to encrypt tokens at rest.
    token_encryption_key: str = ""

    # Role-based access: numeric GitHub user IDs (stable across renames).
    admin_github_user_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)
    viewer_github_user_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)

    session_ttl_hours: int = 12
    cookie_secure: bool = False

    # Scan limits — repository contents are untrusted input.
    scan_max_tree_entries: int = 25_000
    scan_max_file_bytes: int = 256 * 1024
    scan_max_inspected_files: int = 150
    scan_max_total_bytes: int = 6 * 1024 * 1024
    scan_max_python_files: int = 60
    scan_max_branches: int = 300
    scan_max_tags: int = 100
    scan_max_releases: int = 30
    scan_max_contributors: int = 30
    scan_stale_after_minutes: int = 30
    discovery_max_pages: int = 10

    # Code analysis limits (source is fetched by blob SHA, parsed, then discarded).
    analysis_max_files: int = 800
    analysis_max_file_bytes: int = 300 * 1024
    analysis_max_total_bytes: int = 25 * 1024 * 1024
    analysis_fetch_workers: int = 8
    analysis_max_graph_symbols: int = 6000

    # Documentation generation.
    llm_provider: str = "none"  # none | anthropic
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "high"  # low | medium | high | xhigh | max
    llm_max_tokens: int = 16000
    anthropic_api_key: str = ""
    docs_auto_regenerate: bool = True  # re-generate after a scan finds a new commit (only if docs exist)
    docs_stale_after_minutes: int = 60

    @field_validator("admin_github_user_ids", "viewer_github_user_ids", mode="before")
    @classmethod
    def _ids(cls, value: object) -> list[int]:
        return _parse_id_list(value)

    @property
    def github_configured(self) -> bool:
        return bool(self.github_client_id and self.github_client_secret)

    @property
    def oauth_callback_url(self) -> str:
        return f"{self.app_url.rstrip('/')}{self.public_api_prefix}/auth/github/callback"

    @property
    def app_origin(self) -> str:
        from urllib.parse import urlsplit

        parts = urlsplit(self.app_url)
        return f"{parts.scheme}://{parts.netloc}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
