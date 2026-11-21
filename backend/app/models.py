"""ORM models. The canonical schema is migrations/*.sql (applied to Supabase);
these models mirror it exactly so tests can also run on SQLite."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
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
SCAN_TRIGGERS = ("import", "manual", "webhook", "scheduled")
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
        Index("graph_nodes_analysis_key_idx", "analysis_id", "node_key"),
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
    content_hash: Mapped[str | None] = mapped_column(String(64))


class GraphEdge(Base):
    __tablename__ = "graph_edges"
    __table_args__ = (
        CheckConstraint(_in("kind", EDGE_KINDS), name="graph_edges_kind_check"),
        CheckConstraint(
            "confidence IS NULL OR confidence IN ('high', 'medium', 'unresolved')", name="graph_edges_confidence_check"
        ),
        Index("graph_edges_analysis_kind_idx", "analysis_id", "kind"),
        Index("graph_edges_analysis_key_idx", "analysis_id", "edge_key"),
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
    edge_key: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[str | None] = mapped_column(Text)
    resolution: Mapped[str | None] = mapped_column(Text)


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
    graph_version_id: Mapped[int | None] = mapped_column(ForeignKey("graph_versions.id", ondelete="SET NULL"))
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


# ---------------------------------------------------------------------------
# Durable jobs, versioned graphs, call sites (migration 0004)
# ---------------------------------------------------------------------------

JOB_TYPES = ("scan", "documentation", "activity", "progress", "profile")
JOB_STATUSES = ("queued", "running", "completed", "failed", "cancelled", "retrying")
ACTIVE_JOB_STATUSES = ("queued", "running", "retrying")
CALL_CONFIDENCES = ("high", "medium", "unresolved")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(_in("job_type", JOB_TYPES), name="jobs_type_check"),
        CheckConstraint(_in("status", JOB_STATUSES), name="jobs_status_check"),
        CheckConstraint("attempts >= 0 AND max_attempts >= 1", name="jobs_attempts_check"),
        CheckConstraint(
            "files_processed >= 0 AND (files_total IS NULL OR files_total >= 0)", name="jobs_progress_check"
        ),
        Index(
            "jobs_claim_idx",
            "status",
            "run_after",
            "priority",
            "id",
            postgresql_where=text("status IN ('queued', 'retrying')"),
            sqlite_where=text("status IN ('queued', 'retrying')"),
        ),
        Index(
            "jobs_running_idx",
            "heartbeat_at",
            postgresql_where=text("status = 'running'"),
            sqlite_where=text("status = 'running'"),
        ),
        Index("jobs_repo_created_idx", "repository_id", "created_at"),
        Index(
            "jobs_active_idempotency_idx",
            "idempotency_key",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running', 'retrying')"),
            sqlite_where=text("status IN ('queued', 'running', 'retrying')"),
        ),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    job_type: Mapped[str] = mapped_column(Text, nullable=False)
    repository_id: Mapped[int | None] = mapped_column(ForeignKey("github_repositories.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(Text, nullable=False, default="queued")
    stage: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    checkpoint: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    result: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    files_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_total: Mapped[int | None] = mapped_column(Integer)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    run_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=text("CURRENT_TIMESTAMP")
    )
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=3600)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    worker_id: Mapped[str | None] = mapped_column(Text)
    heartbeat_at: Mapped[datetime | None] = _ts()
    peak_memory_mb: Mapped[float | None] = mapped_column(Numeric(10, 1))
    error: Mapped[str | None] = mapped_column(Text)
    error_detail: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts(default=True)
    started_at: Mapped[datetime | None] = _ts()
    finished_at: Mapped[datetime | None] = _ts()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class JobEvent(Base):
    __tablename__ = "job_events"
    __table_args__ = (
        CheckConstraint(_in("level", ("info", "warning", "error")), name="job_events_level_check"),
        Index("job_events_job_idx", "job_id", "id"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    level: Mapped[str] = mapped_column(Text, nullable=False, default="info")
    stage: Mapped[str | None] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = _ts(default=True)


class GraphVersion(Base):
    __tablename__ = "graph_versions"
    __table_args__ = (UniqueConstraint("repository_id", "version_number", name="graph_versions_repo_number_key"),)

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False)
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("code_analyses.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    base_version_id: Mapped[int | None] = mapped_column(ForeignKey("graph_versions.id", ondelete="SET NULL"))
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    analysis_version: Mapped[int] = mapped_column(Integer, nullable=False)
    node_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    edge_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    call_site_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unresolved_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    diff_summary: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = _ts(default=True)


class GraphChange(Base):
    __tablename__ = "graph_changes"
    __table_args__ = (
        CheckConstraint(_in("element", ("node", "edge")), name="graph_changes_element_check"),
        CheckConstraint(_in("change", ("added", "modified", "removed")), name="graph_changes_change_check"),
        Index("graph_changes_version_idx", "graph_version_id", "element", "change"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    graph_version_id: Mapped[int] = mapped_column(ForeignKey("graph_versions.id", ondelete="CASCADE"), nullable=False)
    element: Mapped[str] = mapped_column(Text, nullable=False)
    change: Mapped[str] = mapped_column(Text, nullable=False)
    key: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str | None] = mapped_column(Text)
    file_path: Mapped[str | None] = mapped_column(Text)


class CallSite(Base):
    __tablename__ = "call_sites"
    __table_args__ = (
        CheckConstraint(_in("confidence", CALL_CONFIDENCES), name="call_sites_confidence_check"),
        CheckConstraint(
            "(confidence = 'unresolved' AND reason IS NOT NULL) OR "
            "(confidence <> 'unresolved' AND callee_symbol IS NOT NULL)",
            name="call_sites_resolution_check",
        ),
        Index("call_sites_analysis_idx", "analysis_id", "confidence"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("code_analyses.id", ondelete="CASCADE"), nullable=False)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    caller_node_id: Mapped[int | None] = mapped_column(ForeignKey("graph_nodes.id", ondelete="CASCADE"), index=True)
    callee_node_id: Mapped[int | None] = mapped_column(ForeignKey("graph_nodes.id", ondelete="SET NULL"), index=True)
    caller_symbol: Mapped[str] = mapped_column(Text, nullable=False)
    callee_expression: Mapped[str] = mapped_column(Text, nullable=False)
    callee_symbol: Mapped[str | None] = mapped_column(Text)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    line: Mapped[int | None] = mapped_column(Integer)
    resolution: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    analysis_version: Mapped[int] = mapped_column(Integer, nullable=False)


# ---------------------------------------------------------------------------
# Engineering activity and project progress (migration 0005)
# ---------------------------------------------------------------------------

ACTIVITY_TYPES = ("commit", "pull_request", "pull_request_merged", "issue", "release", "branch_update", "workflow_run")
PROGRESS_STATUSES = ("completed", "in_progress", "planned", "blocked", "unable_to_verify")
PRIORITIES = ("critical", "high", "medium", "low")
MILESTONE_STATUSES = ("planned", "in_progress", "completed", "blocked")
EVIDENCE_KINDS = (
    "file",
    "symbol",
    "endpoint",
    "entity",
    "test",
    "commit",
    "pull_request",
    "issue",
    "workflow_run",
    "release",
    "manual",
)
APPROVAL_ACTIONS = ("accept", "override", "block", "unblock", "note", "evidence", "completion_date")
SLUG_CHECK = "project_slug ~ '^[a-z0-9][a-z0-9-]{0,99}$'"


class GitHubActivity(Base):
    __tablename__ = "github_activity"
    __table_args__ = (
        UniqueConstraint("repository_id", "activity_type", "external_id", name="github_activity_unique_key"),
        CheckConstraint(_in("activity_type", ACTIVITY_TYPES), name="github_activity_type_check"),
        CheckConstraint(_in("source", ("api", "webhook")), name="github_activity_source_check"),
        Index("github_activity_repo_time_idx", "repository_id", "occurred_at"),
        Index("github_activity_time_idx", "occurred_at"),
        Index("github_activity_type_time_idx", "activity_type", "occurred_at"),
        Index(
            "github_activity_sha_idx",
            "commit_sha",
            postgresql_where=text("commit_sha IS NOT NULL"),
            sqlite_where=text("commit_sha IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("github_repositories.id", ondelete="CASCADE"), nullable=False)
    activity_type: Mapped[str] = mapped_column(Text, nullable=False)
    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actor_login: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    branch: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(Text)
    changed_files: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    additions: Mapped[int | None] = mapped_column(Integer)
    deletions: Mapped[int | None] = mapped_column(Integer)
    data: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="api")
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ActivitySyncState(Base):
    __tablename__ = "activity_sync_state"

    repository_id: Mapped[int] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="CASCADE"), primary_key=True
    )
    cursors: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    last_incremental_at: Mapped[datetime | None] = _ts()
    last_full_at: Mapped[datetime | None] = _ts()
    last_head_sha: Mapped[str | None] = mapped_column(String(64))
    last_error: Mapped[str | None] = mapped_column(Text)
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class GitHubProfileContributions(Base):
    """Last successful contribution calendar of a GitHub profile (migration 0006). Dates and counts only."""

    __tablename__ = "github_profile_contributions"
    __table_args__ = (
        CheckConstraint(
            "total_contributions >= 0 AND private_contributions >= 0 "
            "AND private_contributions <= total_contributions "
            "AND restricted_contributions >= 0 AND restricted_contributions <= private_contributions",
            name="github_profile_counts_check",
        ),
        CheckConstraint(
            "window_start IS NULL OR window_end IS NULL OR window_start <= window_end",
            name="github_profile_window_check",
        ),
    )

    login: Mapped[str] = mapped_column(Text, primary_key=True)
    days: Mapped[dict[str, int]] = mapped_column(JSONType, nullable=False, default=dict)
    private_days: Mapped[dict[str, int]] = mapped_column(JSONType, nullable=False, default=dict)
    window_start: Mapped[date | None] = mapped_column(Date)
    window_end: Mapped[date | None] = mapped_column(Date)
    total_contributions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    private_contributions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    restricted_contributions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    split_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    by_type: Mapped[dict[str, dict[str, int]]] = mapped_column(JSONType, nullable=False, default=dict)
    fetched_at: Mapped[datetime | None] = _ts()
    last_attempt_at: Mapped[datetime | None] = _ts()
    last_error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ProjectMilestone(Base):
    __tablename__ = "project_milestones"
    __table_args__ = (
        CheckConstraint(SLUG_CHECK, name="project_milestones_slug_check").ddl_if(dialect="postgresql"),
        CheckConstraint("length(title) BETWEEN 1 AND 200", name="project_milestones_title_check"),
        CheckConstraint(_in("status", MILESTONE_STATUSES), name="project_milestones_status_check"),
        Index("project_milestones_slug_idx", "project_slug", "position"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    project_slug: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    target_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="planned")
    completed_on: Mapped[date | None] = mapped_column(Date)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ProjectFeature(Base):
    __tablename__ = "project_features"
    __table_args__ = (
        CheckConstraint(SLUG_CHECK, name="project_features_slug_check").ddl_if(dialect="postgresql"),
        CheckConstraint("length(title) BETWEEN 1 AND 200", name="project_features_title_check"),
        CheckConstraint(_in("priority", PRIORITIES), name="project_features_priority_check"),
        CheckConstraint(
            f"suggested_status IS NULL OR {_in('suggested_status', PROGRESS_STATUSES)}",
            name="project_features_suggested_check",
        ),
        CheckConstraint(
            f"approved_status IS NULL OR {_in('approved_status', PROGRESS_STATUSES)}",
            name="project_features_approved_check",
        ),
        CheckConstraint(
            "approved_status IS DISTINCT FROM 'blocked' OR blocked_reason IS NOT NULL",
            name="project_features_blocked_reason",
        ),
        Index("project_features_slug_idx", "project_slug", "position"),
        Index("project_features_repo_idx", "repository_id"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    project_slug: Mapped[str] = mapped_column(Text, nullable=False)
    repository_id: Mapped[int | None] = mapped_column(ForeignKey("github_repositories.id", ondelete="SET NULL"))
    milestone_id: Mapped[int | None] = mapped_column(ForeignKey("project_milestones.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    expected_outcome: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(Text, nullable=False, default="medium")
    keywords: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    related_paths: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    manual_notes: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    suggested_status: Mapped[str | None] = mapped_column(Text)
    suggested_at: Mapped[datetime | None] = _ts()
    approved_status: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = _ts()
    approved_by: Mapped[str | None] = mapped_column(Text)
    completed_on: Mapped[date | None] = mapped_column(Date)
    blocked_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ProgressAssessment(Base):
    __tablename__ = "progress_assessments"
    __table_args__ = (
        CheckConstraint(_in("suggested_status", PROGRESS_STATUSES), name="progress_assessments_status_check"),
        CheckConstraint(_in("confidence", ("high", "medium", "low")), name="progress_assessments_confidence_check"),
        CheckConstraint(
            _in("trigger", ("manual", "webhook", "scheduled", "scan")), name="progress_assessments_trigger_check"
        ),
        Index("progress_assessments_feature_idx", "feature_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    feature_id: Mapped[int] = mapped_column(ForeignKey("project_features.id", ondelete="CASCADE"), nullable=False)
    repository_id: Mapped[int | None] = mapped_column(ForeignKey("github_repositories.id", ondelete="SET NULL"))
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    analysis_id: Mapped[int | None] = mapped_column(ForeignKey("code_analyses.id", ondelete="SET NULL"))
    suggested_status: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(Text, nullable=False)
    signals: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    rationale: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    trigger: Mapped[str] = mapped_column(Text, nullable=False)
    generator: Mapped[str] = mapped_column(Text, nullable=False)
    affected_by: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    created_at: Mapped[datetime] = _ts(default=True)


class FeatureEvidence(Base):
    __tablename__ = "feature_evidence"
    __table_args__ = (
        CheckConstraint(_in("kind", EVIDENCE_KINDS), name="feature_evidence_kind_check"),
        CheckConstraint(_in("strength", ("strong", "supporting", "weak")), name="feature_evidence_strength_check"),
        CheckConstraint(_in("origin", ("auto", "admin")), name="feature_evidence_origin_check"),
        Index("feature_evidence_feature_idx", "feature_id", "origin", "kind"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    feature_id: Mapped[int] = mapped_column(ForeignKey("project_features.id", ondelete="CASCADE"), nullable=False)
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("progress_assessments.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    reference: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    start_line: Mapped[int | None] = mapped_column(Integer)
    end_line: Mapped[int | None] = mapped_column(Integer)
    strength: Mapped[str] = mapped_column(Text, nullable=False, default="supporting")
    origin: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts(default=True)


class ProgressApprovalRecord(Base):
    __tablename__ = "progress_approval_records"
    __table_args__ = (
        CheckConstraint(_in("action", APPROVAL_ACTIONS), name="progress_approval_action_check"),
        Index("progress_approval_feature_idx", "feature_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    feature_id: Mapped[int] = mapped_column(ForeignKey("project_features.id", ondelete="CASCADE"), nullable=False)
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("progress_assessments.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(Text, nullable=False)
    previous_status: Mapped[str | None] = mapped_column(Text)
    new_status: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    actor: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _ts(default=True)


WRITING_PLATFORMS = ("linkedin", "medium")
WRITING_CATEGORIES = ("ai", "ml", "cv", "software", "research", "personal")


class WritingEntry(Base):
    """A post published on LinkedIn or Medium, entered in the admin (migration 0007). Links and card text only."""

    __tablename__ = "writing_entries"
    __table_args__ = (
        CheckConstraint(_in("platform", WRITING_PLATFORMS), name="writing_entries_platform_check"),
        CheckConstraint("url LIKE 'https://%' AND length(url) <= 500", name="writing_entries_url_check"),
        CheckConstraint("length(title) BETWEEN 1 AND 200", name="writing_entries_title_check"),
        CheckConstraint("length(excerpt) <= 600", name="writing_entries_excerpt_check"),
        CheckConstraint(_in("category", WRITING_CATEGORIES), name="writing_entries_category_check"),
        CheckConstraint(
            "cover_image_url IS NULL OR (cover_image_url LIKE 'https://%' AND length(cover_image_url) <= 1000)",
            name="writing_entries_cover_check",
        ),
        CheckConstraint(
            "reading_minutes IS NULL OR reading_minutes BETWEEN 1 AND 120", name="writing_entries_reading_check"
        ),
        UniqueConstraint("url", name="writing_entries_url_key"),
        Index("writing_entries_public_idx", "is_visible", "published_on"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    category: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    published_on: Mapped[date] = mapped_column(Date, nullable=False)
    cover_image_url: Mapped[str | None] = mapped_column(Text)
    reading_minutes: Mapped[int | None] = mapped_column(Integer)
    featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("FALSE"))
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("TRUE"))
    created_by_github_user_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _ts(default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )
