"""ORM models. The canonical schema is migrations/*.sql (applied to Supabase);
these models mirror it exactly so tests can also run on SQLite."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

# BIGINT identity on Postgres, INTEGER PRIMARY KEY (rowid alias) on SQLite.
PK = BigInteger().with_variant(Integer(), "sqlite")
JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


def _ts(nullable: bool = True, default: bool = False) -> Any:
    if default:
        return mapped_column(
            DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("CURRENT_TIMESTAMP")
        )
    return mapped_column(DateTime(timezone=True), nullable=nullable)


INTEGRATION_STATUSES = ("active", "disconnected", "error")
VISIBILITIES = ("public", "private", "internal")
CONNECTION_STATUSES = ("connected", "inaccessible", "disconnected")
SYNC_STATUSES = ("never", "queued", "running", "succeeded", "failed")
SCAN_STATUSES = ("queued", "running", "succeeded", "failed")
SCAN_TRIGGERS = ("import", "manual", "webhook")
ROLES = ("admin", "viewer")
FILE_CATEGORIES = (
    "readme",
    "documentation",
    "manifest",
    "lockfile",
    "config",
    "ci",
    "deployment",
    "api_definition",
    "migration",
    "schema",
    "test",
    "source",
    "asset",
    "binary",
    "vendored",
    "sensitive",
    "other",
)
DEPENDENCY_TYPES = ("runtime", "development", "optional", "peer", "build")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class AdminSession(Base):
    __tablename__ = "admin_sessions"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="admin_sessions_role_check"),)

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    github_user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    github_login: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _ts(default=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = _ts()


class GitHubIntegration(Base):
    __tablename__ = "github_integrations"
    __table_args__ = (
        CheckConstraint(_in("status", INTEGRATION_STATUSES), name="github_integrations_status_check"),
        CheckConstraint(
            "status <> 'disconnected' OR (access_token_encrypted IS NULL AND refresh_token_encrypted IS NULL)",
            name="github_integrations_disconnected_no_tokens",
        ),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    github_user_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    github_login: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")
    # Fernet ciphertexts. Never serialised to any API response.
    access_token_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    refresh_token_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    token_expires_at: Mapped[datetime | None] = _ts()
    refresh_token_expires_at: Mapped[datetime | None] = _ts()
    scopes: Mapped[str | None] = mapped_column(Text)
    last_error: Mapped[str | None] = mapped_column(Text)
    last_error_at: Mapped[datetime | None] = _ts()
    connected_at: Mapped[datetime | None] = _ts()
    disconnected_at: Mapped[datetime | None] = _ts()
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    repositories: Mapped[list[GitHubRepository]] = relationship(back_populates="integration")


class GitHubRepository(Base):
    __tablename__ = "github_repositories"
    __table_args__ = (
        UniqueConstraint("integration_id", "github_repo_id", name="github_repositories_integration_repo_key"),
        CheckConstraint(_in("visibility", VISIBILITIES), name="github_repositories_visibility_check"),
        CheckConstraint(_in("connection_status", CONNECTION_STATUSES), name="github_repositories_connection_check"),
        CheckConstraint(_in("sync_status", SYNC_STATUSES), name="github_repositories_sync_check"),
        Index("github_repositories_github_repo_id_idx", "github_repo_id"),
        Index("github_repositories_tracking_idx", "tracking_enabled"),
        Index(
            "github_repositories_portfolio_idx",
            "show_on_portfolio",
            postgresql_where=text("show_on_portfolio"),
            sqlite_where=text("show_on_portfolio"),
        ),
        CheckConstraint("stargazers_count >= 0 AND forks_count >= 0", name="github_repositories_counts_check"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    integration_id: Mapped[int] = mapped_column(
        ForeignKey("github_integrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    github_repo_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    owner_login: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    html_url: Mapped[str] = mapped_column(Text, nullable=False)
    visibility: Mapped[str] = mapped_column(Text, nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_fork: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    default_branch: Mapped[str | None] = mapped_column(Text)
    primary_language: Mapped[str | None] = mapped_column(Text)
    topics: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    stargazers_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    forks_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pushed_at: Mapped[datetime | None] = _ts()
    github_updated_at: Mapped[datetime | None] = _ts()
    tracking_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Public portfolio visibility. Never honoured for private/internal repositories.
    show_on_portfolio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    connection_status: Mapped[str] = mapped_column(Text, nullable=False, default="connected")
    sync_status: Mapped[str] = mapped_column(Text, nullable=False, default="never")
    last_sync_error: Mapped[str | None] = mapped_column(Text)
    last_synced_at: Mapped[datetime | None] = _ts()
    last_successful_sync_at: Mapped[datetime | None] = _ts()
    imported_at: Mapped[datetime] = _ts(default=True)
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    integration: Mapped[GitHubIntegration] = relationship(back_populates="repositories")
    metadata_record: Mapped[RepositoryMetadata | None] = relationship(
        back_populates="repository", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )


class RepositoryBranch(Base):
    __tablename__ = "repository_branches"
    __table_args__ = (UniqueConstraint("repository_id", "name", name="repository_branches_repo_name_key"),)

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_protected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class RepositoryMetadata(Base):
    __tablename__ = "repository_metadata"

    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), primary_key=True
    )
    homepage: Mapped[str | None] = mapped_column(Text)
    license_spdx: Mapped[str | None] = mapped_column(Text)
    size_kb: Mapped[int | None] = mapped_column(Integer)
    tags: Mapped[list[Any]] = mapped_column(JSONType, nullable=False, default=list)
    releases: Mapped[list[Any]] = mapped_column(JSONType, nullable=False, default=list)
    contributors: Mapped[list[Any]] = mapped_column(JSONType, nullable=False, default=list)
    readme_path: Mapped[str | None] = mapped_column(Text)
    readme_excerpt: Mapped[str | None] = mapped_column(Text)
    head_commit_sha: Mapped[str | None] = mapped_column(String(64))
    profile: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    repository: Mapped[GitHubRepository] = relationship(back_populates="metadata_record")


class RepositoryScan(Base):
    __tablename__ = "repository_scans"
    __table_args__ = (
        CheckConstraint(_in("status", SCAN_STATUSES), name="repository_scans_status_check"),
        CheckConstraint(_in("trigger", SCAN_TRIGGERS), name="repository_scans_trigger_check"),
        Index("repository_scans_repo_created_idx", "repository_id", "created_at"),
        CheckConstraint(
            "finished_at IS NULL OR started_at IS NULL OR finished_at >= started_at",
            name="repository_scans_finished_check",
        ),
        # At most one queued/running scan per repository.
        Index(
            "repository_scans_one_active_idx",
            "repository_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
            sqlite_where=text("status IN ('queued', 'running')"),
        ),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False)
    trigger: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="queued")
    branch: Mapped[str | None] = mapped_column(Text)
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    files_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_recorded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_inspected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_excluded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    bytes_fetched: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    tree_truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    limits_hit: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    profile: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    started_at: Mapped[datetime | None] = _ts()
    finished_at: Mapped[datetime | None] = _ts()
    created_at: Mapped[datetime] = _ts(default=True)


class RepositoryFile(Base):
    __tablename__ = "repository_files"
    __table_args__ = (
        UniqueConstraint("repository_id", "path", name="repository_files_repo_path_key"),
        CheckConstraint(_in("category", FILE_CATEGORIES), name="repository_files_category_check"),
        CheckConstraint("size_bytes >= 0", name="repository_files_size_check"),
        Index("repository_files_repo_dir_idx", "repository_id", "directory"),
        Index("repository_files_repo_category_idx", "repository_id", "category"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False)
    scan_id: Mapped[int | None] = mapped_column(ForeignKey("repository_scans.id", ondelete="SET NULL"), index=True)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    directory: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    extension: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    blob_sha: Mapped[str | None] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str | None] = mapped_column(Text)
    is_excluded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    exclusion_reason: Mapped[str | None] = mapped_column(Text)
    inspected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = _ts(default=True)


class RepositoryLanguage(Base):
    __tablename__ = "repository_languages"
    __table_args__ = (
        UniqueConstraint("repository_id", "language", name="repository_languages_repo_language_key"),
        CheckConstraint("bytes >= 0", name="repository_languages_bytes_check"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(Text, nullable=False)
    bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    percentage: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    created_at: Mapped[datetime] = _ts(default=True)


class RepositoryDependency(Base):
    __tablename__ = "repository_dependencies"
    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "manifest_path",
            "ecosystem",
            "name",
            "dependency_type",
            name="repository_dependencies_unique_key",
        ),
        CheckConstraint(_in("dependency_type", DEPENDENCY_TYPES), name="repository_dependencies_type_check"),
        Index("repository_dependencies_name_idx", "ecosystem", "name"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scan_id: Mapped[int | None] = mapped_column(ForeignKey("repository_scans.id", ondelete="SET NULL"))
    ecosystem: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    version_spec: Mapped[str | None] = mapped_column(Text)
    manifest_path: Mapped[str] = mapped_column(Text, nullable=False)
    dependency_type: Mapped[str] = mapped_column(Text, nullable=False, default="runtime")
    created_at: Mapped[datetime] = _ts(default=True)


class GitHubWebhookDelivery(Base):
    __tablename__ = "github_webhook_deliveries"

    delivery_id: Mapped[str] = mapped_column(Text, primary_key=True)
    event: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str | None] = mapped_column(Text)
    github_repo_id: Mapped[int | None] = mapped_column(BigInteger)
    outcome: Mapped[str | None] = mapped_column(Text)
    received_at: Mapped[datetime] = _ts(default=True)


# ---------------------------------------------------------------------------
# Repository analysis, knowledge graph and documentation (migration 0003)
# ---------------------------------------------------------------------------

NODE_KINDS = (
    "module",
    "file",
    "class",
    "function",
    "method",
    "component",
    "endpoint",
    "entity",
    "dependency",
    "external_service",
)
EDGE_KINDS = ("contains", "imports", "calls", "depends_on", "exposes", "reads_from", "writes_to", "inherits_from")
DOC_STATUSES = ("queued", "running", "succeeded", "partial", "failed")
DOC_TRIGGERS = ("manual", "scan")
APPROVAL_STATUSES = ("draft", "approved", "published", "superseded", "rejected")
SECTION_STATUSES = ("succeeded", "partial", "failed", "reused", "skipped")
CLASSIFICATIONS = ("verified", "inferred", "missing", "unverifiable")
CONFIDENCES = ("high", "medium", "low")


class CodeAnalysis(Base):
    __tablename__ = "code_analyses"
    __table_args__ = (
        CheckConstraint(_in("status", ("running", "succeeded", "failed")), name="code_analyses_status_check"),
        Index("code_analyses_repo_created_idx", "repository_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False)
    scan_id: Mapped[int | None] = mapped_column(ForeignKey("repository_scans.id", ondelete="SET NULL"))
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="running")
    files_considered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_analysed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_reused: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    bytes_fetched: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    limits_hit: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    stats: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    file_manifest: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = _ts()
    finished_at: Mapped[datetime | None] = _ts()
    created_at: Mapped[datetime] = _ts(default=True)


class CodeFile(Base):
    __tablename__ = "code_files"
    __table_args__ = (UniqueConstraint("repository_id", "path", name="code_files_repo_path_key"),)

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    path: Mapped[str] = mapped_column(Text, nullable=False)
    blob_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str | None] = mapped_column(Text)
    parser: Mapped[str] = mapped_column(Text, nullable=False)
    parser_version: Mapped[int] = mapped_column(Integer, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    analysis: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    analysed_at: Mapped[datetime] = _ts(default=True)


class GraphNode(Base):
    __tablename__ = "graph_nodes"
    __table_args__ = (
        UniqueConstraint("analysis_id", "node_key", name="graph_nodes_analysis_key"),
        CheckConstraint(_in("kind", NODE_KINDS), name="graph_nodes_kind_check"),
        Index("graph_nodes_analysis_kind_idx", "analysis_id", "kind"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("code_analyses.id", ondelete="CASCADE"), nullable=False)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    node_key: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str | None] = mapped_column(Text)
    start_line: Mapped[int | None] = mapped_column(Integer)
    end_line: Mapped[int | None] = mapped_column(Integer)
    properties: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)


class GraphEdge(Base):
    __tablename__ = "graph_edges"
    __table_args__ = (
        CheckConstraint(_in("kind", EDGE_KINDS), name="graph_edges_kind_check"),
        Index("graph_edges_analysis_kind_idx", "analysis_id", "kind"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("code_analyses.id", ondelete="CASCADE"), nullable=False)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[int] = mapped_column(ForeignKey("graph_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("graph_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str | None] = mapped_column(Text)
    line: Mapped[int | None] = mapped_column(Integer)
    properties: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)


class DocumentationVersion(Base):
    __tablename__ = "documentation_versions"
    __table_args__ = (
        UniqueConstraint("repository_id", "version_number", name="documentation_versions_repo_number_key"),
        CheckConstraint(_in("status", DOC_STATUSES), name="documentation_versions_status_check"),
        CheckConstraint(_in("trigger", DOC_TRIGGERS), name="documentation_versions_trigger_check"),
        CheckConstraint(_in("approval_status", APPROVAL_STATUSES), name="documentation_versions_approval_check"),
        Index(
            "documentation_versions_one_active_idx",
            "repository_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
            sqlite_where=text("status IN ('queued', 'running')"),
        ),
        Index(
            "documentation_versions_one_published_idx",
            "repository_id",
            unique=True,
            postgresql_where=text("approval_status = 'published'"),
            sqlite_where=text("approval_status = 'published'"),
        ),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False)
    analysis_id: Mapped[int | None] = mapped_column(ForeignKey("code_analyses.id", ondelete="SET NULL"))
    base_version_id: Mapped[int | None] = mapped_column(ForeignKey("documentation_versions.id", ondelete="SET NULL"))
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(Text, nullable=False, default="queued")
    trigger: Mapped[str] = mapped_column(Text, nullable=False)
    generator: Mapped[str | None] = mapped_column(Text)
    changed_files: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    sections_regenerated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sections_reused: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    approval_status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")
    approved_by: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = _ts()
    published_at: Mapped[datetime | None] = _ts()
    markdown: Mapped[str | None] = mapped_column(Text)
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = _ts()
    finished_at: Mapped[datetime | None] = _ts()
    created_at: Mapped[datetime] = _ts(default=True)


class DocumentationSection(Base):
    __tablename__ = "documentation_sections"
    __table_args__ = (
        UniqueConstraint("version_id", "section_key", name="documentation_sections_version_key"),
        CheckConstraint(_in("status", SECTION_STATUSES), name="documentation_sections_status_check"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("documentation_versions.id", ondelete="CASCADE"), nullable=False)
    section_key: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    generator: Mapped[str | None] = mapped_column(Text)
    input_hash: Mapped[str | None] = mapped_column(String(64))
    source_files: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    reused_from_id: Mapped[int | None] = mapped_column(ForeignKey("documentation_sections.id", ondelete="SET NULL"))
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts(default=True)


class DocumentationClaim(Base):
    __tablename__ = "documentation_claims"
    __table_args__ = (
        CheckConstraint(_in("classification", CLASSIFICATIONS), name="documentation_claims_classification_check"),
        CheckConstraint(_in("confidence", CONFIDENCES), name="documentation_claims_confidence_check"),
        CheckConstraint(_in("origin", ("analysis", "llm")), name="documentation_claims_origin_check"),
        # JSONB length check exists only on PostgreSQL; the service layer enforces it everywhere.
        CheckConstraint(
            "classification IN ('missing', 'unverifiable') OR jsonb_array_length(evidence) > 0",
            name="documentation_claims_evidence_check",
        ).ddl_if(dialect="postgresql"),
        Index("documentation_claims_section_idx", "section_id", "subsection_key", "position"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("documentation_sections.id", ondelete="CASCADE"), nullable=False)
    subsection_key: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="statement")
    text: Mapped[str] = mapped_column(Text, nullable=False)
    classification: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(Text, nullable=False)
    origin: Mapped[str] = mapped_column(Text, nullable=False, default="analysis")
    data: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    created_at: Mapped[datetime] = _ts(default=True)
