"""Durable background jobs backed by the application's PostgreSQL database.

Why PostgreSQL rather than Redis/Celery: the platform already depends on
PostgreSQL (Supabase); no Redis exists in this deployment. A jobs table with
`SELECT … FOR UPDATE SKIP LOCKED` gives durable, transactional queueing with
no extra infrastructure, and job state lives next to the data it produces.

    queue.py     enqueue / claim / heartbeat / complete / fail+retry / cancel / recover
    context.py   JobContext handed to handlers: stage, progress, checkpoint, cancel & timeout checks
    handlers.py  job types → handler functions (scan, documentation)
    runner.py    executes one claimed job with a heartbeat thread and error classification
    app/worker.py  the worker process (`python -m app.worker`)
"""
