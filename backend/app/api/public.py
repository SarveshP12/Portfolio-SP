"""Public, unauthenticated portfolio data.

Only repositories that are public on GitHub, imported, still accessible and
marked `show_on_portfolio` are listed. The response is an explicit allowlist
of fields that GitHub already shows publicly, plus the detected stack names —
no file paths, scan errors, branches, contributors or README text.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.serializers import iso
from app.db import get_db
from app.intelligence import documentation_versioning_service as versioning
from app.models import DocumentationVersion, GitHubRepository, RepositoryLanguage

router = APIRouter(prefix="/public", tags=["public"])

MAX_REPOSITORIES = 50
MAX_TECHNOLOGIES = 12
PUBLIC_TECH_CATEGORIES = ("frontend", "backend", "database", "orm", "ai_ml", "integration", "mobile", "styling")


def _technologies(profile: dict[str, Any] | None) -> list[dict[str, str]]:
    if not profile:
        return []
    out: list[dict[str, str]] = []
    for category in PUBLIC_TECH_CATEGORIES:
        for tech in profile.get("technologies", []):
            if isinstance(tech, dict) and tech.get("category") == category and isinstance(tech.get("name"), str):
                out.append({"name": tech["name"], "category": category})
    return out[:MAX_TECHNOLOGIES]


def _eligible():  # noqa: ANN202
    return select(GitHubRepository).where(
        GitHubRepository.show_on_portfolio.is_(True),
        GitHubRepository.visibility == "public",
        GitHubRepository.is_private.is_(False),
        GitHubRepository.connection_status != "inaccessible",
    )


@router.get("/repositories")
def portfolio_repositories(response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    repos = db.scalars(
        _eligible()
        .order_by(GitHubRepository.pushed_at.desc().nulls_last(), GitHubRepository.id)
        .limit(MAX_REPOSITORIES)
    ).all()

    langs: dict[int, list[dict[str, Any]]] = {}
    if repos:
        rows = db.scalars(
            select(RepositoryLanguage)
            .where(RepositoryLanguage.repository_id.in_([r.id for r in repos]))
            .order_by(RepositoryLanguage.bytes.desc())
        ).all()
        for row in rows:
            bucket = langs.setdefault(row.repository_id, [])
            if len(bucket) < 5:
                bucket.append({"name": row.language, "percentage": float(row.percentage)})

    published = set(
        db.scalars(
            select(DocumentationVersion.repository_id).where(
                DocumentationVersion.approval_status == "published",
                DocumentationVersion.repository_id.in_([r.id for r in repos] or [0]),
            )
        )
    )
    response.headers["Cache-Control"] = "public, max-age=60"
    return {
        "repositories": [
            {
                "id": r.id,
                "name": r.name,
                "full_name": r.full_name,
                "owner_login": r.owner_login,
                "description": r.description,
                "html_url": r.html_url,
                "homepage": (r.metadata_record.homepage if r.metadata_record else None) or None,
                "primary_language": r.primary_language,
                "languages": langs.get(r.id, []),
                "topics": (r.topics or [])[:8],
                "technologies": _technologies(r.metadata_record.profile if r.metadata_record else None),
                "stargazers_count": r.stargazers_count,
                "forks_count": r.forks_count,
                "is_fork": r.is_fork,
                "is_archived": r.is_archived,
                "pushed_at": iso(r.pushed_at),
                "has_documentation": r.id in published,
            }
            for r in repos
        ]
    }


@router.get("/repositories/{repository_id}/documentation")
def published_documentation(repository_id: int, response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    """The approved-and-published documentation of an eligible public repository."""
    repo = db.scalar(_eligible().where(GitHubRepository.id == repository_id))
    version = versioning.published_version(db, repository_id) if repo else None
    if repo is None or version is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No published documentation.")
    response.headers["Cache-Control"] = "public, max-age=60"
    return {
        "repository": {
            "id": repo.id,
            "name": repo.name,
            "full_name": repo.full_name,
            "html_url": repo.html_url,
            "description": repo.description,
        },
        "version": {
            "number": version.version_number,
            "commit_sha": version.commit_sha,
            "generator": version.generator,
            "published_at": iso(version.published_at),
        },
        "sections": [
            {
                **{k: s[k] for k in ("key", "title", "status")},
                "claims": [
                    {
                        k: c[k]
                        for k in ("subsection_key", "kind", "text", "classification", "confidence", "data", "evidence")
                    }
                    for c in s["claims"]
                ],
            }
            for s in versioning.sections_payload(db, version.id)
            if s["status"] != "skipped"
        ],
    }
