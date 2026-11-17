"""Documentation pipeline, executed as a durable job:

    analysis (batched, checkpointed per batch)
      → knowledge graph version (+ call sites)
      → evidence facts
      → sections (each persisted on completion; diagrams are a section)
      → markdown

Resumable: the job checkpoint records the analysis and graph version already
produced and which sections exist, so a retried/recovered job skips completed
stages and never discards completed sections.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_sessionmaker
from app.github.client import GitHubError
from app.intelligence import documentation_versioning_service as versioning
from app.intelligence.architecture_analysis_service import build_graph
from app.intelligence.code_analysis_service import analyse_repository, changed_files, load_analysis
from app.intelligence.dependency_analysis_service import analyse_dependencies
from app.intelligence.documentation_generation_service import (
    SECTIONS,
    STATIC_GENERATOR,
    generate_section,
    plan_section,
    render_markdown,
)
from app.intelligence.evidence_extraction_service import extract_facts
from app.intelligence.graph_versioning import persist_graph_version
from app.llm.factory import get_provider
from app.models import (
    CodeAnalysis,
    DocumentationSection,
    DocumentationVersion,
    GitHubRepository,
    GraphVersion,
    RepositoryDependency,
    RepositoryFile,
    RepositoryLanguage,
    RepositoryScan,
)
from app.security.crypto import TokenCipher, TokenCipherError, get_cipher
from app.services import integrations

log = logging.getLogger("sarvesh_os.docs")


def safe_error(exc: Exception) -> str:
    if isinstance(exc, GitHubError):
        return f"GitHub API error {exc.status}: {exc.message}"
    if isinstance(exc, (integrations.IntegrationUnavailable, TokenCipherError, versioning.InvalidTransition)):
        return str(exc)
    return f"Internal error during documentation generation ({type(exc).__name__})."


def _stage(ctx: Any, name: str) -> None:
    if ctx is not None:
        ctx.stage(name)


def execute_documentation(
    version_id: int,
    *,
    settings: Settings | None = None,
    cipher: TokenCipher | None = None,
    session_factory: Callable[[], Session] | None = None,
    ctx: Any = None,
) -> dict[str, Any]:
    """Generate (or resume generating) one documentation version. Raises on failure."""
    settings = settings or get_settings()
    db = (session_factory or get_sessionmaker())()
    try:
        version = db.get(DocumentationVersion, version_id)
        if version is None:
            raise versioning.InvalidTransition("The documentation version no longer exists.")
        if version.status in ("succeeded", "partial"):
            return {"version_id": version.id, "status": version.status, "already_done": True}
        version.status, version.error, version.finished_at = "running", None, None
        version.started_at = version.started_at or datetime.now(UTC)
        db.commit()
        return _execute(db, settings, cipher or get_cipher(), version, ctx)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def mark_documentation_failed(
    version_id: int, message: str, session_factory: Callable[[], Session] | None = None
) -> None:
    """Final failure after retries. Completed sections are kept; only the status changes."""
    with (session_factory or get_sessionmaker())() as db:
        version = db.get(DocumentationVersion, version_id)
        if version is not None and version.status not in ("succeeded", "partial"):
            version.status, version.error, version.finished_at = "failed", message, datetime.now(UTC)
            db.commit()


def _execute(
    db: Session, settings: Settings, cipher: TokenCipher, version: DocumentationVersion, ctx: Any
) -> dict[str, Any]:
    repo = db.get(GitHubRepository, version.repository_id)
    if repo is None:
        raise versioning.InvalidTransition("Repository no longer exists.")
    scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id, RepositoryScan.status == "succeeded")
        .order_by(RepositoryScan.finished_at.desc(), RepositoryScan.id.desc())
        .limit(1)
    )
    if scan is None or not scan.commit_sha:
        raise versioning.InvalidTransition("Sync the repository successfully before generating documentation.")
    commit = scan.commit_sha
    checkpoint = dict(ctx.checkpoint) if ctx is not None else {}

    # -- Stage 1: analysis (resumes from committed batches) ----------------------------------
    graph_version = db.get(GraphVersion, checkpoint["graph_version_id"]) if checkpoint.get("graph_version_id") else None
    record = db.get(CodeAnalysis, checkpoint["analysis_id"]) if checkpoint.get("analysis_id") else None
    if record is not None and record.commit_sha != commit:
        record, graph_version = None, None  # the repository moved on; start a fresh analysis
    if record is not None and record.status == "succeeded" and graph_version is not None:
        _stage(ctx, "analysis (cached)")
        analysis = load_analysis(db, record)
    else:
        _stage(ctx, "analysis")
        with integrations.client_for(db, settings, cipher, repo.integration) as client:
            analysis = analyse_repository(db, settings, client, repo, commit, scan.id, ctx=ctx, record=record)
    files = analysis.files

    # -- Stage 2: knowledge graph version ------------------------------------------------------
    declared = list(db.scalars(select(RepositoryDependency).where(RepositoryDependency.repository_id == repo.id)))
    deps = analyse_dependencies(files, declared)
    arch = build_graph(files, deps, settings.analysis_max_graph_symbols)
    if graph_version is None:
        _stage(ctx, "graph")
        graph_version = persist_graph_version(db, analysis.record, arch, settings.graph_retention_versions)
        analysis.record.stats = {
            **analysis.record.stats,
            "graph": {**arch.stats, "graph_version": graph_version.version_number},
        }
        analysis.record.status = "succeeded"
        analysis.record.finished_at = datetime.now(UTC)
        db.commit()
        if ctx is not None:
            ctx.save_checkpoint(analysis_id=analysis.record.id, graph_version_id=graph_version.id)

    # -- Stage 3: evidence --------------------------------------------------------------------
    _stage(ctx, "evidence")
    languages = {
        lang.language: float(lang.percentage)
        for lang in db.scalars(select(RepositoryLanguage).where(RepositoryLanguage.repository_id == repo.id))
    }
    repo_files = list(
        db.execute(
            select(RepositoryFile.path, RepositoryFile.category).where(
                RepositoryFile.repository_id == repo.id, RepositoryFile.is_excluded.is_(False)
            )
        )
    )
    sheet = extract_facts(
        repo, repo.metadata_record, languages, declared, files, deps, arch, commit, [(p, c) for p, c in repo_files]
    )

    base = versioning.latest_completed(db, repo.id, exclude_id=version.id)
    base_analysis = db.get(CodeAnalysis, base.analysis_id) if base and base.analysis_id else None
    diff = changed_files(base_analysis.file_manifest if base_analysis else None, analysis.record.file_manifest)
    version.base_version_id = base.id if base else None
    version.analysis_id = analysis.record.id
    version.graph_version_id = graph_version.id
    version.commit_sha = commit
    version.changed_files = {
        **diff,
        "base_version": base.version_number if base else None,
        "base_commit": base.commit_sha if base else None,
    }
    db.commit()

    warnings: list[str] = list(analysis.record.warnings[:20])
    if analysis.record.limits_hit:
        warnings.append("Analysis limits reached: " + ", ".join(analysis.record.limits_hit))
    try:
        provider = get_provider(settings)
    except ValueError as exc:
        provider = None
        warnings.append(str(exc))

    # -- Stage 4: sections (each committed; existing ones from an earlier attempt are kept) -------
    base_sections = {}
    if base:
        base_sections = {
            s.section_key: s
            for s in db.scalars(select(DocumentationSection).where(DocumentationSection.version_id == base.id))
        }
    existing = {
        s.section_key: s
        for s in db.scalars(select(DocumentationSection).where(DocumentationSection.version_id == version.id))
    }
    regenerated = reused = 0
    any_partial = any(s.status == "partial" for s in existing.values())
    for position, (key, title, _subs) in enumerate(SECTIONS):
        if key in existing:
            reused += existing[key].status == "reused"
            regenerated += existing[key].status != "reused"
            continue  # completed by an earlier attempt of this job
        _stage(ctx, f"section: {title}")
        planned = plan_section(key, sheet, provider)
        prior = base_sections.get(key)
        if prior and prior.input_hash == planned[3] and prior.status in ("succeeded", "reused", "skipped"):
            versioning.copy_section(db, version, prior, position, commit)
            reused += 1
        else:
            result = generate_section(key, sheet, provider, settings.llm_max_tokens, planned)
            versioning.persist_section(db, version, result, position, commit)
            any_partial = any_partial or result.status == "partial"
            if result.error:
                warnings.append(f"{result.title}: {result.error}")
            regenerated += 1
        db.commit()
        if ctx is not None:
            ctx.save_checkpoint(sections_done=[*ctx.checkpoint.get("sections_done", []), key])

    _stage(ctx, "markdown")
    version.sections_regenerated = regenerated
    version.sections_reused = reused
    version.generator = provider.name if provider else STATIC_GENERATOR
    version.markdown = render_markdown(
        repo.full_name, commit, version.version_number, version.generator, versioning.sections_payload(db, version.id)
    )
    version.warnings = warnings[:50]
    version.status = "partial" if any_partial else "succeeded"
    version.finished_at = datetime.now(UTC)
    db.commit()
    return {
        "version_id": version.id,
        "status": version.status,
        "graph_version_id": graph_version.id,
        "files_analysed": analysis.record.files_analysed,
        "files_reused": analysis.record.files_reused,
        "sections_regenerated": regenerated,
        "sections_reused": reused,
    }
