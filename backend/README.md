# SARVESH.OS backend

FastAPI modular monolith for the private repository console. It handles GitHub sign-in and connection, repository discovery and import, and static repository intelligence. Data lives in Supabase Postgres.

## Setup

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -e ".[dev]"
cp .env.example .env              # then fill it in (see below)
python -m app.migrate             # applies migrations/*.sql to DATABASE_URL
uvicorn app.main:app --reload --port 8000   # API
python -m app.worker                        # background worker (second terminal)
```

Scans, documentation, diagrams, activity syncs and progress assessments run in the worker, not in the API process. For quick local experiments `JOBS_EXECUTION=inline` runs them in the API process instead.

In the repository root, set `BACKEND_URL=http://127.0.0.1:8000` in `.env.local`, run `npm run dev`, and open <http://localhost:3000/admin>.

### GitHub App (recommended)

1. Create the app under GitHub → Settings → Developer settings → GitHub Apps → New.
   - **Callback URL**: `<APP_URL>/api/backend/auth/github/callback`
   - **Webhook URL**: `<APP_URL>/api/backend/webhooks/github`. Set a secret and put it in `GITHUB_WEBHOOK_SECRET`.
   - **Repository permissions**: *Metadata: read*, *Contents: read*; for the activity engine also *Pull requests: read*, *Issues: read* and *Actions: read* (CI results). The backend only ever reads.
   - **Events**: *Push*, *Repository*, and for live activity *Pull request*, *Issues*, *Release*, *Workflow run*. The installation and authorization-revoked events are delivered automatically.
   - "Expire user authorization tokens" may stay on. Refresh is handled.
2. Put the Client ID and a generated client secret in `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET`.
3. **Install** the app on the account and choose the repositories. Only installed repositories, public or private, show up in discovery.

A classic OAuth App also works. Its scopes are coarse, though: set `GITHUB_OAUTH_SCOPES=repo` only if you need private repositories.

### Access control

Signing in with GitHub is also how GitHub gets connected. Roles come from numeric GitHub user IDs, not logins, because logins can be renamed and then claimed by someone else:

| Variable | Role | Can |
| --- | --- | --- |
| `ADMIN_GITHUB_USER_IDS` | admin | connect/disconnect GitHub, discover, import, sync, toggle tracking |
| `VIEWER_GITHUB_USER_IDS` | viewer | read the console |

Any other account is refused. Its token is revoked immediately and nothing is stored.

## Architecture

```
app/
  api/          HTTP routers: auth, repositories, webhooks (+ serializers — never include tokens)
  services/     integrations (token lifecycle), repositories (discovery/import), sync (scan pipeline), webhooks
  discovery/    classifier, sensitive (exclusion + redaction), manifests, python_ast, catalog, profile
  github/       read-only REST client, OAuth (PKCE, refresh, revoke)
  security/     sessions + RBAC + CSRF, Fernet token cipher, webhook HMAC
migrations/     canonical SQL schema (Supabase); app/models.py mirrors it
```

**Scan pipeline** (`services/sync.py`) runs as a durable `scan` job in the worker (see *Background jobs*):

1. Fetch the metadata, languages, branches, tags, releases and contributors.
2. Fetch the recursive git tree and classify every path.
3. Fetch small allowlisted files (manifests, CI, deployment config, API definitions, README), then likely route and entry-point sources.
4. Analyse them statically.
5. Persist the results.

At most one scan per repository can be queued or running at a time; a partial unique index enforces this. A scan interrupted by a worker crash is re-queued and resumed (see below).

## Background jobs

`app/jobs/` is a PostgreSQL-backed queue. There is no Redis or Celery: the database is already the one dependency every deployment has. Job state lives in `jobs` and `job_events`.

| | |
| --- | --- |
| States | `queued → running → completed`, plus `retrying`, `failed` and `cancelled` |
| Claiming | `FOR UPDATE SKIP LOCKED`, so a job runs on exactly one worker. One active job per repository and type (idempotency key). |
| Progress | stage, files processed/total, attempts, worker id, heartbeat, peak memory, start/finish times, error (the stack trace is admin-only, never public) |
| Checkpoints | Analysis commits every `ANALYSIS_BATCH_SIZE` files and records its id; documentation records finished sections. A retried job resumes there, and completed output is kept if a later stage fails. |
| Recovery | A worker that stops heart-beating for `JOB_STALE_SECONDS` has its job re-queued by any other worker (or failed once `JOB_MAX_ATTEMPTS` is used). Ctrl+C / SIGTERM hand running jobs back at the next safe point. |
| Retries | Transient errors back off exponentially (`JOB_BACKOFF_*`); auth and validation errors fail immediately. |
| Limits | `ANALYSIS_MAX_FILES=0` (no cap), `ANALYSIS_BATCH_SIZE`, `ANALYSIS_FETCH_WORKERS`, `ANALYSIS_MAX_TOTAL_BYTES`, `WORKER_CONCURRENCY`, `JOB_TIMEOUT_*_SECONDS` |
| API | `GET /jobs`, `GET /jobs/{id}` (with events), `POST /jobs/{id}/cancel`, `POST /jobs/{id}/retry` (admin only) |

```bash
python -m app.worker --concurrency 4     # run several processes on any host that can reach the database
python -m app.worker --once              # drain the queue, then exit (cron-style)
```

`tests/test_job_recovery.py` hard-kills a real worker process half-way through a 1,500-file repository, starts a new one and checks that it resumes from the last committed batch.

**Repository profile** (`discovery/profile.py`): every technology finding records the file that proves it (`evidence: [{path, via}]`). Sources:

- dependency manifests: `package.json`, `requirements*.txt`, `pyproject.toml` (PEP 621 and Poetry), `Pipfile`, `setup.py` (read via `literal_eval`, never executed), `go.mod`, `Cargo.toml`, `composer.json`, `Gemfile`
- Python AST: imports, FastAPI, Flask and Django routes, entry points
- file conventions: Next.js route handlers and API routes, Go/Rust mains, Dockerfiles, compose services, Procfiles, CI workflows

The README is stored only as a redacted excerpt and is never used for detection.

## Repository analysis and documentation engine

Generate documentation from `/admin` → repository → **Technical documentation**, or call `POST /repositories/{id}/documentation`. The pipeline is in `app/intelligence/`:

| Service | What it does |
| --- | --- |
| `code_analysis_service` | Fetches source files **by blob SHA** and parses them in memory. Only extracted structure is stored (`code_files`); source text never is. Files whose SHA and parser version are unchanged are reused without being fetched. |
| `parsers/` | A registry (`parsers/registry.py`) maps files to parsers, so adding a language means registering one parser. `python_parser` (stdlib `ast`; notebooks cell by cell), `ts_parser` (Tree-sitter JS/TS/JSX/TSX), `treesitter_languages` (Java, Kotlin, Go, Rust, C, C++, C#, PHP, Ruby, Swift), `schema_parser` (SQL DDL, Prisma, `.env` templates, names only), `config_parser` (package scripts, pyproject, Dockerfile, compose, GitHub Actions, Makefile). Broken syntax is reported per file, never raised. |
| `dependency_analysis_service` | Resolves internal imports (Python modules and relative imports, JS relative paths and `@/` / `~/` aliases), maps external imports to declared manifest dependencies, and maps packages and outbound hosts to external services. |
| `architecture_analysis_service` | Builds and persists the knowledge graph (`graph_nodes`, `graph_edges`). Nodes: modules, files, classes, functions, methods, components, endpoints, entities, dependencies, external services. Edges: `contains`, `imports`, `calls`, `depends_on`, `exposes`, `reads_from`, `writes_to`, `inherits_from`. Each one carries the source file and line. |
| `evidence_extraction_service` | Turns analysis into **facts**: short deterministic statements, each pinned to file, symbol, line range and commit. |
| `documentation_generation_service` | Produces overview, architecture, codebase, engineering and AI/ML sections. Static claims are always generated; narrative claims are optional and come from the LLM. |
| `documentation_versioning_service` | Numbered versions per commit, changed-file detection, section reuse, approval and publishing. |

**Language support** (`GET /analysis/languages` returns the live list):

| Level | Languages | What is extracted |
| --- | --- | --- |
| full | Python, JavaScript, TypeScript | symbols, imports with aliases, calls with receiver/type inference, routes (FastAPI, Flask, Django, Next.js, Express…), data access, env vars, tests |
| standard | Java, Kotlin, Go, Rust, C#, PHP, Ruby, Swift | symbols, imports, inheritance, calls, routes for the main framework (Spring, Ktor, net/http/Gin, Actix/Axum, ASP.NET Core, Laravel, Sinatra/Rails, Vapor), env vars, tests |
| partial | C, C++ | symbols, includes, calls, env vars, tests; no routes; cross-file calls resolve by unique name only |

**Call graph** (`call_graph.py`): every call site is stored in `call_sites` with caller, callee, file and line, resolution method, confidence and analysis version.

- *High*: same-file definitions, imports and aliases, module attributes (including `from pkg import module`), `self`/`super()`, constructors and decorators.
- *Medium*: receiver types inferred from assignments or annotations, inherited methods, callbacks, override dispatch.
- *Unresolved*: `getattr`, handler tables, unknown receivers. These are stored with the reason, never dropped or guessed.

**Graph versions** (`graph_versioning.py`): every analysis creates a graph version tied to the repository and commit. Node and edge keys are stable, so any two versions can be compared (`GET /repositories/{id}/graph/compare?from=1&to=2`). Added, modified and removed nodes and edges are recorded, and each documentation version links to the graph version it was built from. All versions are kept unless `GRAPH_RETENTION_VERSIONS` is set, and versions referenced by documentation are never deleted.

**Evidence and accuracy**

- Every claim stores evidence: path, symbol, line range (or notebook cell), commit SHA and source type. Claims are classified *verified*, *inferred*, *missing* or *unverifiable*, with *high*, *medium* or *low* confidence.
- A verified or inferred claim without evidence is rejected both by the service and by a PostgreSQL check constraint.
- The LLM never sees raw files, only the section's fact sheet. Its output is schema-constrained JSON, and `validate_llm_claims` enforces three rules:
  - claims citing unknown fact IDs are dropped;
  - claims stating numbers absent from the cited facts are dropped;
  - claims supported only by the README or GitHub description are downgraded to *inferred*.
- With `LLM_PROVIDER=none`, documentation is fully generated by static analysis: there are no narrative claims, and gaps are reported as *missing*.

**Versioning**

- Each version records its base version and the files added, modified or removed since it (by blob SHA).
- A section is regenerated only when its input fact set changes; otherwise it is copied and its evidence is re-pinned to the new commit.
- With `DOCS_AUTO_REGENERATE=true`, a sync that finds a new commit regenerates documentation for repositories that already have it.
- Earlier versions are kept.

**Publishing:** draft → approve → publish. Only one version per repository is published; publishing another supersedes it. Published documentation of a **public** repository that is shown on the portfolio appears on its project page: the case study when it matches one, otherwise `/projects/repository/{id}`. Private repositories are never published publicly.

**LLM provider:** `app/llm/base.py` defines `LLMProvider.generate_json(system, prompt, schema, max_tokens)`. `AnthropicProvider` uses the official `anthropic` SDK with structured outputs, adaptive thinking and an `effort` setting, plus server-side refusal fallbacks (`fallbacks="default"`). A refused or failed section keeps its static content and is marked *partial*. Another provider only needs to implement that one method and be added in `app/llm/factory.py`.

To enable Claude, set these in `backend/.env`:

```bash
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...       # from console.anthropic.com; keep it in .env only
LLM_MODEL=claude-opus-5-5          # any Messages API model id
LLM_EFFORT=high
LLM_TIMEOUT_SECONDS=120            # per request
LLM_MAX_RETRIES=4                  # 429 / 5xx / overload / timeouts / connection errors only
LLM_BACKOFF_BASE_SECONDS=2         # exponential backoff with jitter; honours retry-after
LLM_BACKOFF_MAX_SECONDS=60
```

- Authentication, permission, bad-request and context-window errors are never retried.
- Output is checked again against the JSON schema. Malformed, truncated or refused output raises `LLMError`.
- Each attempt is logged with model, request id, token usage, stop reason and error type. Prompts and keys are never logged, and the SDK's own debug logger (which prints request bodies) is pinned to WARNING.
- Check a real key with `ANTHROPIC_API_KEY=... pytest tests/test_anthropic_live.py -v`. Without a key that test is skipped, not passed.

## Project assistant

`POST /public/projects/{slug}/ask {"question": "..."}` answers questions about a portfolio project from approved sources only: the published documentation of each public, portfolio-visible repository linked to it (`github-<id>`, or the repository of an approved feature), plus approved public progress. Passages are retrieved by IDF-weighted term match.

- With `LLM_PROVIDER=anthropic`, Claude answers from the retrieved passages. Every sentence must cite passage ids, and sentences that cite nothing, or cite passages it was not given, are dropped.
- Otherwise, or if the model fails, the best passages are returned verbatim with their citations.
- With no match, the reply says the documentation does not cover the question.

Each citation carries file, line range, commit and a GitHub link. Requests are limited to 10 per client per minute.

## Engineering activity and project progress

**Ingestion** (`app/activity/`). Tables: `github_activity` (unique per repository, type and external ID, so re-ingestion never duplicates), `activity_sync_state` (per-type cursors and warnings).

- Types: commits (message, SHA, author, changed files), pull requests, merged pull requests, issues, releases, branch updates and workflow runs (CI conclusion).
- Sources:
  - **Webhooks**: a push records its commits and branch move immediately. PR, issue, release and workflow-run events queue an incremental sync.
  - **Scheduled incremental sync**: the worker, every `ACTIVITY_SYNC_INTERVAL_MINUTES`, with a 10-minute cursor overlap.
  - **Periodic full sync**: `ACTIVITY_FULL_SYNC_INTERVAL_HOURS`.
  - **Manual**: `/admin/activity`, or `POST /repositories/{id}/activity/sync`.
- A sync queues a repository scan only when the default-branch head moved, so unchanged repositories are never rescanned.
- Titles are redacted for secrets before storage.

**Dashboard.** `GET /activity/summary?repository_id&from&to&types` returns the heatmap calendar, totals by type, weekly and monthly summaries, per-repository counts, recent events and sync state. It is rendered in `/admin/activity` and is always real data.

**Features and assessment** (`app/progress/`). Tables: `project_features`, `project_milestones`, `progress_assessments`, `feature_evidence`, `progress_approval_records`.

- Each feature has a project slug, an optional repository, description, expected outcome, priority, keywords, related paths, milestone and internal notes.
- The rules engine (`rules-v1`, deterministic, no LLM) matches the feature against the latest code analysis and activity. Matching uses IDF-weighted terms from the admin keywords, or the title when there are none; paths listed in `related_paths` always match.
- It suggests a status:
  - **completed**: implementation plus matching or importing tests, and CI not failing.
  - **in progress**: implementation without tests, failing CI, or recent/open activity with no code yet.
  - **blocked**: an open issue labelled *blocked*.
  - **planned**: nothing found.
  - **unable to verify**: no analysed repository, or only old commit text.
- Commit counts never decide completion. Every suggestion stores its signals, rationale and evidence rows (file and line links, tests, CI run, commits, PRs).
- After each scan, the features of that repository are reassessed. The files changed since the previous scan are recorded per assessment (`affected_by`), so the review queue shows which change caused a new suggestion.

**Human verification.** The suggested and approved statuses are separate columns. Suggestions are never auto-approved. An admin can:

- accept a suggestion;
- override the status (blocking requires a reason);
- add internal notes or manual evidence;
- set a completion date.

Every action is recorded in `progress_approval_records`. UI: `/admin/progress`.

**Public.**

- `GET /public/projects/{slug}/progress` returns only approved features marked public, plus public milestones. It never includes notes, block reasons, issue references, unapproved suggestions, or evidence from private or hidden repositories. It is rendered in the project page's *Progress* section.
- `GET /public/activity` aggregates public, portfolio-visible repositories only. It never includes issue titles. It feeds the homepage activity section, which falls back to clearly labelled sample data when there is nothing real.

## Public portfolio

`GET /public/repositories` needs no authentication and feeds the homepage project showcase (`src/lib/portfolio-projects.ts`). The Next.js page fetches it server-side and revalidates every 60 s.

- **Matched projects:** a repository whose GitHub URL or name matches a hand-written project in `src/data/projects.ts` keeps that case study.
- **Other repositories:** become entries built from GitHub data that link to the repository.
- **Fallback:** with nothing selected, or the backend down, the hand-written projects are shown.

- **Which repositories:** imported ones with `show_on_portfolio` set (the default), toggled in `/admin`. Repositories that aren't public on GitHub or are no longer accessible are always excluded, whatever the flag says.
- **Which fields:** a fixed allowlist of data GitHub already shows publicly (name, description, URL, homepage, languages, topics, stars, forks, last push) plus detected technology names. It never includes file paths, evidence, errors, README text, branches or contributors.


**Private contributions (optional).** With `PUBLIC_INCLUDE_PRIVATE_CONTRIBUTIONS=true`, activity from tracked private repositories is added to the public heatmap and the contribution total as anonymous per-day counts, like GitHub's own "include private contributions" setting. Only timestamps are read from those rows: no repository name, commit message, link, file or branch is ever returned. The recent-activity list, repository cards and PR/issue counts stay public-only, and the homepage badge states how many private contributions are included. The setting is off by default.

## Security

- **Tokens.** Fernet-encrypted (`TOKEN_ENCRYPTION_KEY`) in `github_integrations`. They are never serialised, logged or sent to the browser. A check constraint forbids credentials on a disconnected integration.
- **Disconnect.** Calls `DELETE /applications/{client_id}/grant`, deletes the stored tokens locally either way, and ends the session.
- **Sessions.** Random 256-bit token in an HttpOnly, SameSite=Lax cookie; only its SHA-256 is stored. The allowlist is re-checked on every request.
- **CSRF.** Mutations require the `X-SOS-CSRF: 1` header and a same-origin `Origin`. There is no CORS: the browser reaches the API only through the Next.js proxy.
- **Webhooks.** `X-Hub-Signature-256` HMAC is checked in constant time. Deliveries are deduplicated by ID and the body is capped at 5 MB.
- **Untrusted repositories.** Nothing is executed. Sensitive paths (`.env*`, keys, certificates, credential files, tfstate and so on) are recorded as excluded and never downloaded. A fetched file containing private-key material is dropped and reclassified. Size, count and byte caps apply (`SCAN_*`).
- **Supabase.** RLS is enabled with no policies, and privileges are revoked from `anon`/`authenticated`.

## Checks

```bash
pytest                       # SQLite
TEST_DATABASE_URL=postgresql://... pytest   # same suite against a real, migrated Postgres
ruff check app tests && ruff format --check app tests
mypy app
python -m app.migrate        # against a scratch Postgres: applies 0001–0005; a second run is a no-op
```

Browser tests, from the repository root: `npm run test:e2e`.

- Playwright starts `tests/e2e_server.py`: a throwaway SQLite database seeded through the real API with the fake GitHub. No network or credentials are needed.
- It builds the production frontend against that backend into `.next-e2e/`.
- It tests the public site and admin console at desktop, tablet and mobile sizes. Any JavaScript error, console error, failed request, broken image or horizontal overflow fails the test.
- Screenshots go to `e2e/artifacts/screenshots/`; the report goes to `playwright-report/`.
