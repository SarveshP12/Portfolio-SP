"""Structured (JSON-lines) logging.

Only an explicit allowlist of context fields is emitted, and every string is
passed through the secret redactor, so API keys, tokens or prompt text cannot
leak into logs even if a caller passes them by mistake.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from typing import Any

from app.discovery.sensitive import redact

CONTEXT_FIELDS = (
    "job_id",
    "job_type",
    "repository_id",
    "stage",
    "worker_id",
    "attempt",
    "files_processed",
    "files_total",
    "duration_ms",
    "status",
    "provider",
    "model",
    "request_id",
    "input_tokens",
    "output_tokens",
    "stop_reason",
    "error_type",
    "retry_in_s",
    "scan_id",
    "version_id",
    "section",
    "memory_mb",
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": redact(record.getMessage())[:2000],
        }
        for key in CONTEXT_FIELDS:
            value = getattr(record, key, None)
            if value is not None:
                out[key] = redact(value) if isinstance(value, str) else value
        if record.exc_info and record.exc_info[0] is not None:
            out["exc_type"] = record.exc_info[0].__name__
            out["exc"] = redact(self.formatException(record.exc_info))[-4000:]
        return json.dumps(out, default=str)


def configure_logging() -> None:
    fmt = os.environ.get("LOG_FORMAT", "json").lower()
    level = os.environ.get("LOG_LEVEL", "INFO").upper()
    handler = logging.StreamHandler()
    if fmt == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    # The HTTP client logs full request URLs at INFO; keep it quiet.
    quiet_third_party_loggers()


# The Anthropic SDK logs full request bodies (prompts) at DEBUG, and the HTTP clients log URLs at
# INFO. Pin them to WARNING regardless of LOG_LEVEL so prompts and tokens never reach the logs.
NOISY_LOGGERS = ("httpx", "httpx2", "httpcore", "anthropic")


def quiet_third_party_loggers() -> None:
    for name in NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
