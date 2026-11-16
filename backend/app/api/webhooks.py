"""POST /webhooks/github — signature-verified, idempotent by delivery ID."""

from __future__ import annotations

import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import GitHubWebhookDelivery
from app.security.webhooks import verify_signature
from app.services.sync import run_scan
from app.services.webhooks import handle_event

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
MAX_WEBHOOK_BYTES = 5 * 1024 * 1024


@router.post("/github")
async def github_webhook(
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    if not settings.github_webhook_secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Webhook secret not configured.")
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_WEBHOOK_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Payload too large.")
    body = await request.body()
    if len(body) > MAX_WEBHOOK_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Payload too large.")
    if not verify_signature(settings.github_webhook_secret, body, request.headers.get("x-hub-signature-256")):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid signature.")

    event = request.headers.get("x-github-event", "")
    delivery = request.headers.get("x-github-delivery", "")
    if not event or not delivery or len(delivery) > 100:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing GitHub event headers.")
    try:
        payload = json.loads(body)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid payload.")

    record = GitHubWebhookDelivery(
        delivery_id=delivery,
        event=event[:100],
        action=str(payload.get("action"))[:100] if payload.get("action") else None,
        github_repo_id=(payload.get("repository") or {}).get("id")
        if isinstance(payload.get("repository"), dict)
        else None,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"ok": True, "duplicate": True}

    outcome, scan_ids = handle_event(db, event, payload)
    record.outcome = outcome[:200]
    db.commit()
    for scan_id in scan_ids:
        background.add_task(run_scan, scan_id)
    return {"ok": True, "outcome": outcome}
