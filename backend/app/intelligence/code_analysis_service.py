"""code_analysis_service — incremental, cached static analysis of a repository.

Files are fetched by blob SHA, parsed in memory, and only the extracted
structure (symbols, imports, routes, …) is stored in code_files. A file whose
blob SHA and parser version are unchanged since the last analysis is reused
without being fetched again — that is the change detection the documentation
versioning relies on.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from posixpath import basename
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.discovery.sensitive import contains_private_key, is_env_template, sensitive_reason
from app.github.client import GitHubClient, GitHubError
from app.intelligence.parsers.config_parser import config_parser_for
from app.intelligence.parsers.python_parser import parse_notebook, parse_python
from app.intelligence.parsers.schema_parser import parse_env_template, parse_prisma, parse_sql
from app.intelligence.parsers.ts_parser import parse_typescript
from app.models import CodeAnalysis, CodeFile, GitHubRepository, RepositoryFile

log = logging.getLogger("sarvesh_os.analysis")

# Bump when parser output changes so cached analyses are recomputed.
PARSER_VERSION = 1
JS_EXTS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")


def parser_for(path: str):  # noqa: ANN201
    lower = path.lower()
    name = basename(lower)
    if lower.endswith(".py"):
        return parse_python
    if lower.endswith(".ipynb"):
        return parse_notebook
    if lower.endswith(JS_EXTS) and not lower.endswith((".d.ts", ".min.js")) and ".min." not in name:
        return parse_typescript
    if lower.endswith(".sql"):
        return parse_sql
    if lower.endswith(".prisma"):
        return parse_prisma
    if is_env_template(path):
        return parse_env_template
    return config_parser_for(path)


@dataclass
class AnalysedFile:
    path: str
    blob_sha: str
    category: str
    language: str | None
    size: int
    analysis: dict[str, Any]
    reused: bool


@dataclass
class AnalysisResult:
    record: CodeAnalysis
    files: dict[str, AnalysedFile]


def _priority(f: RepositoryFile) -> tuple[int, int, str]:
    order = {
        "manifest": 0,
        "config": 0,
        "ci": 0,
        "deployment": 0,
        "schema": 1,
        "source": 1,
        "api_definition": 1,
        "migration": 2,
        "test": 3,
    }
    return (order.get(f.category, 2), f.path.count("/"), f.path)


def _decode(raw: bytes) -> str | None:
    if b"\x00" in raw[:8192]:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def analyse_repository(
    db: Session,
    settings: Settings,
    client: GitHubClient,
    repo: GitHubRepository,
    commit_sha: str,
    scan_id: int | None,
) -> AnalysisResult:
    started = datetime.now(UTC)
    record = CodeAnalysis(
        repository_id=repo.id, scan_id=scan_id, commit_sha=commit_sha, status="running", started_at=started
    )
    db.add(record)
    db.flush()

    tree_files = db.scalars(select(RepositoryFile).where(RepositoryFile.repository_id == repo.id)).all()
    limits: set[str] = set()
    warnings: list[str] = []
    candidates: list[RepositoryFile] = []
    for f in tree_files:
        if f.is_excluded or not f.blob_sha or sensitive_reason(f.path) or parser_for(f.path) is None:
            continue
        if f.size_bytes > settings.analysis_max_file_bytes:
            limits.add("analysis_max_file_bytes")
            continue
        candidates.append(f)
    candidates.sort(key=_priority)
    if len(candidates) > settings.analysis_max_files:
        limits.add("analysis_max_files")
        candidates = candidates[: settings.analysis_max_files]

    cached = {c.path: c for c in db.scalars(select(CodeFile).where(CodeFile.repository_id == repo.id))}
    to_fetch: list[RepositoryFile] = []
    budget = settings.analysis_max_total_bytes
    for f in candidates:
        hit = cached.get(f.path)
        if hit and hit.blob_sha == f.blob_sha and hit.parser_version == PARSER_VERSION:
            continue
        if f.size_bytes > budget:
            limits.add("analysis_max_total_bytes")
            continue
        budget -= f.size_bytes
        to_fetch.append(f)

    def fetch(f: RepositoryFile) -> tuple[RepositoryFile, bytes | None, str | None]:
        try:
            return f, client.get_blob(repo.full_name, f.blob_sha or ""), None
        except GitHubError as exc:
            return f, None, f"{f.path}: fetch failed ({exc.status})"

    fetched_bytes = 0
    failed = 0
    with ThreadPoolExecutor(max_workers=max(1, settings.analysis_fetch_workers)) as pool:
        results = list(pool.map(fetch, to_fetch))
    now = datetime.now(UTC)
    for f, raw, err in results:
        if raw is None:
            failed += 1
            warnings.append(err or f"{f.path}: fetch failed")
            continue
        fetched_bytes += len(raw)
        text = _decode(raw)
        del raw
        if text is None:
            continue
        if contains_private_key(text):
            warnings.append(f"{f.path}: skipped (contains private key material)")
            continue
        parser = parser_for(f.path)
        try:
            analysis = parser(f.path, text) if parser else None
        except Exception as exc:  # noqa: BLE001 - a parser bug must not abort the whole analysis
            log.warning("parser failed for %s: %s", f.path, type(exc).__name__)
            analysis = None
            failed += 1
            warnings.append(f"{f.path}: parser error ({type(exc).__name__})")
        del text
        if analysis is None:
            continue
        row = cached.get(f.path) or CodeFile(repository_id=repo.id, path=f.path)
        row.blob_sha = f.blob_sha or ""
        row.language = analysis.get("language")
        row.parser = analysis.get("parser", "unknown")
        row.parser_version = PARSER_VERSION
        row.size_bytes = f.size_bytes
        row.line_count = int(analysis.get("lines") or 0)
        row.analysis = analysis
        row.error = "; ".join(analysis.get("errors", [])[:3]) or None
        row.analysed_at = now
        if f.path not in cached:
            db.add(row)
            cached[f.path] = row

    # Forget cached files that no longer exist (or fell out of scope).
    keep = {f.path for f in candidates}
    stale = [p for p in cached if p not in keep]
    if stale:
        db.execute(delete(CodeFile).where(CodeFile.repository_id == repo.id, CodeFile.path.in_(stale)))
    db.flush()

    by_path = {f.path: f for f in candidates}
    fetched_paths = {f.path for f, raw, _ in results if raw is not None}
    files: dict[str, AnalysedFile] = {}
    for path, row in cached.items():
        if path not in keep or row.blob_sha != (by_path[path].blob_sha or ""):
            continue
        meta = by_path[path]
        files[path] = AnalysedFile(
            path,
            row.blob_sha,
            meta.category,
            row.language,
            meta.size_bytes,
            row.analysis,
            reused=path not in fetched_paths,
        )

    record.files_considered = len(candidates)
    record.files_analysed = sum(1 for f in files.values() if not f.reused)
    record.files_reused = sum(1 for f in files.values() if f.reused)
    record.files_failed = failed
    record.bytes_fetched = fetched_bytes
    record.limits_hit = sorted(limits)
    record.warnings = warnings[:100]
    record.file_manifest = {p: f.blob_sha for p, f in files.items()}
    record.stats = {
        "symbols": sum(len(f.analysis.get("symbols", [])) for f in files.values()),
        "endpoints": sum(len(f.analysis.get("endpoints", [])) for f in files.values()),
        "entities": sum(len(f.analysis.get("entities", [])) for f in files.values()),
        "by_parser": _count(f.analysis.get("parser", "?") for f in files.values()),
        "parse_errors": sum(1 for f in files.values() if f.analysis.get("errors")),
    }
    return AnalysisResult(record, files)


def _count(items: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in items:
        out[item] = out.get(item, 0) + 1
    return out


def changed_files(previous: dict[str, str] | None, current: dict[str, str]) -> dict[str, list[str]]:
    """Diff two {path: blob_sha} manifests."""
    previous = previous or {}
    return {
        "added": sorted(p for p in current if p not in previous),
        "modified": sorted(p for p in current if p in previous and previous[p] != current[p]),
        "removed": sorted(p for p in previous if p not in current),
    }
