"""documentation_versioning_service — versions, change detection, reuse, approval.

* Every generation creates a new, numbered version bound to a commit SHA;
  previous versions are never modified (except approval state).
* Changed files are computed from the analysed-file manifests (path → blob SHA)
  of this version and its base version.
* A section whose input fact set (hash) is unchanged since the base version is
  copied rather than regenerated — so a change only regenerates the sections
  it affects.
* Approval flow: draft → approved → published (one published version per
  repository; publishing another supersedes it) — or rejected.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.intelligence.documentation_generation_service import SectionResult
from app.models import (
    DocumentationClaim,
    DocumentationSection,
    DocumentationVersion,
    GitHubRepository,
)


class DocumentationBusy(Exception):
    pass


class InvalidTransition(Exception):
    pass


def create_version(db: Session, repo: GitHubRepository, trigger: str) -> DocumentationVersion:
    if repo.last_successful_sync_at is None:
        raise InvalidTransition("Sync the repository successfully before generating documentation.")
    number = (
        db.scalar(
            select(func.max(DocumentationVersion.version_number)).where(DocumentationVersion.repository_id == repo.id)
        )
        or 0
    ) + 1
    version = DocumentationVersion(repository_id=repo.id, version_number=number, trigger=trigger, status="queued")
    db.add(version)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DocumentationBusy("Documentation generation is already queued or running.") from exc
    return version


def latest_completed(db: Session, repository_id: int, exclude_id: int | None = None) -> DocumentationVersion | None:
    q = select(DocumentationVersion).where(
        DocumentationVersion.repository_id == repository_id,
        DocumentationVersion.status.in_(("succeeded", "partial")),
    )
    if exclude_id is not None:
        q = q.where(DocumentationVersion.id != exclude_id)
    return db.scalar(q.order_by(DocumentationVersion.version_number.desc()).limit(1))


def persist_section(
    db: Session, version: DocumentationVersion, result: SectionResult, position: int, commit_sha: str | None
) -> DocumentationSection:
    section = DocumentationSection(
        version_id=version.id,
        section_key=result.key,
        title=result.title,
        position=position,
        status=result.status,
        generator=result.generator,
        input_hash=result.input_hash,
        source_files=result.source_files[:500],
        warnings=result.warnings[:50],
        error=result.error,
    )
    db.add(section)
    db.flush()
    for i, c in enumerate(result.claims):
        evidence = [f.evidence(commit_sha) for f in c.facts][:12]
        if c.classification in ("verified", "inferred") and not evidence:
            # Defence in depth: a claim without evidence can never be presented as verified/inferred.
            continue
        db.add(
            DocumentationClaim(
                section_id=section.id,
                subsection_key=c.subsection,
                position=i,
                kind=c.kind,
                text=c.text,
                classification=c.classification,
                confidence=c.confidence,
                origin=c.origin,
                data=c.data,
                evidence=evidence,
            )
        )
    return section


def copy_section(
    db: Session, version: DocumentationVersion, base: DocumentationSection, position: int, commit_sha: str | None
) -> DocumentationSection:
    section = DocumentationSection(
        version_id=version.id,
        section_key=base.section_key,
        title=base.title,
        position=position,
        status="skipped" if base.status == "skipped" else "reused",
        generator=base.generator,
        input_hash=base.input_hash,
        source_files=base.source_files,
        reused_from_id=base.id,
        warnings=base.warnings,
        error=None,
    )
    db.add(section)
    db.flush()
    claims = db.scalars(
        select(DocumentationClaim).where(DocumentationClaim.section_id == base.id).order_by(DocumentationClaim.position)
    ).all()
    for c in claims:
        # The section's input facts (paths, symbols, line ranges) are identical, so the evidence is
        # re-pinned to the new commit.
        evidence = [{**e, "commit_sha": commit_sha} for e in c.evidence]
        db.add(
            DocumentationClaim(
                section_id=section.id,
                subsection_key=c.subsection_key,
                position=c.position,
                kind=c.kind,
                text=c.text,
                classification=c.classification,
                confidence=c.confidence,
                origin=c.origin,
                data=c.data,
                evidence=evidence,
            )
        )
    return section


def sections_payload(db: Session, version_id: int) -> list[dict[str, Any]]:
    sections = db.scalars(
        select(DocumentationSection)
        .where(DocumentationSection.version_id == version_id)
        .order_by(DocumentationSection.position)
    ).all()
    ids = [s.id for s in sections]
    claims_by_section: dict[int, list[DocumentationClaim]] = {i: [] for i in ids}
    if ids:
        for c in db.scalars(
            select(DocumentationClaim)
            .where(DocumentationClaim.section_id.in_(ids))
            .order_by(DocumentationClaim.section_id, DocumentationClaim.position)
        ):
            claims_by_section[c.section_id].append(c)
    return [
        {
            "key": s.section_key,
            "title": s.title,
            "status": s.status,
            "generator": s.generator,
            "reused_from_section_id": s.reused_from_id,
            "warnings": s.warnings,
            "error": s.error,
            "source_files": len(s.source_files or []),
            "claims": [
                {
                    "id": c.id,
                    "subsection_key": c.subsection_key,
                    "kind": c.kind,
                    "text": c.text,
                    "classification": c.classification,
                    "confidence": c.confidence,
                    "origin": c.origin,
                    "data": c.data,
                    "evidence": c.evidence,
                }
                for c in claims_by_section[s.id]
            ],
        }
        for s in sections
    ]


# -- approval -----------------------------------------------------------------


def approve(db: Session, version: DocumentationVersion, login: str) -> None:
    if version.status not in ("succeeded", "partial"):
        raise InvalidTransition("Only completed documentation can be approved.")
    if version.approval_status not in ("draft", "rejected"):
        raise InvalidTransition(f"Version is already {version.approval_status}.")
    version.approval_status = "approved"
    version.approved_by = login
    version.approved_at = datetime.now(UTC)
    db.commit()


def publish(db: Session, version: DocumentationVersion) -> None:
    if version.approval_status != "approved":
        raise InvalidTransition("Approve the version before publishing it.")
    db.execute(
        update(DocumentationVersion)
        .where(
            DocumentationVersion.repository_id == version.repository_id,
            DocumentationVersion.approval_status == "published",
        )
        .values(approval_status="superseded")
    )
    db.flush()
    version.approval_status = "published"
    version.published_at = datetime.now(UTC)
    db.commit()


def unpublish(db: Session, version: DocumentationVersion) -> None:
    if version.approval_status != "published":
        raise InvalidTransition("Version is not published.")
    version.approval_status = "approved"
    version.published_at = None
    db.commit()


def reject(db: Session, version: DocumentationVersion) -> None:
    if version.approval_status == "published":
        raise InvalidTransition("Unpublish the version before rejecting it.")
    version.approval_status = "rejected"
    db.commit()


def published_version(db: Session, repository_id: int) -> DocumentationVersion | None:
    return db.scalar(
        select(DocumentationVersion).where(
            DocumentationVersion.repository_id == repository_id, DocumentationVersion.approval_status == "published"
        )
    )


def should_regenerate_after_scan(db: Session, repo: GitHubRepository, head_sha: str | None) -> bool:
    latest = latest_completed(db, repo.id)
    return latest is not None and bool(head_sha) and latest.commit_sha != head_sha


def fail_stale_versions(db: Session, stale_after_minutes: int) -> int:
    cutoff = datetime.now(UTC) - timedelta(minutes=stale_after_minutes)
    stale = db.scalars(
        select(DocumentationVersion).where(
            DocumentationVersion.status.in_(("queued", "running")), DocumentationVersion.created_at < cutoff
        )
    ).all()
    now = datetime.now(UTC)
    for v in stale:
        v.status, v.error, v.finished_at = "failed", "Generation interrupted (server restarted or timed out).", now
    db.commit()
    return len(stale)
