"""code_analysis_service — incremental, batched, resumable static analysis.

Files are fetched by blob SHA, parsed in memory, and only the extracted
structure (symbols, imports, calls, routes, …) is stored in code_files.

* Incremental: a file whose blob SHA and parser version are unchanged since a
  previous analysis is reused without being fetched.
* Batched: files are processed in batches of ANALYSIS_BATCH_SIZE; each batch is
  committed before the next starts, so memory stays bounded and an interrupted
  run resumes from the last committed batch (already-parsed files are simply
  cache hits on the next attempt).
* Limits are configurable (0 = unlimited) and reported, never silent.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.discovery.sensitive import contains_private_key, sensitive_reason
from app.github.client import GitHubClient, GitHubError
from app.intelligence.parsers.registry import parser_for, support_for
from app.models import CodeAnalysis, CodeFile, GitHubRepository, RepositoryFile

log = logging.getLogger("sarvesh_os.analysis")

# Bump when parser output changes so cached analyses are recomputed.
# v2: aliases, var_types, call receivers/kinds, frameworks, multi-language parsers.
PARSER_VERSION = 2

__all__ = [
    "PARSER_VERSION",
    "AnalysedFile",
    "AnalysisResult",
    "analyse_repository",
    "changed_files",
    "load_analysis",
    "parser_for",
    "support_for",
]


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


def _candidates(db: Session, settings: Settings, repo_id: int, limits: set[str]) -> list[RepositoryFile]:
    tree_files = db.scalars(select(RepositoryFile).where(RepositoryFile.repository_id == repo_id)).all()
    out: list[RepositoryFile] = []
    for f in tree_files:
        if f.is_excluded or not f.blob_sha or sensitive_reason(f.path) or parser_for(f.path) is None:
            continue
        if settings.analysis_max_file_bytes and f.size_bytes > settings.analysis_max_file_bytes:
            limits.add("analysis_max_file_bytes")
            continue
        out.append(f)
    out.sort(key=_priority)
    if settings.analysis_max_files and len(out) > settings.analysis_max_files:
        limits.add("analysis_max_files")
        out = out[: settings.analysis_max_files]
    return out


def analyse_repository(
    db: Session,
    settings: Settings,
    client: GitHubClient,
    repo: GitHubRepository,
    commit_sha: str,
    scan_id: int | None,
    *,
    ctx: Any = None,
    record: CodeAnalysis | None = None,
) -> AnalysisResult:
    """Analyse the repository's current file listing. Pass `record` to resume an interrupted analysis."""
    started = datetime.now(UTC)
    if record is None:
        record = CodeAnalysis(
            repository_id=repo.id, scan_id=scan_id, commit_sha=commit_sha, status="running", started_at=started
        )
        db.add(record)
        db.commit()
        if ctx is not None:
            ctx.save_checkpoint(analysis_id=record.id)
    limits: set[str] = set()
    warnings: list[str] = []
    candidates = _candidates(db, settings, repo.id, limits)

    cached = {c.path: c for c in db.scalars(select(CodeFile).where(CodeFile.repository_id == repo.id))}
    to_fetch: list[RepositoryFile] = []
    budget = settings.analysis_max_total_bytes or None
    for f in candidates:
        hit = cached.get(f.path)
        if hit and hit.blob_sha == f.blob_sha and hit.parser_version == PARSER_VERSION:
            continue
        if budget is not None:
            if f.size_bytes > budget:
                limits.add("analysis_max_total_bytes")
                continue
            budget -= f.size_bytes
        to_fetch.append(f)

    total = len(candidates)
    done_before = total - len(to_fetch)
    if ctx is not None:
        ctx.progress(done_before, total)

    def fetch(f: RepositoryFile) -> tuple[RepositoryFile, bytes | None, str | None]:
        try:
            return f, client.get_blob(repo.full_name, f.blob_sha or ""), None
        except GitHubError as exc:
            return f, None, f"{f.path}: fetch failed ({exc.status})"

    fetched_paths: set[str] = set()
    fetched_bytes = 0
    failed = 0
    batch_size = max(1, settings.analysis_batch_size)
    with ThreadPoolExecutor(max_workers=max(1, settings.analysis_fetch_workers)) as pool:
        for start in range(0, len(to_fetch), batch_size):
            batch = to_fetch[start : start + batch_size]
            now = datetime.now(UTC)
            for f, raw, err in pool.map(fetch, batch):
                if raw is None:
                    failed += 1
                    warnings.append(err or f"{f.path}: fetch failed")
                    if err and "(401)" in err:
                        raise GitHubError(401, "GitHub rejected the credentials during analysis")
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
                    log.warning("parser failed", extra={"stage": "analysis", "error_type": type(exc).__name__})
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
                fetched_paths.add(f.path)
            # Durable checkpoint: everything parsed so far survives an interruption.
            record.files_analysed = len(fetched_paths)
            record.bytes_fetched = fetched_bytes
            db.commit()
            if ctx is not None:
                ctx.progress(done_before + start + len(batch), total)

    keep = {f.path for f in candidates}
    stale = [p for p in cached if p not in keep]
    if stale:
        db.execute(delete(CodeFile).where(CodeFile.repository_id == repo.id, CodeFile.path.in_(stale)))
    db.flush()

    by_path = {f.path: f for f in candidates}
    files: dict[str, AnalysedFile] = {}
    for path, row in cached.items():
        if path not in keep or row.blob_sha != (by_path[path].blob_sha or "") or row.parser_version != PARSER_VERSION:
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
    record.stats = _stats(files)
    db.commit()
    return AnalysisResult(record, files)


def load_analysis(db: Session, record: CodeAnalysis) -> AnalysisResult:
    """Rebuild an AnalysisResult from the cache for a completed analysis (used when resuming later stages)."""
    manifest = record.file_manifest or {}
    rows = db.scalars(
        select(CodeFile).where(
            CodeFile.repository_id == record.repository_id, CodeFile.path.in_(list(manifest) or [""])
        )
    ).all()
    meta = {
        f.path: f
        for f in db.scalars(
            select(RepositoryFile).where(
                RepositoryFile.repository_id == record.repository_id, RepositoryFile.path.in_(list(manifest) or [""])
            )
        )
    }
    files = {
        r.path: AnalysedFile(
            r.path,
            r.blob_sha,
            meta[r.path].category if r.path in meta else "source",
            r.language,
            r.size_bytes,
            r.analysis,
            reused=True,
        )
        for r in rows
        if manifest.get(r.path) == r.blob_sha
    }
    return AnalysisResult(record, files)


def _stats(files: dict[str, AnalysedFile]) -> dict[str, Any]:
    by_language: dict[str, int] = {}
    for f in files.values():
        support = support_for(f.path)
        key = support.language if support else (f.analysis.get("parser") or "config")
        by_language[key] = by_language.get(key, 0) + 1
    return {
        "symbols": sum(len(f.analysis.get("symbols", [])) for f in files.values()),
        "endpoints": sum(len(f.analysis.get("endpoints", [])) for f in files.values()),
        "entities": sum(len(f.analysis.get("entities", [])) for f in files.values()),
        "calls": sum(len(f.analysis.get("calls", [])) for f in files.values()),
        "by_parser": _count(f.analysis.get("parser", "?") for f in files.values()),
        "by_language": by_language,
        "parse_errors": sum(1 for f in files.values() if f.analysis.get("errors")),
    }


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
