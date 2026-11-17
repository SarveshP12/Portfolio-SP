"""documentation_generation_service — evidence-backed documentation sections.

Each section is produced in two layers:

1. Static layer (always): claims assembled directly from facts. Tables (API
   reference, data models, dependencies, environment variables) and
   engineering commands come only from this layer.
2. Narrative layer (optional, when an LLM provider is configured): the model
   receives *only* the section's fact sheet (never raw source files) and must
   return claims that cite fact IDs. `validate_llm_claims` drops any claim
   that cites unknown facts or states numbers absent from its cited facts,
   and downgrades claims supported only by the README/GitHub description to
   "inferred".

Classifications: verified (implementation evidence), inferred (reasoned from
evidence or author-stated text), missing (looked for, not found),
unverifiable (stated somewhere, not confirmed by code).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from app.intelligence.diagram_generation_service import build_diagrams
from app.intelligence.evidence_extraction_service import Fact, FactSheet
from app.llm.base import LLMError, LLMProvider

PROMPT_VERSION = 1
MAX_PROMPT_FACTS = 260
STATIC_GENERATOR = "static-analysis"

SECTIONS: list[tuple[str, str, list[tuple[str, str]]]] = [
    (
        "overview",
        "Project overview",
        [
            ("purpose", "Purpose"),
            ("problem", "Problem being solved"),
            ("core_functionality", "Core functionality"),
            ("target_users", "Target users"),
            ("capabilities", "Major capabilities"),
        ],
    ),
    (
        "architecture",
        "Technical architecture",
        [
            ("summary", "Summary"),
            ("frontend", "Frontend architecture"),
            ("backend", "Backend architecture"),
            ("database", "Database architecture"),
            ("integrations", "External integrations"),
            ("security", "Authentication and authorisation"),
            ("background", "Background processing"),
            ("infrastructure", "Infrastructure"),
        ],
    ),
    (
        "codebase",
        "Codebase documentation",
        [
            ("directories", "Directory structure"),
            ("modules", "Important modules"),
            ("symbols", "Key classes and functions"),
            ("api", "API reference"),
            ("data_models", "Data models"),
            ("dependencies", "Dependencies"),
        ],
    ),
    (
        "engineering",
        "Engineering documentation",
        [
            ("installation", "Installation"),
            ("configuration", "Configuration"),
            ("environment", "Environment variables"),
            ("testing", "Testing"),
            ("build", "Build"),
            ("deployment", "Deployment"),
            ("ci", "CI/CD pipelines"),
        ],
    ),
    (
        "ai_ml",
        "AI/ML documentation",
        [
            ("datasets", "Dataset information"),
            ("preprocessing", "Preprocessing"),
            ("features", "Feature engineering"),
            ("model_architecture", "Model architecture"),
            ("training", "Training pipeline"),
            ("evaluation", "Evaluation methodology"),
            ("inference", "Inference pipeline"),
            ("limitations", "Model limitations"),
        ],
    ),
    (
        "diagrams",
        "Architecture and database diagrams",
        [
            ("architecture", "Architecture diagram"),
            ("database", "Database diagram"),
            ("api_flow", "Request flow"),
        ],
    ),
]
SECTION_TITLES = {k: t for k, t, _ in SECTIONS}
SUBSECTION_TITLES = {k: dict(subs) for k, _, subs in SECTIONS}
# Subsections the LLM may write narrative claims for.
NARRATIVE = {
    "overview": ["purpose", "problem", "core_functionality", "target_users", "capabilities"],
    "architecture": [
        "summary",
        "frontend",
        "backend",
        "database",
        "integrations",
        "security",
        "background",
        "infrastructure",
    ],
    "codebase": ["directories", "modules"],
    "ai_ml": [
        "datasets",
        "preprocessing",
        "features",
        "model_architecture",
        "training",
        "evaluation",
        "inference",
        "limitations",
    ],
}
FEATURE_CALLS = ("get_dummies", "PolynomialFeatures", "TfidfVectorizer", "CountVectorizer", "PCA", "OneHotEncoder")
DEPLOY_RUN = re.compile(
    r"deploy|vercel|netlify|flyctl|fly deploy|docker push|gcloud|aws |kubectl|heroku|railway|"
    r"firebase deploy|wrangler",
    re.I,
)


@dataclass
class Claim:
    subsection: str
    text: str
    classification: str
    confidence: str
    facts: list[Fact]
    kind: str = "statement"
    data: dict[str, Any] = field(default_factory=dict)
    origin: str = "analysis"


@dataclass
class SectionResult:
    key: str
    title: str
    status: str
    generator: str
    input_hash: str
    claims: list[Claim]
    source_files: list[str]
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


def _c(
    sub: str, text: str, cls: str, conf: str, facts: list[Fact] | None = None, kind: str = "statement", **data: Any
) -> Claim:
    return Claim(sub, text, cls, conf, list(facts or []), kind, data)


def _missing(sub: str, text: str) -> Claim:
    return Claim(sub, text, "missing", "high", [], "statement", {})


def _names(facts: list[Fact], key: str = "name") -> list[str]:
    return list(dict.fromkeys(str(f.data.get(key)) for f in facts if f.data.get(key)))


def _techs(sheet: FactSheet, *categories: str) -> list[Fact]:
    return [f for f in sheet.topic("technology") if f.data.get("category") in categories]


def _dep_fact(sheet: FactSheet, tech_name: str) -> Fact | None:
    return next((f for f in sheet.topic("dependency") if (f.data.get("tech") or {}).get("name") == tech_name), None)


# ---------------------------------------------------------------------------
# Static builders
# ---------------------------------------------------------------------------


def _overview(sheet: FactSheet) -> list[Claim]:
    out: list[Claim] = []
    desc = [f for f in sheet.topic("metadata") if f.symbol == "description"]
    readme = [f for f in sheet.topic("readme") if not f.text.startswith('README states: "Heading:')]
    readme_body = [f for f in readme if "Heading:" not in f.text]
    if desc:
        out.append(
            _c(
                "purpose",
                f"The repository describes itself as: {desc[0].text.split(': ', 1)[1]}",
                "inferred",
                "medium",
                desc,
            )
        )
    if readme_body:
        out.append(
            _c(
                "purpose",
                f"The README introduces the project as: {readme_body[0].text.split(': ', 1)[1]}",
                "inferred",
                "medium",
                readme_body[:1],
            )
        )
    if not desc and not readme_body:
        out.append(_missing("purpose", "Neither a GitHub description nor a README introduction was found."))
    out.append(_missing("problem", "The problem being solved is not stated in a form static analysis can verify."))

    eps = sheet.topic("endpoint")
    if eps:
        sample = ", ".join(f"{f.data['method']} {f.data['route']}" for f in eps[:6])
        files = len({f.path for f in eps})
        out.append(
            _c(
                "core_functionality",
                f"Exposes {len(eps)} HTTP endpoint(s) across {files} file(s), e.g. {sample}.",
                "verified",
                "high",
                eps[:8],
            )
        )
    comps = [f for f in sheet.topic("symbol") if f.data.get("kind") == "component"]
    if comps:
        out.append(
            _c(
                "core_functionality",
                "Defines user-interface components including " + ", ".join(f"`{f.symbol}`" for f in comps[:6]) + ".",
                "verified",
                "high",
                comps[:6],
            )
        )
    ents = sheet.topic("entity")
    if ents:
        out.append(
            _c(
                "core_functionality",
                f"Models {len(ents)} persistent data entit{'y' if len(ents) == 1 else 'ies'}: "
                + ", ".join(f"`{f.data['name']}`" for f in ents[:8])
                + ".",
                "verified",
                "high",
                ents[:8],
            )
        )
    clis = [f for f in sheet.topic("pyproject", "entry_point") if "console" in f.text or "CLI" in f.text]
    if clis:
        out.append(_c("core_functionality", "Provides command-line entry points.", "verified", "high", clis[:4]))
    if not (eps or comps or ents or clis):
        out.append(
            _missing(
                "core_functionality",
                "No HTTP endpoints, UI components, data models or CLI entry points "
                "were detected in the analysed files.",
            )
        )
    out.append(_missing("target_users", "Target users are not stated in a form static analysis can verify."))

    for t in _techs(sheet, "ai_ml", "integration", "database"):
        dep = _dep_fact(sheet, t.data["name"])
        if dep:
            out.append(
                _c(
                    "capabilities",
                    f"Uses {t.data['name']} ({t.data['category'].replace('_', '/')}), imported "
                    f"in {dep.data.get('files')} file(s).",
                    "verified",
                    "high",
                    [t, dep],
                )
            )
        else:
            out.append(
                _c(
                    "capabilities",
                    f"Declares {t.data['name']} ({t.data['category'].replace('_', '/')}); no "
                    "import of it was found in analysed source files.",
                    "inferred",
                    "medium",
                    [t],
                )
            )
    for kind, label in (
        ("auth", "Implements authentication/authorisation logic."),
        ("background_task", "Runs background or scheduled work."),
    ):
        facts = sheet.topic(kind)
        if facts:
            out.append(_c("capabilities", label, "verified", "high", facts[:4]))
    return out


def _architecture(sheet: FactSheet) -> list[Claim]:
    out: list[Claim] = []
    layers = sheet.topic("layers")
    if layers:
        out.append(_c("summary", layers[0].text + ".", "verified", "high", layers))
    stack = _techs(sheet, "frontend", "backend", "database", "orm")
    if stack:
        out.append(_c("summary", "Detected stack: " + ", ".join(_names(stack)) + ".", "verified", "high", stack[:10]))

    fe = _techs(sheet, "frontend", "styling", "mobile")
    layer_counts = (layers[0].data.get("layers") if layers else {}) or {}
    if fe or layer_counts.get("frontend"):
        if fe:
            out.append(
                _c("frontend", "Frontend technologies: " + ", ".join(_names(fe)) + ".", "verified", "high", fe[:8])
            )
        dirs = [f for f in sheet.topic("directory") if (f.data.get("layers") or {}).get("frontend")]
        for d in dirs[:5]:
            out.append(_c("frontend", d.text + ".", "verified", "high", [d]))
    else:
        out.append(_missing("frontend", "No frontend code was detected."))

    be = _techs(sheet, "backend")
    eps = sheet.topic("endpoint")
    if be or eps:
        if be:
            out.append(
                _c("backend", "Backend technologies: " + ", ".join(_names(be)) + ".", "verified", "high", be[:8])
            )
        by_fw: dict[str, list[Fact]] = defaultdict(list)
        for f in eps:
            by_fw[str(f.data.get("framework"))].append(f)
        for fw, facts in by_fw.items():
            out.append(
                _c("backend", f"{len(facts)} HTTP endpoint(s) are declared using {fw}.", "verified", "high", facts[:6])
            )
        entries = sheet.topic("app_entry")
        if entries:
            out.append(
                _c(
                    "backend",
                    "Application entry points: " + "; ".join(f"{f.path}" for f in entries[:5]) + ".",
                    "verified",
                    "high",
                    entries[:5],
                )
            )
    else:
        out.append(_missing("backend", "No backend framework or HTTP endpoints were detected."))

    db_t = _techs(sheet, "database", "orm")
    ents = sheet.topic("entity")
    migs = sheet.topic("migration")
    if db_t:
        out.append(_c("database", "Data technologies: " + ", ".join(_names(db_t)) + ".", "verified", "high", db_t[:8]))
    if ents:
        out.append(
            _c(
                "database",
                f"{len(ents)} data entit{'y is' if len(ents) == 1 else 'ies are'} defined in code or schema files.",
                "verified",
                "high",
                ents[:8],
            )
        )
    for m in migs[:4]:
        out.append(_c("database", m.text + ".", "verified", "high", [m]))
    access: dict[str, list[Fact]] = defaultdict(list)
    for f in sheet.topic("data_access"):
        access[str(f.data.get("target"))].append(f)
    for target, facts in sorted(access.items(), key=lambda kv: -len(kv[1]))[:10]:
        reads = sum(1 for f in facts if f.data.get("op") == "read")
        writes = len(facts) - reads
        out.append(
            _c(
                "database",
                f"`{target}` is read at {reads} and written at {writes} call site(s).",
                "verified",
                "high",
                facts[:4],
            )
        )
    if not (db_t or ents or migs or access):
        out.append(_missing("database", "No database technology, schema or data access code was detected."))

    services = sheet.topic("external_service")
    for s in services:
        out.append(_c("integrations", s.text + ".", "verified", "high", [s]))
    if not services:
        out.append(_missing("integrations", "No external service integrations were detected."))

    auth = sheet.topic("auth")
    by_file: dict[str, list[Fact]] = defaultdict(list)
    for f in auth:
        by_file[f.path or "?"].append(f)
    for path, facts in list(by_file.items())[:10]:
        out.append(
            _c(
                "security",
                f"Authentication-related code in {path}: " + "; ".join(f.text.split(" (")[0] for f in facts[:3]) + ".",
                "verified",
                "high",
                facts[:3],
            )
        )
    if not auth:
        out.append(_missing("security", "No authentication or authorisation code was detected in analysed files."))

    bg = sheet.topic("background_task")
    for f in bg[:10]:
        out.append(_c("background", f.text + ".", "verified", "high", [f]))
    if not bg:
        out.append(_missing("background", "No background jobs, task queues or schedulers were detected."))

    infra = sheet.topic("deployment_file") + [f for f in sheet.topic("docker") if f.data.get("kind") in ("from", "cmd")]
    for f in infra[:10]:
        out.append(_c("infrastructure", f.text + ".", "verified", "high", [f]))
    wf = [f for f in sheet.topic("ci") if f.data.get("kind") == "workflow_name"]
    if wf:
        out.append(
            _c(
                "infrastructure",
                "CI workflows: " + ", ".join(f'"{f.data["value"]}"' for f in wf) + ".",
                "verified",
                "high",
                wf[:6],
            )
        )
    if not infra and not wf:
        out.append(_missing("infrastructure", "No deployment, container or CI configuration was found."))
    return out


def _codebase(sheet: FactSheet) -> list[Claim]:
    out: list[Claim] = []
    for d in sheet.topic("directory"):
        out.append(
            _c(
                "directories",
                d.text + ".",
                "verified",
                "high",
                [d],
                kind="directory",
                path=d.path,
                files=d.data.get("files"),
                layers=d.data.get("layers"),
            )
        )
    for m in sheet.topic("important_module"):
        out.append(_c("modules", m.text + ".", "verified", "high", [m], kind="module", path=m.path))
    if not sheet.topic("important_module"):
        out.append(_missing("modules", "No internal import relationships were resolved between analysed files."))
    for s in sheet.topic("symbol"):
        out.append(
            _c(
                "symbols",
                s.text + ".",
                "verified",
                "high",
                [s],
                kind="symbol",
                symbol=s.symbol,
                symbol_kind=s.data.get("kind"),
                path=s.path,
                start=s.start,
                end=s.end,
            )
        )
    for e in sheet.topic("endpoint"):
        out.append(
            _c(
                "api",
                e.text + ".",
                "verified",
                "high",
                [e],
                kind="endpoint",
                method=e.data.get("method"),
                route=e.data.get("route"),
                framework=e.data.get("framework"),
                handler=e.symbol,
                path=e.path,
                line=e.start,
            )
        )
    for a in sheet.topic("api_definition"):
        out.append(_c("api", a.text + ".", "verified", "high", [a]))
    if not sheet.topic("endpoint", "api_definition"):
        out.append(_missing("api", "No HTTP endpoints or API definition files were detected."))
    for e in sheet.topic("entity", "schema"):
        out.append(
            _c(
                "data_models",
                e.text + ".",
                "verified",
                "high",
                [e],
                kind="entity",
                name=e.data.get("name"),
                table=e.data.get("table"),
                orm=e.data.get("orm"),
                fields=e.data.get("fields", [])[:30],
                path=e.path,
                start=e.start,
                end=e.end,
            )
        )
    if not sheet.topic("entity", "schema"):
        out.append(_missing("data_models", "No data models or schemas were detected."))
    for d in sheet.topic("dependency"):
        tech = d.data.get("tech") or {}
        out.append(
            _c(
                "dependencies",
                d.text + ".",
                "verified",
                "high",
                [d],
                kind="dependency",
                name=d.data.get("name"),
                ecosystem=d.data.get("ecosystem"),
                version=d.data.get("version"),
                dependency_type=d.data.get("dependency_type"),
                files=d.data.get("files"),
                category=tech.get("category"),
                technology=tech.get("name"),
            )
        )
    for d in sheet.topic("dependency_unused"):
        out.append(
            _c(
                "dependencies",
                d.text + ".",
                "verified",
                "medium",
                [d],
                kind="dependency",
                name=d.data.get("name"),
                ecosystem=d.data.get("ecosystem"),
                version=d.data.get("version"),
                dependency_type=d.data.get("dependency_type"),
                files=0,
            )
        )
    return out


def _engineering(sheet: FactSheet) -> list[Claim]:
    out: list[Claim] = []
    manifests = sheet.topic("manifest")
    scripts = sheet.topic("script")
    for m in manifests:
        name = (m.path or "").rsplit("/", 1)[-1].lower()
        folder = (m.path or "").rsplit("/", 1)[0] if "/" in (m.path or "") else "."
        cmd, ev = None, [m]
        if name == "package.json":
            for lock, tool in (
                ("pnpm-lock.yaml", "pnpm install"),
                ("yarn.lock", "yarn install"),
                ("bun.lockb", "bun install"),
                ("bun.lock", "bun install"),
                ("package-lock.json", "npm ci"),
            ):
                lf = next(
                    (f for f in sheet.topic("lockfile") if f.path == (lock if folder == "." else f"{folder}/{lock}")),
                    None,
                )
                if lf:
                    cmd, ev = tool, [m, lf]
                    break
            cmd = cmd or "npm install"
        elif name.startswith("requirements") and name.endswith(".txt"):
            cmd = f"pip install -r {m.path}"
        elif name == "pyproject.toml":
            tools = {f.data.get("name") for f in sheet.topic("pyproject") if f.path == m.path}
            uv = next((f for f in sheet.topic("lockfile") if (f.path or "").endswith("uv.lock")), None)
            if uv:
                cmd, ev = "uv sync", [m, uv]
            elif "poetry" in tools:
                cmd = "poetry install"
            else:
                cmd = "pip install -e ."
        elif name == "pipfile":
            cmd = "pipenv install"
        elif name == "go.mod":
            cmd = "go mod download"
        elif name == "cargo.toml":
            cmd = "cargo build"
        if cmd:
            where = "" if folder == "." else f" (in `{folder}/`)"
            out.append(
                _c(
                    "installation",
                    f"Install dependencies with `{cmd}`{where}.",
                    "inferred",
                    "high",
                    ev,
                    kind="command",
                    command=cmd,
                    cwd=folder,
                )
            )
    for e in sheet.topic("package_config", "pyproject"):
        if e.data.get("kind") == "engine":
            out.append(_c("installation", e.text + ".", "verified", "high", [e]))
    if not manifests:
        out.append(
            _missing("installation", "No dependency manifest was found, so installation steps cannot be derived.")
        )

    cfg = sheet.topic("config_file") + sheet.topic("settings")
    for f in cfg[:20]:
        out.append(_c("configuration", f.text + ".", "verified", "high", [f]))
    if not cfg:
        out.append(_missing("configuration", "No configuration files were identified."))

    env: dict[str, list[Fact]] = defaultdict(list)
    for f in sheet.topic("env_var"):
        env[str(f.data["name"])].append(f)
    for name, facts in sorted(env.items()):
        hows = sorted({str(f.data.get("how")) for f in facts})
        out.append(
            _c(
                "environment",
                f"`{name}` — {', '.join(hows)} ({len(facts)} reference(s)).",
                "verified",
                "high",
                facts[:3],
                kind="env_var",
                name=name,
                sources=hows,
                references=len(facts),
            )
        )
    if not env:
        out.append(_missing("environment", "No environment variable usage was detected."))

    tests = sheet.topic("test")
    frameworks = _techs(sheet, "testing")
    if frameworks:
        out.append(
            _c("testing", "Test tooling: " + ", ".join(_names(frameworks)) + ".", "verified", "high", frameworks[:6])
        )
    if tests:
        total = sum(int(f.data.get("count") or 0) for f in tests)
        out.append(
            _c("testing", f"{len(tests)} test file(s) define {total} test case(s).", "verified", "high", tests[:6])
        )
    for s in scripts:
        if str(s.data.get("name")).startswith(("test", "e2e")):
            out.append(
                _c(
                    "testing",
                    f"Run tests with `npm run {s.data['name']}` ({s.data['value']}).",
                    "verified",
                    "high",
                    [s],
                    kind="command",
                    command=f"npm run {s.data['name']}",
                )
            )
    py_test = [f for f in sheet.topic("pyproject") if f.data.get("name") == "pytest"]
    if py_test or any(f.data.get("name") == "pytest" for f in frameworks):
        out.append(
            _c(
                "testing",
                "Run Python tests with `pytest`.",
                "inferred",
                "high",
                (py_test or frameworks)[:2],
                kind="command",
                command="pytest",
            )
        )
    if not (tests or frameworks):
        out.append(_missing("testing", "No tests or test tooling were detected."))

    builds = [
        s
        for s in scripts
        if str(s.data.get("name")) in ("build", "compile", "dist", "bundle")
        or str(s.data.get("name")).startswith("build")
    ]
    for s in builds:
        out.append(
            _c(
                "build",
                f"Build with `npm run {s.data['name']}` ({s.data['value']}).",
                "verified",
                "high",
                [s],
                kind="command",
                command=f"npm run {s.data['name']}",
            )
        )
    for s in scripts:
        if s.data.get("name") in ("dev", "start", "serve", "preview"):
            out.append(
                _c(
                    "build",
                    f"`npm run {s.data['name']}` runs `{s.data['value']}`.",
                    "verified",
                    "high",
                    [s],
                    kind="command",
                    command=f"npm run {s.data['name']}",
                )
            )
    docker = [f for f in sheet.topic("docker") if f.data.get("kind") in ("from", "cmd", "entrypoint", "expose")]
    for f in docker[:8]:
        out.append(_c("build", f.text + ".", "verified", "high", [f]))
    backend = [f for f in sheet.topic("pyproject") if f.data.get("kind") == "build_backend"]
    for f in backend:
        out.append(_c("build", f.text + ".", "verified", "high", [f]))
    for f in sheet.topic("make_target")[:10]:
        out.append(
            _c("build", f.text + ".", "verified", "high", [f], kind="command", command=f"make {f.data.get('value')}")
        )
    if not (builds or docker or backend or sheet.topic("make_target") or scripts):
        out.append(_missing("build", "No build scripts or build configuration were found."))

    deploy = sheet.topic("deployment_file")
    deploy_steps = [
        f
        for f in sheet.topic("ci")
        if f.data.get("kind") in ("run", "uses") and DEPLOY_RUN.search(str(f.data.get("value")))
    ]
    for f in deploy[:10]:
        out.append(_c("deployment", f.text + ".", "verified", "high", [f]))
    for f in deploy_steps[:10]:
        out.append(_c("deployment", f.text + ".", "verified", "high", [f]))
    if not deploy and not deploy_steps:
        out.append(_missing("deployment", "No deployment configuration or deployment steps were found."))

    by_wf: dict[str, list[Fact]] = defaultdict(list)
    for f in sheet.topic("ci"):
        by_wf[f.path or "?"].append(f)
    for path, facts in by_wf.items():
        name = next((f.data["value"] for f in facts if f.data.get("kind") == "workflow_name"), path)
        trig = [f.data["value"] for f in facts if f.data.get("kind") == "trigger"]
        jobs = [f.data["value"] for f in facts if f.data.get("kind") == "job"]
        cited = [f for f in facts if f.data.get("kind") in ("workflow_name", "trigger", "job")][:8]
        out.append(
            _c(
                "ci",
                f'Workflow "{name}" ({path}) runs on {", ".join(trig) or "unspecified triggers"} with '
                f"job(s) {', '.join(jobs) or 'none parsed'}.",
                "verified",
                "high",
                cited or facts[:1],
                kind="workflow",
                path=path,
                triggers=trig,
                jobs=jobs,
            )
        )
    if not by_wf:
        out.append(_missing("ci", "No CI/CD workflow definitions were found."))
    return out


def ai_ml_applicable(sheet: FactSheet) -> bool:
    return bool(sheet.topic("ml_framework", "ml_model", "ml_training", "ml_inference", "ml_dataset"))


def _ai_ml(sheet: FactSheet) -> list[Claim]:
    out: list[Claim] = []

    def group(sub: str, facts: list[Fact], missing_text: str) -> None:
        for f in facts[:12]:
            out.append(_c(sub, f.text + ".", "verified", "high", [f]))
        if not facts:
            out.append(_missing(sub, missing_text))

    pre = sheet.topic("ml_preprocessing")
    feats = [f for f in pre if any(k in f.text for k in FEATURE_CALLS)]
    group(
        "datasets",
        sheet.topic("ml_dataset"),
        "No dataset loading code was detected; dataset provenance is not documented.",
    )
    group("preprocessing", [f for f in pre if f not in feats], "No preprocessing steps were detected.")
    group("features", feats, "No explicit feature-engineering steps were detected.")
    group(
        "model_architecture",
        sheet.topic("ml_model") + sheet.topic("ml_framework")[:6],
        "No model definition was detected.",
    )
    group("training", sheet.topic("ml_training") + sheet.topic("ml_artifact"), "No training code was detected.")
    group(
        "evaluation",
        sheet.topic("ml_evaluation"),
        "No evaluation metrics are computed in the analysed code, so model quality cannot be verified from the repository.",
    )
    group("inference", sheet.topic("ml_inference"), "No inference code was detected.")
    out.append(_missing("limitations", "Model limitations are not documented in the analysed files."))
    return out


def _diagrams(sheet: FactSheet) -> list[Claim]:
    """Deterministic Mermaid diagrams; each cites the facts it was drawn from."""
    out: list[Claim] = []
    for d in build_diagrams(sheet):
        if d["mermaid"] and d["facts"]:
            out.append(
                _c(
                    d["subsection"],
                    d["title"],
                    "verified",
                    "high",
                    d["facts"][:12],
                    kind="diagram",
                    mermaid=d["mermaid"],
                    format="mermaid",
                    facts_used=len(d["facts"]),
                )
            )
        else:
            out.append(_missing(d["subsection"], f"Not enough evidence to draw: {d['title'].lower()}."))
    return out


BUILDERS = {
    "overview": _overview,
    "architecture": _architecture,
    "codebase": _codebase,
    "engineering": _engineering,
    "ai_ml": _ai_ml,
    "diagrams": _diagrams,
}


# ---------------------------------------------------------------------------
# LLM narrative layer
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You write technical documentation for a software repository from a fact sheet produced by \
static analysis. You cannot see the source code; the facts are your only knowledge of it.

Rules:
- Every claim must cite one or more fact IDs from the fact sheet in evidence_ids. Claims you cannot support with a fact must not be written.
- Do not state numbers, metrics, versions, counts or performance figures unless they appear verbatim in a cited fact.
- Do not invent features, users, deployments, results or intentions. If the facts do not establish something, leave it out; gaps are recorded separately.
- classification: "verified" only when a cited code/config/manifest/structure fact directly shows it; "inferred" for reasonable conclusions drawn from several facts, or for anything that rests on README/GitHub description text (author-stated, not proven by code); "unverifiable" when the README/description asserts something no code fact confirms.
- confidence: high, medium or low, reflecting how directly the cited facts support the claim.
- Write clear, specific sentences a senior engineer would find useful. One idea per claim. Use backticks for code identifiers and paths.
- Only use the subsection keys you are given."""


def _schema(keys: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "subsections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "key": {"type": "string", "enum": keys},
                        "claims": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "text": {"type": "string"},
                                    "classification": {
                                        "type": "string",
                                        "enum": ["verified", "inferred", "unverifiable"],
                                    },
                                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                                },
                                "required": ["text", "classification", "confidence", "evidence_ids"],
                                "additionalProperties": False,
                            },
                        },
                    },
                    "required": ["key", "claims"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["subsections"],
        "additionalProperties": False,
    }


GUIDANCE = {
    "purpose": "What the project is for, in one or two sentences.",
    "problem": "The problem it addresses, only as far as facts support it.",
    "core_functionality": "What the code actually does (endpoints, UI, data, jobs).",
    "target_users": "Who it is for — usually only README-supported, so classify as inferred or leave out.",
    "capabilities": "Major capabilities shown by code and integrations.",
    "summary": "How the system is put together end to end.",
    "frontend": "Frontend structure and technologies.",
    "backend": "Backend structure, frameworks, request handling.",
    "database": "Storage technologies, entities and how code reads/writes them.",
    "integrations": "External services and what they are used for.",
    "security": "Authentication and authorisation mechanisms.",
    "background": "Background jobs, queues, schedulers.",
    "infrastructure": "Containers, deployment targets, CI.",
    "directories": "What each major directory is responsible for.",
    "modules": "The most central modules and their roles.",
    "datasets": "Datasets used and how they are loaded.",
    "preprocessing": "Preprocessing steps.",
    "features": "Feature engineering.",
    "model_architecture": "Model architecture.",
    "training": "Training pipeline.",
    "evaluation": "Evaluation methodology.",
    "inference": "How predictions are produced and served.",
    "limitations": "Limitations evident from the facts (e.g. missing evaluation) — cite the facts.",
}
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?%?")


def validate_llm_claims(
    raw: dict[str, Any], allowed: dict[str, Fact], keys: list[str]
) -> tuple[list[Claim], list[str]]:
    claims: list[Claim] = []
    dropped_evidence = dropped_numbers = downgraded = 0
    for sub in raw.get("subsections", []) if isinstance(raw, dict) else []:
        key = sub.get("key")
        if key not in keys:
            continue
        for c in sub.get("claims", [])[:20]:
            text = str(c.get("text", "")).strip()[:600]
            facts = [allowed[i] for i in dict.fromkeys(c.get("evidence_ids") or []) if i in allowed]
            if not text or not facts:
                dropped_evidence += 1
                continue
            cited_text = " ".join(f.text for f in facts)
            if any(n.rstrip("%") not in cited_text for n in NUMBER.findall(text)):
                dropped_numbers += 1
                continue
            cls = (
                c.get("classification")
                if c.get("classification") in ("verified", "inferred", "unverifiable")
                else "inferred"
            )
            conf = c.get("confidence") if c.get("confidence") in ("high", "medium", "low") else "medium"
            if {f.source for f in facts} <= {"readme", "metadata"}:
                if cls == "verified":
                    cls, downgraded = "inferred", downgraded + 1
                if conf == "high":
                    conf = "medium"
            claims.append(Claim(key, text, cls, conf, facts, "statement", {}, "llm"))
    warnings = []
    if dropped_evidence:
        warnings.append(f"{dropped_evidence} model claim(s) dropped: no valid evidence cited.")
    if dropped_numbers:
        warnings.append(f"{dropped_numbers} model claim(s) dropped: stated numbers not present in cited evidence.")
    if downgraded:
        warnings.append(f"{downgraded} model claim(s) downgraded to inferred: supported only by README/description.")
    return claims, warnings


# ---------------------------------------------------------------------------
# Section generation
# ---------------------------------------------------------------------------


def _relevant_facts(claims: list[Claim], sheet: FactSheet, key: str) -> list[Fact]:
    cited = {f.id: f for c in claims for f in c.facts}
    extra_topics = {
        "overview": (
            "metadata",
            "readme",
            "technology",
            "directory",
            "endpoint",
            "entity",
            "external_service",
            "auth",
            "background_task",
            "language",
        ),
        "architecture": (
            "module_dependency",
            "directory",
            "technology",
            "external_service",
            "auth",
            "background_task",
            "deployment_file",
            "ci",
            "entity",
            "endpoint",
            "layers",
            "readme",
            "metadata",
        ),
        "codebase": ("directory", "important_module", "module_dependency", "symbol"),
        "diagrams": ("module_dependency", "external_service", "entity", "endpoint", "data_access"),
        "ai_ml": (
            "ml_framework",
            "ml_model",
            "ml_training",
            "ml_evaluation",
            "ml_inference",
            "ml_dataset",
            "ml_preprocessing",
            "ml_artifact",
            "readme",
        ),
    }.get(key, ())
    for f in sheet.topic(*extra_topics):
        cited.setdefault(f.id, f)
    return list(cited.values())[:MAX_PROMPT_FACTS]


def section_input_hash(key: str, facts: list[Fact], generator: str) -> str:
    payload = json.dumps([key, PROMPT_VERSION, generator, sorted((f.id, f.text) for f in facts)], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def plan_section(key: str, sheet: FactSheet, provider: LLMProvider | None) -> tuple[list[Claim], list[Fact], str, str]:
    """Static claims, the facts the section depends on, its generator label and input hash."""
    static = BUILDERS[key](sheet)
    facts = _relevant_facts(static, sheet, key)
    generator = provider.name if (provider and key in NARRATIVE) else STATIC_GENERATOR
    return static, facts, generator, section_input_hash(key, facts, generator)


def generate_section(
    key: str,
    sheet: FactSheet,
    provider: LLMProvider | None,
    max_tokens: int,
    planned: tuple[list[Claim], list[Fact], str, str] | None = None,
) -> SectionResult:
    static, facts, generator, input_hash = planned or plan_section(key, sheet, provider)
    title = SECTION_TITLES[key]
    warnings: list[str] = []
    error = None
    status = "succeeded"
    claims = list(static)
    if key == "ai_ml" and not ai_ml_applicable(sheet):
        return SectionResult(
            key,
            title,
            "skipped",
            STATIC_GENERATOR,
            input_hash,
            [_missing("model_architecture", "No machine-learning code was detected.")],
            [],
            [],
        )
    if provider and key in NARRATIVE and facts:
        keys = NARRATIVE[key]
        prompt = json.dumps(
            {
                "repository": sheet.repo_full_name,
                "commit": sheet.commit_sha,
                "section": title,
                "subsections": [
                    {"key": k, "title": SUBSECTION_TITLES[key][k], "guidance": GUIDANCE.get(k, "")} for k in keys
                ],
                "facts": [f.prompt_view() for f in facts],
            },
            ensure_ascii=False,
        )
        try:
            result = provider.generate_json(
                system=SYSTEM_PROMPT, prompt=prompt, schema=_schema(keys), max_tokens=max_tokens
            )
            narrative, v_warnings = validate_llm_claims(result.data, {f.id: f for f in facts}, keys)
            warnings.extend(v_warnings)
            # Narrative claims lead each subsection; a "missing" placeholder is removed when the model
            # supplied evidenced content for that subsection.
            covered = {c.subsection for c in narrative}
            claims = narrative + [c for c in static if not (c.classification == "missing" and c.subsection in covered)]
        except LLMError as exc:
            status, error = "partial", f"Narrative generation failed: {exc}"
            generator = f"{STATIC_GENERATOR} (LLM failed)"
    order = {k: i for i, (k, _) in enumerate(next(s for s in SECTIONS if s[0] == key)[2])}
    claims.sort(key=lambda c: order.get(c.subsection, 99))
    source_files = sorted({f.path for c in claims for f in c.facts if f.path and f.source != "metadata"})
    return SectionResult(key, title, status, generator, input_hash, claims, source_files, warnings, error)


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

BADGE = {
    "verified": "✅ verified",
    "inferred": "🟡 inferred",
    "missing": "⚪ missing",
    "unverifiable": "❔ unverifiable",
}


def evidence_ref(ev: dict[str, Any], repo_full_name: str) -> str:
    path = ev.get("path")
    if not path:
        return "GitHub metadata"
    label = path
    if ev.get("cell") is not None:
        label += f" (cell {ev['cell']})"
    if ev.get("start_line"):
        label += f":{ev['start_line']}" + (
            f"-{ev['end_line']}" if ev.get("end_line") and ev["end_line"] != ev["start_line"] else ""
        )
    sha = ev.get("commit_sha")
    if sha and path not in (".",):
        anchor = ""
        if ev.get("start_line") and ev.get("cell") is None:
            anchor = f"#L{ev['start_line']}" + (
                f"-L{ev['end_line']}" if ev.get("end_line") and ev["end_line"] != ev["start_line"] else ""
            )
        return f"[{label}](https://github.com/{repo_full_name}/blob/{sha}/{path}{anchor})"
    return label


def render_markdown(
    repo_full_name: str, commit_sha: str | None, version_number: int, generator: str, sections: list[dict[str, Any]]
) -> str:
    lines = [
        f"# {repo_full_name} — technical documentation",
        "",
        f"Version {version_number} · commit `{(commit_sha or '')[:12]}` · generated by {generator}",
        "",
        "Every statement cites repository evidence. Legend: " + " · ".join(BADGE.values()),
        "",
    ]
    for s in sections:
        if s["status"] == "skipped":
            continue
        lines += [f"## {s['title']}", ""]
        by_sub: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for c in s["claims"]:
            by_sub[c["subsection_key"]].append(c)
        for sub_key, sub_title in SUBSECTION_TITLES[s["key"]].items():
            if sub_key not in by_sub:
                continue
            lines += [f"### {sub_title}", ""]
            for c in by_sub[sub_key]:
                refs = ", ".join(evidence_ref(e, repo_full_name) for e in c["evidence"][:4])
                if c.get("kind") == "diagram" and (c.get("data") or {}).get("mermaid"):
                    lines += [
                        f"**{c['text']}** — *{BADGE[c['classification']]}*",
                        "",
                        "```mermaid",
                        c["data"]["mermaid"],
                        "```",
                        "",
                        f"Drawn from: {refs}",
                        "",
                    ]
                    continue
                lines.append(
                    f"- {c['text']} — *{BADGE[c['classification']]}, {c['confidence']} confidence*"
                    + (f" — {refs}" if refs else "")
                )
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"
