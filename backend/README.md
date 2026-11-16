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
uvicorn app.main:app --reload --port 8000
```

In the repository root, set `BACKEND_URL=http://127.0.0.1:8000` in `.env.local`, run `npm run dev`, and open <http://localhost:3000/admin>.

### GitHub App (recommended)

1. Create the app under GitHub → Settings → Developer settings → GitHub Apps → New.
   - **Callback URL**: `<APP_URL>/api/backend/auth/github/callback`
   - **Webhook URL**: `<APP_URL>/api/backend/webhooks/github`. Set a secret and put it in `GITHUB_WEBHOOK_SECRET`.
   - **Repository permissions**: *Metadata: read*, *Contents: read*. Nothing else is needed; the backend only ever reads.
   - **Events**: *Push*, *Repository*. The installation and authorization-revoked events are delivered automatically.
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

**Scan pipeline** (`services/sync.py`) runs as a FastAPI background task:

1. Fetch the metadata, languages, branches, tags, releases and contributors.
2. Fetch the recursive git tree and classify every path.
3. Fetch small allowlisted files (manifests, CI, deployment config, API definitions, README), then likely route and entry-point sources.
4. Analyse them statically.
5. Persist the results.

At most one scan per repository can be queued or running at a time; a partial unique index enforces this. Scans orphaned by a restart are marked failed at startup.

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
| `parsers/` | `python_parser` (stdlib `ast`; also notebooks cell by cell), `ts_parser` (Tree-sitter for JS/TS/JSX/TSX), `schema_parser` (SQL DDL, Prisma, `.env` templates, names only), `config_parser` (package scripts, pyproject, Dockerfile, compose, GitHub Actions, Makefile, with line numbers). |
| `dependency_analysis_service` | Resolves internal imports (Python modules and relative imports, JS relative paths and `@/` / `~/` aliases), maps external imports to declared manifest dependencies, and maps packages and outbound hosts to external services. |
| `architecture_analysis_service` | Builds and persists the knowledge graph (`graph_nodes`, `graph_edges`). Nodes: modules, files, classes, functions, methods, components, endpoints, entities, dependencies, external services. Edges: `contains`, `imports`, `calls`, `depends_on`, `exposes`, `reads_from`, `writes_to`, `inherits_from`. Each one carries the source file and line. |
| `evidence_extraction_service` | Turns analysis into **facts**: short deterministic statements, each pinned to file, symbol, line range and commit. |
| `documentation_generation_service` | Produces overview, architecture, codebase, engineering and AI/ML sections. Static claims are always generated; narrative claims are optional and come from the LLM. |
| `documentation_versioning_service` | Numbered versions per commit, changed-file detection, section reuse, approval and publishing. |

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

## Public portfolio

`GET /public/repositories` needs no authentication and feeds the homepage project showcase (`src/lib/portfolio-projects.ts`). The Next.js page fetches it server-side and revalidates every 60 s.

- **Matched projects:** a repository whose GitHub URL or name matches a hand-written project in `src/data/projects.ts` keeps that case study.
- **Other repositories:** become entries built from GitHub data that link to the repository.
- **Fallback:** with nothing selected, or the backend down, the hand-written projects are shown.

- **Which repositories:** imported ones with `show_on_portfolio` set (the default), toggled in `/admin`. Repositories that aren't public on GitHub or are no longer accessible are always excluded, whatever the flag says.
- **Which fields:** a fixed allowlist of data GitHub already shows publicly (name, description, URL, homepage, languages, topics, stars, forks, last push) plus detected technology names. It never includes file paths, evidence, errors, README text, branches or contributors.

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
```
