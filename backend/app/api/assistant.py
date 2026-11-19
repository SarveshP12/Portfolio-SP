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
from app.security.proxy import client_address

router = APIRouter(prefix="/public", tags=["public"])
SLUG = r"^[a-z0-9][a-z0-9-]{0,99}$"
RATE_LIMIT = 10  # questions per client per window (the model call costs money)
RATE_WINDOW_SECONDS = 60.0

MAX_TRACKED_CLIENTS = 10_000

_hits: dict[str, deque[float]] = {}
_model_calls: deque[float] = deque()
_lock = threading.Lock()


def _rate_limited(key: str) -> bool:
    now = time.monotonic()
    with _lock:
        if key not in _hits and len(_hits) >= MAX_TRACKED_CLIENTS:
            # Evict only clients whose window has expired. Never reset everyone: rotating client
            # addresses must not be a way to wipe the limits of every other client.
            for k in [k for k, q in _hits.items() if not q or now - q[-1] > RATE_WINDOW_SECONDS]:
                del _hits[k]
            if len(_hits) >= MAX_TRACKED_CLIENTS:
                return True  # fail closed while the table is full of active clients
        q = _hits.setdefault(key, deque())
        while q and now - q[0] > RATE_WINDOW_SECONDS:
            q.popleft()
        if len(q) >= RATE_LIMIT:
            return True
        q.append(now)
        return False


def _model_budget(limit: int) -> bool:
    """Site-wide sliding-window budget for model calls (counts only calls actually made)."""
    now = time.monotonic()
    with _lock:
        while _model_calls and now - _model_calls[0] > RATE_WINDOW_SECONDS:
            _model_calls.popleft()
        if len(_model_calls) >= limit:
            return False
        _model_calls.append(now)
        return True


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()
        _model_calls.clear()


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
    client = client_address(request, settings)
    if _rate_limited(client):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many questions; try again in a minute.")
    response.headers["Cache-Control"] = "no-store"
    try:
        provider = get_provider(settings)
    except ValueError:
        provider = None
    limit = settings.assistant_llm_calls_per_minute
    return answer(db, settings, slug, body.question.strip(), provider, model_budget=lambda: _model_budget(limit))
