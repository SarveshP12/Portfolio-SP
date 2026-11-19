"""Runtime configuration. Every secret comes from the environment (see .env.example)."""

from __future__ import annotations

import os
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
    scan_max_tree_entries: int = 0  # 0 = no cap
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

    # Code analysis limits (source is fetched by blob SHA, parsed in batches, then discarded).
    # 0 disables a limit. Batching keeps memory bounded regardless of repository size.
    analysis_max_files: int = 0
    analysis_max_file_bytes: int = 512 * 1024
    analysis_max_total_bytes: int = 0
    analysis_batch_size: int = 200
    analysis_fetch_workers: int = 8
    analysis_max_graph_symbols: int = 50_000
    scan_tree_max_requests: int = 2_000  # subtree requests when GitHub truncates a recursive tree

    # Durable jobs (PostgreSQL-backed queue; see app/jobs).
    jobs_execution: str = "worker"  # worker = separate `python -m app.worker`; inline = run in the API process
    job_max_attempts: int = 3
    job_heartbeat_seconds: int = 10
    job_stale_seconds: int = 120  # a running job without a heartbeat for this long is recovered
    job_backoff_base_seconds: int = 15
    job_backoff_max_seconds: int = 900
    job_timeout_scan_seconds: int = 1_800
    job_timeout_documentation_seconds: int = 7_200
    worker_concurrency: int = 2
    worker_poll_seconds: float = 2.0
    graph_retention_versions: int = 0  # 0 = keep every graph version

    # Engineering activity ingestion and scheduling (worker scheduler).
    activity_full_sync_days: int = 365  # history window for a full activity sync
    activity_max_items: int = 1_000  # per activity type per sync
    activity_commit_detail_max: int = 300  # commits whose changed files are fetched per sync
    activity_sync_interval_minutes: int = 60  # scheduled incremental sync (0 disables)
    activity_full_sync_interval_hours: int = 168  # periodic full sync (weekly)
    # Add private-repository activity to the public heatmap/total as anonymous per-day counts
    # (no names, messages, links or files), like GitHub's "private contributions" setting.
    public_include_private_contributions: bool = False
    # Whole-profile contribution calendar (GitHub GraphQL), refreshed by the worker scheduler.
    # Login defaults to the connected admin's; its GitHub token is used to read it.
    github_profile_login: str = ""
    github_profile_sync_interval_minutes: int = 1440  # daily; 0 disables (the daily_sync cron also refreshes)
    progress_recent_days: int = 60  # commits/PRs this recent count as "current development"

    # Data retention (app/maintenance.py). Evidence is never pruned; these cover operational records.
    retention_job_days: int = 90  # finished jobs and their events (0 = keep forever)
    retention_webhook_days: int = 90  # webhook delivery ids used for de-duplication (0 = keep forever)
    retention_interval_minutes: int = 60

    # Shared secret between the Next.js proxy and this API (see app/security/proxy.py). When set,
    # requests without it are refused (except /health) and the visitor address comes only from
    # the proxy. Set the same value as PROXY_SHARED_SECRET on Vercel.
    proxy_shared_secret: str = ""

    # Documentation generation.
    llm_provider: str = "none"  # none | anthropic
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "high"  # low | medium | high | xhigh | max
    llm_max_tokens: int = 16000
    anthropic_api_key: str = ""
    llm_timeout_seconds: float = 120.0  # per request (connect + read)
    llm_max_retries: int = 4  # retries for rate limits, overload/5xx, timeouts, connection errors
    llm_backoff_base_seconds: float = 2.0  # exponential: base * 2^(attempt-1), plus jitter
    llm_backoff_max_seconds: float = 60.0
    # Project assistant (answers questions from approved documentation, with citations).
    assistant_max_tokens: int = 4000
    assistant_max_passages: int = 12
    # Site-wide cap on assistant model calls per minute, whatever the client. Above it answers are
    # extractive (no model call), so spoofed client addresses cannot run up the model bill.
    assistant_llm_calls_per_minute: int = 30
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
    # SOS_ENV_FILE overrides which dotenv file is read; an empty value reads none.
    # The test suite sets it to "" so a developer's backend/.env never changes test behaviour.
    env_file = os.environ.get("SOS_ENV_FILE", ".env")
    return Settings(_env_file=env_file or None)  # type: ignore[call-arg]  # pydantic-settings init kwarg
