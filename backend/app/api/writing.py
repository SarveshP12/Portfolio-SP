"""Writing entries: LinkedIn posts (and Medium stories) entered in the admin and shown on the site.

LinkedIn has no feed this site may read, so each post is added by hand: its link plus the short
text shown on the card. Only links to the platform's own hosts are accepted, query strings and
fragments (tracking parameters) are dropped, and the public route returns an explicit allowlist of
fields for visible entries only.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.serializers import iso
from app.db import get_db
from app.models import WritingEntry
from app.security.auth import Principal, current_principal, require_admin

router = APIRouter(tags=["writing"])
public_router = APIRouter(prefix="/public", tags=["public"])

Platform = Literal["linkedin", "medium"]
Category = Literal["ai", "ml", "cv", "software", "research", "personal"]

MAX_PUBLIC_ENTRIES = 100
MAX_TAGS = 8
PLATFORM_HOSTS: dict[str, tuple[str, ...]] = {
    "linkedin": ("linkedin.com", "www.linkedin.com"),
    "medium": ("medium.com",),  # plus any *.medium.com subdomain
}
PUBLIC_FIELDS = (
    "id",
    "platform",
    "url",
    "title",
    "excerpt",
    "category",
    "tags",
    "published_on",
    "cover_image_url",
    "reading_minutes",
    "featured",
)


def _https(value: str, max_length: int) -> str:
    value = value.strip()
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or len(value) > max_length:
        raise ValueError("Must be an https:// link.")
    return value


def _host_allowed(platform: str, host: str) -> bool:
    if platform == "medium" and host.endswith(".medium.com"):
        return True
    return host in PLATFORM_HOSTS[platform]


def normalise_post_url(platform: str, value: str) -> str:
    """Canonical post link: https, the platform's own host, no query string or fragment."""
    parts = urlsplit(_https(value, 500))
    host = (parts.hostname or "").lower()
    if not _host_allowed(platform, host):
        label = "LinkedIn" if platform == "linkedin" else "Medium"
        raise ValueError(f"Not a {label} link.")
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https", host, path, "", ""))


def _clean_tags(values: list[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        tag = " ".join(v.strip().lstrip("#").split())[:40]
        if tag and tag.lower() not in (t.lower() for t in out):
            out.append(tag)
    return out[:MAX_TAGS]


class EntryFields(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    excerpt: str | None = Field(None, max_length=600)
    category: Category | None = None
    tags: list[str] | None = Field(None, max_length=30)
    published_on: date | None = None
    cover_image_url: str | None = Field(None, max_length=1000)
    reading_minutes: int | None = Field(None, ge=1, le=120)
    featured: bool | None = None
    is_visible: bool | None = None

    @field_validator("title", "excerpt")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str] | None) -> list[str] | None:
        return _clean_tags(v) if v is not None else None

    @field_validator("cover_image_url")
    @classmethod
    def _cover(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return _https(v, 1000)

    @field_validator("published_on")
    @classmethod
    def _not_future(cls, v: date | None) -> date | None:
        if v is not None and v > date.today():
            raise ValueError("A published post cannot be dated in the future.")
        return v


class EntryIn(EntryFields):
    platform: Platform
    url: str = Field(min_length=1, max_length=2000)
    title: str = Field(min_length=1, max_length=200)
    category: Category
    published_on: date

    @model_validator(mode="after")
    def _url(self) -> EntryIn:
        self.url = normalise_post_url(self.platform, self.url)
        if not self.title:
            raise ValueError("Title is required.")
        return self


class EntryUpdate(EntryFields):
    platform: Platform | None = None
    url: str | None = Field(None, min_length=1, max_length=2000)


def serialize(entry: WritingEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "platform": entry.platform,
        "url": entry.url,
        "title": entry.title,
        "excerpt": entry.excerpt,
        "category": entry.category,
        "tags": list(entry.tags or []),
        "published_on": entry.published_on.isoformat(),
        "cover_image_url": entry.cover_image_url,
        "reading_minutes": entry.reading_minutes,
        "featured": entry.featured,
        "is_visible": entry.is_visible,
        "created_at": iso(entry.created_at),
        "updated_at": iso(entry.updated_at),
    }


def _get(db: Session, entry_id: int) -> WritingEntry:
    entry = db.get(WritingEntry, entry_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Writing entry not found.")
    return entry


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "That post is already listed.") from None


@router.get("/writing")
def list_entries(_: Principal = Depends(current_principal), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(select(WritingEntry).order_by(WritingEntry.published_on.desc(), WritingEntry.id.desc())).all()
    return {"entries": [serialize(e) for e in rows]}


@router.post("/writing", status_code=status.HTTP_201_CREATED)
def create_entry(
    body: EntryIn, principal: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if db.scalar(select(WritingEntry.id).where(WritingEntry.url == body.url)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That post is already listed.")
    entry = WritingEntry(
        platform=body.platform,
        url=body.url,
        title=body.title,
        excerpt=body.excerpt or "",
        category=body.category,
        tags=body.tags or [],
        published_on=body.published_on,
        cover_image_url=body.cover_image_url,
        reading_minutes=body.reading_minutes,
        featured=bool(body.featured),
        is_visible=True if body.is_visible is None else body.is_visible,
        created_by_github_user_id=principal.github_user_id,
    )
    db.add(entry)
    _commit(db)
    db.refresh(entry)
    return {"entry": serialize(entry)}


@router.patch("/writing/{entry_id}")
def update_entry(
    entry_id: int, body: EntryUpdate, _: Principal = Depends(require_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    entry = _get(db, entry_id)
    changes = body.model_dump(exclude_unset=True)
    for key in ("title", "category", "published_on", "platform", "url", "featured", "is_visible", "excerpt", "tags"):
        if key in changes and changes[key] is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"{key} cannot be empty.")
    platform = changes.get("platform", entry.platform)
    if "url" in changes or "platform" in changes:
        try:
            changes["url"] = normalise_post_url(platform, changes.get("url", entry.url))
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    for key, value in changes.items():
        setattr(entry, key, value)
    _commit(db)
    db.refresh(entry)
    return {"entry": serialize(entry)}


@router.delete("/writing/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: int, _: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> None:
    db.delete(_get(db, entry_id))
    db.commit()


@public_router.get("/writing")
def public_entries(response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Visible entries only, allowlisted fields only (no visibility flag, author or timestamps)."""
    rows = db.scalars(
        select(WritingEntry)
        .where(WritingEntry.is_visible.is_(True))
        .order_by(WritingEntry.published_on.desc(), WritingEntry.id.desc())
        .limit(MAX_PUBLIC_ENTRIES)
    ).all()
    response.headers["Cache-Control"] = "public, max-age=60"
    return {"entries": [{k: serialize(e)[k] for k in PUBLIC_FIELDS} for e in rows]}
