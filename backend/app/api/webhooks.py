"""POST /webhooks/github — signature-verified, idempotent by delivery ID."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.jobs.dispatch import dispatch
from app.models import GitHubRepository, GitHubWebhookDelivery
from app.security.auth import Principal, current_principal
from app.security.webhooks import verify_signature
from app.services.webhooks import handle_event

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
MAX_WEBHOOK_BYTES = 5 * 1024 * 1024
ERROR_PREFIX = "error:"
log = logging.getLogger("sarvesh_os.webhooks")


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

    existing = db.get(GitHubWebhookDelivery, delivery)
    if existing is not None and not (existing.outcome or "").startswith(ERROR_PREFIX):
        return {"ok": True, "duplicate": True}
    if existing is None:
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
    else:
        # A redelivery of a delivery that failed earlier (GitHub keeps the delivery id): process it again.
        record = existing
        record.outcome = None
        db.commit()

    try:
        outcome, job_ids = handle_event(db, event, payload, settings)
    except Exception as exc:
        db.rollback()
        failed = db.get(GitHubWebhookDelivery, delivery)
        if failed is not None:
            failed.outcome = f"{ERROR_PREFIX} {type(exc).__name__}"[:200]
            db.commit()
        log.exception("webhook processing failed", extra={"status": event})
        # 500 so GitHub marks the delivery failed; redelivering it from GitHub retries it.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Processing failed; redeliver to retry.") from exc
    record.outcome = outcome[:200]
    db.commit()
    for job_id in job_ids:
        dispatch(background, settings, job_id)
    return {"ok": True, "outcome": outcome}


@router.get("/deliveries")
def recent_deliveries(
    limit: int = Query(50, ge=1, le=200),
    _: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Most recent webhook deliveries with their outcome (admin console; no payloads are stored)."""
    rows = db.scalars(
        select(GitHubWebhookDelivery).order_by(GitHubWebhookDelivery.received_at.desc()).limit(limit)
    ).all()
    gh_ids = {r.github_repo_id for r in rows if r.github_repo_id is not None}
    names = (
        dict(
            db.execute(
                select(GitHubRepository.github_repo_id, GitHubRepository.full_name).where(
                    GitHubRepository.github_repo_id.in_(gh_ids)
                )
            ).all()
        )
        if gh_ids
        else {}
    )
    return {
        "deliveries": [
            {
                "delivery_id": r.delivery_id,
                "event": r.event,
                "action": r.action,
                "repository": names.get(r.github_repo_id) if r.github_repo_id is not None else None,
                "outcome": r.outcome,
                "failed": (r.outcome or "").startswith(ERROR_PREFIX),
                "received_at": r.received_at.isoformat() if r.received_at else None,
            }
            for r in rows
        ]
    }
