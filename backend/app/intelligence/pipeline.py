"""Documentation pipeline: analysis → graph → evidence → sections → markdown."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_sessionmaker
from app.github.client import GitHubError
from app.intelligence import documentation_versioning_service as versioning
from app.intelligence.architecture_analysis_service import build_graph, persist_graph
from app.intelligence.code_analysis_service import analyse_repository, changed_files
from app.intelligence.dependency_analysis_service import analyse_dependencies
from app.intelligence.documentation_generation_service import (
    SECTIONS,
    STATIC_GENERATOR,
    generate_section,
    plan_section,
    render_markdown,
)
from app.intelligence.evidence_extraction_service import extract_facts
from app.llm.factory import get_provider
from app.models import (
    CodeAnalysis,
    DocumentationSection,
    DocumentationVersion,
    GitHubRepository,
    RepositoryDependency,
    RepositoryFile,
    RepositoryLanguage,
    RepositoryScan,
)
from app.security.crypto import TokenCipher, TokenCipherError, get_cipher
from app.services import integrations

log = logging.getLogger("sarvesh_os.docs")


def _safe_error(exc: Exception) -> str:
    if isinstance(exc, GitHubError):
        return f"GitHub API error {exc.status}: {exc.message}"
    if isinstance(exc, (integrations.IntegrationUnavailable, TokenCipherError, versioning.InvalidTransition)):
        return str(exc)
    return f"Internal error during documentation generation ({type(exc).__name__})."


def run_documentation(
    version_id: int,
    *,
    settings: Settings | None = None,
    cipher: TokenCipher | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> None:
    settings = settings or get_settings()
    db = (session_factory or get_sessionmaker())()
    try:
        version = db.get(DocumentationVersion, version_id)
        if version is None or version.status != "queued":
            return
        version.status, version.started_at = "running", datetime.now(UTC)
        db.commit()
        try:
            _execute(db, settings, cipher or get_cipher(), version)
        except Exception as exc:  # noqa: BLE001 - every failure is recorded on the version
            db.rollback()
            log.warning("documentation %s failed: %s", version_id, type(exc).__name__, exc_info=True)
            version = db.get(DocumentationVersion, version_id)
            if version is not None:
                version.status, version.error, version.finished_at = "failed", _safe_error(exc), datetime.now(UTC)
                db.commit()
    finally:
        db.close()


def _execute(db: Session, settings: Settings, cipher: TokenCipher, version: DocumentationVersion) -> None:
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

    with integrations.client_for(db, settings, cipher, repo.integration) as client:
        analysis = analyse_repository(db, settings, client, repo, commit, scan.id)
    files = analysis.files
    declared = list(db.scalars(select(RepositoryDependency).where(RepositoryDependency.repository_id == repo.id)))
    deps = analyse_dependencies(files, declared)
    arch = build_graph(files, deps, settings.analysis_max_graph_symbols)
    persist_graph(db, analysis.record, arch)
    analysis.record.stats = {**analysis.record.stats, "graph": arch.stats}
    analysis.record.status = "succeeded"
    analysis.record.finished_at = datetime.now(UTC)
    db.commit()

    languages = {
        lang.language: float(lang.percentage)
        for lang in db.scalars(select(RepositoryLanguage).where(RepositoryLanguage.repository_id == repo.id))
    }
    repo_files = [
        (p, c)
        for p, c in db.execute(
            select(RepositoryFile.path, RepositoryFile.category).where(
                RepositoryFile.repository_id == repo.id, RepositoryFile.is_excluded.is_(False)
            )
        )
    ]
    sheet = extract_facts(repo, repo.metadata_record, languages, declared, files, deps, arch, commit, repo_files)

    base = versioning.latest_completed(db, repo.id, exclude_id=version.id)
    base_analysis = db.get(CodeAnalysis, base.analysis_id) if base and base.analysis_id else None
    diff = changed_files(base_analysis.file_manifest if base_analysis else None, analysis.record.file_manifest)
    version.base_version_id = base.id if base else None
    version.analysis_id = analysis.record.id
    version.commit_sha = commit
    version.changed_files = {
        **diff,
        "base_version": base.version_number if base else None,
        "base_commit": base.commit_sha if base else None,
    }

    warnings: list[str] = list(analysis.record.warnings[:20])
    if analysis.record.limits_hit:
        warnings.append("Analysis limits reached: " + ", ".join(analysis.record.limits_hit))
    try:
        provider = get_provider(settings)
    except ValueError as exc:
        provider = None
        warnings.append(str(exc))

    base_sections = {}
    if base:
        base_sections = {
            s.section_key: s
            for s in db.scalars(select(DocumentationSection).where(DocumentationSection.version_id == base.id))
        }
    regenerated = reused = 0
    any_partial = False
    for position, (key, _title, _subs) in enumerate(SECTIONS):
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


def maybe_regenerate_after_scan(
    repository_id: int,
    head_sha: str | None,
    settings: Settings | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> None:
    """Called after a successful scan: regenerate docs when they exist and the commit moved."""
    settings = settings or get_settings()
    if not settings.docs_auto_regenerate:
        return
    factory = session_factory or get_sessionmaker()
    with factory() as db:
        repo = db.get(GitHubRepository, repository_id)
        if repo is None or not versioning.should_regenerate_after_scan(db, repo, head_sha):
            return
        try:
            version = versioning.create_version(db, repo, "scan")
        except (versioning.DocumentationBusy, versioning.InvalidTransition):
            return
        version_id = version.id
    run_documentation(version_id, settings=settings, session_factory=session_factory)
