"""Progress assessment runs and the human approval workflow."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_sessionmaker
from app.intelligence.code_analysis_service import analyse_repository, load_analysis
from app.intelligence.dependency_analysis_service import analyse_dependencies
from app.models import (
    CodeAnalysis,
    FeatureEvidence,
    GitHubActivity,
    GitHubRepository,
    ProgressApprovalRecord,
    ProgressAssessment,
    ProjectFeature,
    RepositoryDependency,
    RepositoryScan,
)
from app.progress.assessment import GENERATOR, assess_feature
from app.security.crypto import get_cipher
from app.services import integrations

MAX_EVIDENCE_PER_KIND = 25


class ProgressError(Exception):
    pass


def _github_url(
    repo: GitHubRepository | None, path: str | None, sha: str | None, start: int | None, end: int | None
) -> str | None:
    if repo is None or not path or not sha:
        return None
    anchor = f"#L{start}" + (f"-L{end}" if end and end != start else "") if start else ""
    return f"https://github.com/{repo.full_name}/blob/{sha}/{path}{anchor}"


def run_progress(
    repository_id: int | None,
    *,
    feature_ids: list[int] | None = None,
    trigger: str = "manual",
    changed_files: list[str] | None = None,
    settings: Settings | None = None,
    session_factory: Callable[[], Session] | None = None,
    ctx: Any = None,
) -> dict[str, Any]:
    """Assess the features of one repository (or the given features). Proposes statuses; never approves them."""
    settings = settings or get_settings()
    db = (session_factory or get_sessionmaker())()
    try:
        q = select(ProjectFeature)
        if feature_ids:
            q = q.where(ProjectFeature.id.in_(feature_ids))
        elif repository_id is not None:
            q = q.where(ProjectFeature.repository_id == repository_id)
        features = list(db.scalars(q.order_by(ProjectFeature.id)))
        by_repo: dict[int | None, list[ProjectFeature]] = {}
        for f in features:
            by_repo.setdefault(f.repository_id, []).append(f)
        summary: dict[str, Any] = {"assessed": 0, "changed": [], "affected": [], "statuses": {}}
        for repo_id, group in by_repo.items():
            repo = db.get(GitHubRepository, repo_id) if repo_id else None
            files = deps = None
            commit = analysis_id = None
            activity: list[GitHubActivity] = []
            if repo is not None:
                if ctx is not None:
                    ctx.stage(f"progress: analysing {repo.full_name}")
                analysis = _current_analysis(db, settings, repo, ctx)
                if analysis is not None:
                    files, commit, analysis_id = analysis.files, analysis.record.commit_sha, analysis.record.id
                    deps = analyse_dependencies(
                        files,
                        list(
                            db.scalars(
                                select(RepositoryDependency).where(RepositoryDependency.repository_id == repo.id)
                            )
                        ),
                    )
                cutoff = datetime.now(UTC) - timedelta(days=settings.activity_full_sync_days)
                activity = list(
                    db.scalars(
                        select(GitHubActivity).where(
                            GitHubActivity.repository_id == repo.id, GitHubActivity.occurred_at >= cutoff
                        )
                    )
                )
            for feature in group:
                result = assess_feature(
                    feature, files, deps, activity, repo.default_branch if repo else None, settings.progress_recent_days
                )
                affected = sorted(result.implementation_files & set(changed_files or []))
                record = ProgressAssessment(
                    feature_id=feature.id,
                    repository_id=repo_id,
                    commit_sha=commit,
                    analysis_id=analysis_id,
                    suggested_status=result.status,
                    confidence=result.confidence,
                    signals=result.signals,
                    rationale=result.rationale,
                    trigger=trigger,
                    generator=GENERATOR,
                    affected_by=affected[:100],
                )
                db.add(record)
                db.flush()
                db.execute(
                    delete(FeatureEvidence).where(
                        FeatureEvidence.feature_id == feature.id, FeatureEvidence.origin == "auto"
                    )
                )
                per_kind: dict[str, int] = {}
                for m in sorted(result.matches, key=lambda m: -m.score):
                    if per_kind.get(m.kind, 0) >= MAX_EVIDENCE_PER_KIND:
                        continue
                    per_kind[m.kind] = per_kind.get(m.kind, 0) + 1
                    db.add(
                        FeatureEvidence(
                            feature_id=feature.id,
                            assessment_id=record.id,
                            kind=m.kind,
                            reference=m.reference[:500],
                            title=(m.title or "")[:300],
                            url=m.url or _github_url(repo, m.path, commit, m.start_line, m.end_line),
                            commit_sha=m.commit_sha or (commit if m.path else None),
                            start_line=m.start_line,
                            end_line=m.end_line,
                            strength=m.strength,
                            origin="auto",
                            data={
                                **m.data,
                                "score": round(m.score, 2),
                                "path": m.path,
                                "occurred_at": m.occurred_at.isoformat() if m.occurred_at else None,
                            },
                        )
                    )
                previous = feature.suggested_status
                feature.suggested_status = result.status
                feature.suggested_at = datetime.now(UTC)
                summary["assessed"] += 1
                summary["statuses"][result.status] = summary["statuses"].get(result.status, 0) + 1
                if previous != result.status:
                    summary["changed"].append(feature.id)
                if affected:
                    summary["affected"].append(feature.id)
            db.commit()
        return summary
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _current_analysis(db: Session, settings: Settings, repo: GitHubRepository, ctx: Any):  # noqa: ANN202
    """Analysis at the latest scanned commit: reuse it if present, otherwise run an incremental analysis."""
    scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id, RepositoryScan.status == "succeeded")
        .order_by(RepositoryScan.finished_at.desc(), RepositoryScan.id.desc())
        .limit(1)
    )
    if scan is None or not scan.commit_sha:
        return None
    existing = db.scalar(
        select(CodeAnalysis)
        .where(
            CodeAnalysis.repository_id == repo.id,
            CodeAnalysis.commit_sha == scan.commit_sha,
            CodeAnalysis.status == "succeeded",
        )
        .order_by(CodeAnalysis.id.desc())
        .limit(1)
    )
    if existing is not None:
        return load_analysis(db, existing)
    with integrations.client_for(db, settings, get_cipher(), repo.integration) as client:
        result = analyse_repository(db, settings, client, repo, scan.commit_sha, scan.id, ctx=ctx)
    result.record.status = "succeeded"
    result.record.finished_at = datetime.now(UTC)
    db.commit()
    return result


# -- human verification ----------------------------------------------------------------------


def _record(
    db: Session,
    feature: ProjectFeature,
    action: str,
    actor: str,
    previous: str | None,
    new: str | None,
    note: str | None = None,
) -> None:
    latest = db.scalar(
        select(ProgressAssessment.id)
        .where(ProgressAssessment.feature_id == feature.id)
        .order_by(ProgressAssessment.id.desc())
        .limit(1)
    )
    db.add(
        ProgressApprovalRecord(
            feature_id=feature.id,
            assessment_id=latest,
            action=action,
            previous_status=previous,
            new_status=new,
            note=(note or None) and note[:2000],
            actor=actor,
        )
    )


def accept_suggestion(db: Session, feature: ProjectFeature, actor: str, note: str | None = None) -> None:
    if not feature.suggested_status:
        raise ProgressError("There is no suggested status to accept yet.")
    if feature.suggested_status == "blocked" and not feature.blocked_reason:
        feature.blocked_reason = "Blocked issue referenced by the automatic assessment."
    _set_status(db, feature, feature.suggested_status, actor, "accept", note)


def override_status(
    db: Session,
    feature: ProjectFeature,
    status: str,
    actor: str,
    note: str | None,
    completed_on: date | None = None,
    blocked_reason: str | None = None,
) -> None:
    if status == "blocked":
        if not (blocked_reason or note):
            raise ProgressError("Give a reason when marking a feature as blocked.")
        feature.blocked_reason = blocked_reason or note
    if completed_on is not None:
        feature.completed_on = completed_on
    _set_status(db, feature, status, actor, "block" if status == "blocked" else "override", note)


def _set_status(db: Session, feature: ProjectFeature, status: str, actor: str, action: str, note: str | None) -> None:
    previous = feature.approved_status
    if previous == "blocked" and status != "blocked":
        action = "unblock" if action == "override" else action
        feature.blocked_reason = None
    feature.approved_status = status
    feature.approved_at = datetime.now(UTC)
    feature.approved_by = actor
    if status == "completed" and feature.completed_on is None:
        feature.completed_on = datetime.now(UTC).date()
    _record(db, feature, action, actor, previous, status, note)
    db.commit()


def add_note(db: Session, feature: ProjectFeature, actor: str, note: str) -> None:
    feature.manual_notes = (
        f"{feature.manual_notes}\n\n" if feature.manual_notes else ""
    ) + f"[{datetime.now(UTC).date().isoformat()} {actor}] {note.strip()}"
    _record(db, feature, "note", actor, feature.approved_status, feature.approved_status, note)
    db.commit()


def set_completion_date(db: Session, feature: ProjectFeature, actor: str, completed_on: date | None) -> None:
    feature.completed_on = completed_on
    _record(
        db,
        feature,
        "completion_date",
        actor,
        feature.approved_status,
        feature.approved_status,
        f"completion date set to {completed_on.isoformat() if completed_on else 'none'}",
    )
    db.commit()


def add_manual_evidence(
    db: Session, feature: ProjectFeature, actor: str, kind: str, reference: str, title: str | None, url: str | None
) -> FeatureEvidence:
    ev = FeatureEvidence(
        feature_id=feature.id,
        kind=kind,
        reference=reference[:500],
        title=(title or reference)[:300],
        url=url,
        strength="strong",
        origin="admin",
        created_by=actor,
    )
    db.add(ev)
    _record(
        db,
        feature,
        "evidence",
        actor,
        feature.approved_status,
        feature.approved_status,
        f"added {kind} evidence: {reference[:200]}",
    )
    db.commit()
    return ev
