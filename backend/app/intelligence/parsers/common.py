"""Shared FileAnalysis shape and helpers.

A FileAnalysis is a JSON-serialisable dict, persisted in code_files.analysis:

    language, parser, lines, module_doc
    symbols       [{kind, name, qualname, start, end, doc, bases, decorators, params, exported}]
    imports       [{module, names, line, level}]
    calls         [{caller, callee, line}]
    endpoints     [{method, path, handler, framework, line}]
    entities      [{name, table, kind, fields:[{name,type}], start, end}]
    data_access   [{op: read|write, target, via, line, caller}]
    env_vars      [{name, line}]
    external      [{target, via, line}]
    markers       [{kind, detail, line, symbol}]
    tests         [{name, line}]
    errors        [str]

Notebook items additionally carry "cell" (lines are relative to that cell).
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from app.discovery.sensitive import redact

MAX_CALLS = 600
MAX_ITEMS = 400
DOC_CHARS = 240

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")

# Imports that indicate authentication/authorisation code.
AUTH_MODULES = {
    "jwt",
    "jose",
    "passlib",
    "bcrypt",
    "authlib",
    "flask_login",
    "flask_jwt_extended",
    "itsdangerous",
    "oauthlib",
    "firebase_admin.auth",
    "next-auth",
    "@auth/core",
    "jsonwebtoken",
    "bcryptjs",
    "passport",
    "@clerk/nextjs",
    "@clerk/clerk-react",
    "firebase/auth",
    "@supabase/auth-helpers-nextjs",
    "@supabase/ssr",
    "iron-session",
    "lucia",
    "better-auth",
}
AUTH_MODULE_PREFIXES = ("fastapi.security", "django.contrib.auth", "@clerk/", "next-auth/", "@auth/")
BACKGROUND_MODULES = {
    "celery",
    "rq",
    "dramatiq",
    "apscheduler",
    "huey",
    "arq",
    "schedule",
    "bullmq",
    "bull",
    "agenda",
    "node-cron",
    "cron",
    "@vercel/cron",
    "inngest",
    "@trigger.dev/sdk",
}
ML_FRAMEWORKS = {
    "torch",
    "tensorflow",
    "keras",
    "sklearn",
    "xgboost",
    "lightgbm",
    "catboost",
    "transformers",
    "jax",
    "ultralytics",
    "sentence_transformers",
    "@tensorflow/tfjs",
    "onnxruntime",
    "onnxruntime-web",
    "onnxruntime-node",
}


def new_analysis(language: str, parser: str) -> dict[str, Any]:
    return {
        "language": language,
        "parser": parser,
        "lines": 0,
        "module_doc": None,
        "symbols": [],
        "imports": [],
        "calls": [],
        "endpoints": [],
        "entities": [],
        "data_access": [],
        "env_vars": [],
        "external": [],
        "markers": [],
        "tests": [],
        "aliases": [],
        "var_types": [],
        "frameworks": [],
        "errors": [],
    }


def first_line(doc: str | None) -> str | None:
    if not doc:
        return None
    line = doc.strip().splitlines()[0].strip() if doc.strip() else ""
    return redact(line[:DOC_CHARS]) or None


def host_of(url: str) -> str | None:
    if not url.startswith(("http://", "https://")):
        return None
    try:
        host = urlsplit(url).hostname
    except ValueError:
        return None
    if not host or host in ("localhost", "127.0.0.1", "0.0.0.0") or host.endswith(".local"):  # noqa: S104
        return None
    return host


ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{1,80}$")


def cap(analysis: dict[str, Any]) -> dict[str, Any]:
    analysis["calls"] = analysis["calls"][:MAX_CALLS]
    for key in (
        "symbols",
        "imports",
        "endpoints",
        "entities",
        "data_access",
        "env_vars",
        "external",
        "markers",
        "tests",
        "aliases",
        "var_types",
        "frameworks",
    ):
        analysis[key] = analysis[key][:MAX_ITEMS]
    return analysis
