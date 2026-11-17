"""Automatic progress assessment (rules engine, deterministic and explainable).

1. Matching. A feature's terms (admin keywords when given, else the title,
   else the description) are stemmed and weighted by IDF over the repository's own
   vocabulary, so generic words ("data", "service") carry little weight.
   Artifacts — source files, symbols, endpoints, data models, tests, commit
   messages, PR and issue titles — match when they cover enough of that weight.
   Paths the admin lists in `related_paths` always match (strong evidence).

2. Status rules (commit counts never decide completion; no LLM guessing):
   UNABLE_TO_VERIFY  no linked/analysed repository, or only commit/PR text
                     mentions the feature with no code to back it
   COMPLETED         implementation (symbol / endpoint / data model in source)
                     AND tests that match the feature or import its
                     implementation AND CI not failing on the default branch
   IN_PROGRESS       implementation without tests, or tests with failing CI,
                     or recent/open PRs/commits referencing it without code yet
   BLOCKED           an open issue matching the feature is labelled blocked
   PLANNED           no implementation evidence and no activity referencing it

Each assessment stores its signals, a rationale (every reason points at the
evidence it rests on) and the evidence rows themselves.
"""

from __future__ import annotations

import fnmatch
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.intelligence.code_analysis_service import AnalysedFile
from app.intelligence.dependency_analysis_service import DependencyReport
from app.models import GitHubActivity, ProjectFeature

GENERATOR = "rules-v1"
MATCH_THRESHOLD = 0.5
STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "into",
    "onto",
    "that",
    "this",
    "via",
    "using",
    "use",
    "based",
    "add",
    "new",
    "data",
    "system",
    "support",
    "feature",
    "features",
    "module",
    "service",
    "services",
    "app",
    "application",
    "basic",
    "simple",
    "main",
    "core",
    "make",
    "build",
    "implement",
    "implementation",
    "allow",
    "user",
    "users",
    "get",
    "set",
    "update",
    "test",
    "tests",
    "file",
    "files",
    "src",
    "lib",
    "index",
    "utils",
    "util",
    "helper",
    "helpers",
    "page",
    "pages",
    "component",
    "components",
    "api",
    "of",
    "to",
    "in",
    "on",
    "an",
    "a",
    "by",
    "is",
}
BLOCKED_LABELS = ("blocked", "blocker", "on hold", "on-hold")


def stem(token: str) -> str:
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        token = token[:-1]  # fold simple plurals: items → item
    return token[:6] if len(token) >= 6 else token


def terms(text: str | None) -> list[str]:
    if not text:
        return []
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)  # camelCase → camel Case
    out = []
    for raw in re.split(r"[^A-Za-z0-9]+", text.lower()):
        if len(raw) >= 3 and raw not in STOPWORDS and not raw.isdigit():
            out.append(stem(raw))
    return out


@dataclass
class Match:
    kind: str  # file | symbol | endpoint | entity | test | commit | pull_request | issue | workflow_run
    reference: str
    title: str
    score: float
    strength: str
    path: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    commit_sha: str | None = None
    url: str | None = None
    occurred_at: datetime | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Assessment:
    status: str
    confidence: str
    signals: dict[str, Any]
    rationale: list[dict[str, Any]]
    matches: list[Match]
    implementation_files: set[str]


class Vocabulary:
    """IDF over the repository's files (path segments + symbol names)."""

    def __init__(self, files: dict[str, AnalysedFile]) -> None:
        df: Counter[str] = Counter()
        for path, f in files.items():
            toks = set(terms(path))
            for s in f.analysis.get("symbols", []):
                toks.update(terms(s.get("name")))
            df.update(toks)
        self.n = max(1, len(files))
        self.df = df

    def idf(self, t: str) -> float:
        return math.log((self.n + 1) / (self.df.get(t, 0) + 1)) + 1.0


def coverage(feature_terms: list[str], artifact_terms: set[str], vocab: Vocabulary) -> float:
    unique = list(dict.fromkeys(feature_terms))
    if not unique:
        return 0.0
    total = sum(vocab.idf(t) for t in unique)
    hit = sum(vocab.idf(t) for t in unique if t in artifact_terms)
    return hit / total if total else 0.0


def _is_test(path: str, f: AnalysedFile) -> bool:
    return (
        f.category == "test"
        or bool(f.analysis.get("tests"))
        or bool(
            re.search(
                r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]+\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$", path
            )
        )
    )


def _matches_paths(path: str, patterns: list[str]) -> bool:
    for p in patterns:
        p = p.strip().lstrip("./")
        if not p:
            continue
        if fnmatch.fnmatch(path, p) or path == p or path.startswith(p.rstrip("/") + "/"):
            return True
    return False


def assess_feature(
    feature: ProjectFeature,
    files: dict[str, AnalysedFile] | None,
    deps: DependencyReport | None,
    activity: list[GitHubActivity],
    default_branch: str | None,
    recent_days: int,
    now: datetime | None = None,
) -> Assessment:
    now = now or datetime.now(UTC)
    if feature.repository_id is None:
        return Assessment(
            "unable_to_verify",
            "high",
            {"reason": "no_repository"},
            [{"text": "No repository is linked to this feature, so progress cannot be verified from code."}],
            [],
            set(),
        )
    if not files:
        return Assessment(
            "unable_to_verify",
            "high",
            {"reason": "not_analysed"},
            [{"text": "The linked repository has not been analysed yet."}],
            [],
            set(),
        )

    vocab = Vocabulary(files)
    # Admin keywords, when given, define precisely what to look for; otherwise the title does.
    core = [t for k in feature.keywords or [] for t in terms(k)] or terms(feature.title)
    if not core:
        core = terms(feature.description)
    related = list(feature.related_paths or [])
    matches: list[Match] = []

    def score(text_terms: set[str]) -> float:
        return coverage(core, text_terms, vocab)

    impl_files: set[str] = set()
    test_files: set[str] = set()
    for path, f in files.items():
        a = f.analysis
        explicit = _matches_paths(path, related)
        path_terms = set(terms(path))
        is_test = _is_test(path, f)
        file_score = 1.0 if explicit else score(path_terms)
        if is_test:
            test_terms = path_terms | {t for tc in a.get("tests", []) for t in terms(tc.get("name"))}
            s = 1.0 if explicit else score(test_terms)
            if s >= MATCH_THRESHOLD:
                test_files.add(path)
                matches.append(
                    Match(
                        "test",
                        path,
                        path,
                        s,
                        "strong" if explicit or s >= 0.8 else "supporting",
                        path=path,
                        start_line=(a.get("tests") or [{}])[0].get("line"),
                        data={"cases": len(a.get("tests", []))},
                    )
                )
            continue
        if f.category not in ("source", "schema", "api_definition", "migration") and not explicit:
            continue
        file_hit = file_score >= MATCH_THRESHOLD
        for s_ in a.get("symbols", []):
            sym_terms = set(terms(s_.get("qualname"))) | set(terms(s_.get("doc"))) | path_terms
            ss = 1.0 if explicit else score(sym_terms)
            if ss >= MATCH_THRESHOLD and (ss > file_score or explicit or not file_hit or s_["kind"] == "class"):
                impl_files.add(path)
                matches.append(
                    Match(
                        "symbol",
                        f"{path}#{s_['qualname']}",
                        f"{s_['kind']} {s_['qualname']}",
                        ss,
                        "strong" if explicit or ss >= 0.8 else "supporting",
                        path=path,
                        start_line=s_.get("start"),
                        end_line=s_.get("end"),
                    )
                )
        for ep in a.get("endpoints", []):
            es = 1.0 if explicit else score(set(terms(ep.get("path"))) | set(terms(ep.get("handler"))) | path_terms)
            if es >= MATCH_THRESHOLD:
                impl_files.add(path)
                matches.append(
                    Match(
                        "endpoint",
                        f"{ep['method']} {ep['path']}",
                        f"{ep['method']} {ep['path']}",
                        es,
                        "strong",
                        path=path,
                        start_line=ep.get("line"),
                        end_line=ep.get("line"),
                    )
                )
        for en in a.get("entities", []):
            ns = 1.0 if explicit else score(set(terms(en.get("name"))) | set(terms(en.get("table"))))
            if ns >= MATCH_THRESHOLD:
                impl_files.add(path)
                matches.append(
                    Match(
                        "entity",
                        f"{path}#{en['name']}",
                        f"data model {en['name']}",
                        ns,
                        "strong",
                        path=path,
                        start_line=en.get("start"),
                        end_line=en.get("end"),
                    )
                )
        if file_hit and path not in impl_files and (a.get("symbols") or explicit):
            impl_files.add(path)
            matches.append(
                Match(
                    "file",
                    path,
                    path,
                    file_score,
                    "strong" if explicit else "supporting",
                    path=path,
                    start_line=1,
                    end_line=a.get("lines"),
                )
            )

    # Tests that import implementation files cover the feature even without matching names.
    if deps is not None and impl_files:
        for d in deps.internal:
            src = d["source"]
            if d["target"] in impl_files and src in files and _is_test(src, files[src]) and src not in test_files:
                test_files.add(src)
                matches.append(Match("test", src, src, 0.7, "supporting", path=src, data={"imports": d["target"]}))

    recent_cutoff = now - timedelta(days=recent_days)
    ci_runs: list[GitHubActivity] = []
    blocked_issues: list[GitHubActivity] = []
    activity_hits = 0
    recent_activity = 0
    open_prs = 0
    for act in activity:
        if act.activity_type == "workflow_run":
            if not default_branch or act.branch == default_branch:
                ci_runs.append(act)
            continue
        text_terms = set(terms(act.title))
        s = score(text_terms)
        touches = bool(impl_files & set(act.changed_files or []))
        if act.activity_type in ("commit", "pull_request", "pull_request_merged", "issue") and (
            s >= MATCH_THRESHOLD or touches
        ):
            occurred = act.occurred_at if act.occurred_at.tzinfo else act.occurred_at.replace(tzinfo=UTC)
            kind = "pull_request" if act.activity_type.startswith("pull_request") else act.activity_type
            matches.append(
                Match(
                    kind,
                    f"{act.activity_type}:{act.external_id}",
                    act.title or act.external_id,
                    max(s, 0.6 if touches else 0),
                    "supporting" if touches else "weak",
                    commit_sha=act.commit_sha,
                    url=act.url,
                    occurred_at=occurred,
                    data={"state": act.state, "touches_implementation": touches},
                )
            )
            if act.activity_type == "issue":
                labels = [str(lbl).lower() for lbl in (act.data or {}).get("labels", [])]
                if act.state == "open" and any(any(b in lbl for b in BLOCKED_LABELS) for lbl in labels):
                    blocked_issues.append(act)
                continue
            activity_hits += 1
            if occurred >= recent_cutoff:
                recent_activity += 1
            if act.activity_type == "pull_request" and act.state == "open":
                open_prs += 1

    latest_ci = max(ci_runs, key=lambda r: r.occurred_at, default=None)
    ci_ok: bool | None = None
    if latest_ci is not None and latest_ci.state in ("success", "failure", "cancelled", "timed_out"):
        ci_ok = latest_ci.state == "success"
        matches.append(
            Match(
                "workflow_run",
                f"workflow_run:{latest_ci.external_id}",
                latest_ci.title or "CI run",
                1.0,
                "supporting",
                commit_sha=latest_ci.commit_sha,
                url=latest_ci.url,
                occurred_at=latest_ci.occurred_at,
                data={"conclusion": latest_ci.state},
            )
        )

    impl = [m for m in matches if m.kind in ("symbol", "endpoint", "entity", "file")]
    impl_strong = [m for m in impl if m.kind in ("symbol", "endpoint", "entity")]
    tests = [m for m in matches if m.kind == "test"]
    rationale: list[dict[str, Any]] = []

    def why(text: str, refs: list[Match]) -> None:
        rationale.append({"text": text, "evidence": [m.reference for m in refs[:8]]})

    signals = {
        "implementation_symbols": len(impl_strong),
        "implementation_files": len(impl_files),
        "tests": len(tests),
        "activity_references": activity_hits,
        "recent_activity": recent_activity,
        "open_pull_requests": open_prs,
        "ci": None if ci_ok is None else ("passing" if ci_ok else "failing"),
        "blocked_issues": len(blocked_issues),
        "terms": list(dict.fromkeys(core)),
    }

    if blocked_issues:
        why("An open issue referencing this feature is labelled as blocked.", [m for m in matches if m.kind == "issue"])
        status, confidence = "blocked", "medium"
    elif impl_strong and tests:
        why(
            f"Implementation found: {len(impl_strong)} symbol(s)/endpoint(s)/model(s) "
            f"across {len(impl_files)} file(s).",
            impl_strong,
        )
        why(f"{len(tests)} test file(s) cover it (matching names or importing the implementation).", tests)
        if ci_ok is False:
            why(
                "The latest CI run on the default branch failed, so completion is not confirmed.",
                [m for m in matches if m.kind == "workflow_run"],
            )
            status, confidence = "in_progress", "high"
        else:
            if ci_ok:
                why("The latest CI run on the default branch passed.", [m for m in matches if m.kind == "workflow_run"])
            else:
                why("No CI results are available; tests exist but were not observed passing.", [])
            status = "completed"
            confidence = "high" if ci_ok and len(impl_strong) >= 2 else "medium"
    elif impl_strong:
        why(
            f"Implementation found ({len(impl_strong)} symbol(s)/endpoint(s)/model(s)) but no tests cover it yet.",
            impl_strong,
        )
        status, confidence = "in_progress", "medium"
    elif impl:
        why("Files whose names match the feature exist, but no matching symbols, endpoints or models were found.", impl)
        status, confidence = "in_progress", "low"
    elif recent_activity or open_prs:
        why(
            "Recent commits or pull requests reference this feature, but no implementation was found in the "
            "analysed code yet.",
            [m for m in matches if m.kind in ("commit", "pull_request")],
        )
        status, confidence = "in_progress", "low"
    elif activity_hits:
        why(
            "Only commit or pull-request text mentions this feature; no code backs it, so it cannot be verified.",
            [m for m in matches if m.kind in ("commit", "pull_request")],
        )
        status, confidence = "unable_to_verify", "low"
    else:
        why("No implementation, tests or development activity referencing this feature were found.", [])
        status, confidence = "planned", "medium"
    return Assessment(status, confidence, signals, rationale, matches, impl_files)
