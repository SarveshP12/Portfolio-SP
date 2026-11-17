"""Public project assistant endpoint (answers only from approved, published sources)."""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assistant.service import answer
from app.config import Settings, get_settings
from app.db import get_db
from app.llm.factory import get_provider

router = APIRouter(prefix="/public", tags=["public"])
SLUG = r"^[a-z0-9][a-z0-9-]{0,99}$"
RATE_LIMIT = 10  # questions per client per window (the model call costs money)
RATE_WINDOW_SECONDS = 60.0

_hits: dict[str, deque[float]] = {}
_lock = threading.Lock()


def _rate_limited(key: str) -> bool:
    now = time.monotonic()
    with _lock:
        q = _hits.setdefault(key, deque())
        while q and now - q[0] > RATE_WINDOW_SECONDS:
            q.popleft()
        if len(q) >= RATE_LIMIT:
            return True
        q.append(now)
        if len(_hits) > 10_000:
            _hits.clear()
        return False


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.post("/projects/{slug}/ask")
def ask(
    slug: str,
    body: Question,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if not re.match(SLUG, slug):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid project slug.")
    client = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else "unknown"
    )
    if _rate_limited(client):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many questions; try again in a minute.")
    response.headers["Cache-Control"] = "no-store"
    try:
        provider = get_provider(settings)
    except ValueError:
        provider = None
    return answer(db, settings, slug, body.question.strip(), provider)
