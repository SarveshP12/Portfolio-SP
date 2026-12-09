"""FastAPI application (modular monolith).

Run locally:  uvicorn app.main:app --reload --port 8000
The Next.js app proxies /api/backend/* to this service.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import (
    activity,
    assistant,
    auth,
    documentation,
    graph,
    jobs,
    progress,
    public,
    repositories,
    webhooks,
    writing,
)
from app.config import get_settings
from app.db import get_engine, get_sessionmaker
from app.jobs.handlers import reconcile_orphans
from app.logging_config import configure_logging
from app.security.proxy import request_allowed

configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        # Jobs are recovered by workers; here we only fail records no job will ever resume.
        with get_sessionmaker()() as db:
            reconcile_orphans(db, get_settings())
    except Exception:  # noqa: BLE001 - DB may be unmigrated; /health reports it
        logging.getLogger("sarvesh_os").warning("Could not check for stale jobs (is the database migrated?)")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    is_prod = settings.environment == "production"
    app = FastAPI(
        title="SARVESH PATIL backend",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/openapi.json",
    )
    # No CORS middleware on purpose: the browser only reaches this API
    # same-origin through the Next.js proxy.
    if is_prod and not settings.proxy_shared_secret:
        logging.getLogger("sarvesh_os").warning(
            "PROXY_SHARED_SECRET is not set: the API accepts direct requests and trusts X-Forwarded-For"
        )

    @app.middleware("http")
    async def require_proxy(request: Request, call_next):
        if not request_allowed(request, get_settings()):
            return JSONResponse({"detail": "Not found."}, status_code=404)
        return await call_next(request)

    app.include_router(auth.router)
    app.include_router(auth.integration_router)
    app.include_router(repositories.router)
    app.include_router(webhooks.router)
    app.include_router(public.router)
    app.include_router(documentation.router)
    app.include_router(jobs.router)
    app.include_router(graph.router)
    app.include_router(activity.router)
    app.include_router(activity.public_router)
    app.include_router(progress.router)
    app.include_router(progress.public_router)
    app.include_router(assistant.router)
    app.include_router(writing.router)
    app.include_router(writing.public_router)

    @app.get("/health", tags=["health"])
    def health() -> dict:
        db_ok = True
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:  # noqa: BLE001
            db_ok = False
        return {
            "status": "ok" if db_ok else "degraded",
            "database": db_ok,
            "github_oauth_configured": settings.github_configured,
            "webhooks_configured": bool(settings.github_webhook_secret),
            "encryption_configured": bool(settings.token_encryption_key),
        }

    return app


app = create_app()
