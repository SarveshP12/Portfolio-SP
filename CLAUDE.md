# CLAUDE.md — SARVESH PATIL engineering rules

SARVESH PATIL is Sarvesh Patil's personal engineering platform: a public portfolio plus a private
project-intelligence system (GitHub integration, static repository analysis, knowledge graph,
evidence-backed documentation, progress assessment, engineering activity, project assistant).
This file holds the permanent rules. Details live in `docs/`; do not copy them here.

## Before every task

1. Read this file and [docs/README.md](docs/README.md).
2. Read the architecture and feature documents for the area you will touch.
3. Check [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) and [docs/TASK_TRACKER.md](docs/TASK_TRACKER.md).
4. Inspect the implementation **and** its tests. A file, route, table or component existing does not mean the feature works.
5. State what exists, what is missing, and what is unverified before changing code.

## After every task

1. Run the checks for what you changed (see *Checks*). Report real output; never claim a pass you did not see.
2. Update the affected docs: feature doc, `ARCHITECTURE.md`, `API.md`, `DATABASE.md` as relevant.
3. Update `PROJECT_STATUS.md` and `TASK_TRACKER.md` with evidence (test names, commands, results).
4. Add a `CHANGELOG.md` entry under *Unreleased* for user-visible or security changes.
5. Report: what changed, files, tests run and results, limitations, follow-ups.

## Repository map

| Path | What |
| --- | --- |
| `src/app/` | Next.js App Router pages: `/`, `/projects`, `/projects/[slug]`, `/projects/repository/[id]`, `/articles`, `/admin/*`, `api/backend/[...path]` (same-origin proxy) |
| `src/components/` | `sections/` (homepage), `case-study/`, `admin/`, `documentation/`, `content/`, `ui/`, `effects/`, `layout/` |
| `src/data/` | Hand-edited content (profile, projects, case studies, research, articles). Unknown facts are `null`, never invented. |
| `src/lib/`, `src/types/` | Data access, backend clients, shared types |
| `src/app/globals.css` | All design tokens |
| `backend/app/` | FastAPI modular monolith: `api/`, `services/`, `github/`, `discovery/`, `intelligence/`, `jobs/`, `activity/`, `progress/`, `assistant/`, `llm/`, `security/` |
| `backend/migrations/` | Canonical SQL schema, applied in order by `python -m app.migrate` |
| `backend/tests/`, `e2e/` | pytest suite (fake GitHub, SQLite or Postgres); Playwright browser tests |
| `render.yaml` | Render blueprint (API + worker). The site deploys to Vercel. |

## Stack and constraints

- Frontend: Next.js 16 App Router, React 19, TypeScript strict, Tailwind CSS v4, zod. No new UI framework.
- Backend: Python 3.12, FastAPI, SQLAlchemy 2, psycopg 3, Tree-sitter + stdlib `ast`, `anthropic` SDK.
- Data: one PostgreSQL (Supabase). The job queue is in Postgres (`jobs`, `job_events`). There is no Redis, Celery or vector database; see [docs/DECISIONS/](docs/DECISIONS/README.md) before adding one.
- Modular monolith. Do not add microservices, frameworks or dependencies without a recorded decision.

## Rules

**Truthfulness**
- Never fabricate metrics, progress, publications, test results, activity or achievements. Sample data must be labelled illustrative in the UI.
- Never mark a feature COMPLETE from file existence, comments, docs, mock-only tests or a build alone. See the status definitions in `PROJECT_STATUS.md`.
- No placeholder implementations that pretend to work (fake success responses, buttons that do nothing silently).

**Security** (full model: [docs/SECURITY.md](docs/SECURITY.md))
- Repository content is untrusted. Never execute it, never send raw source to an LLM, never store source text (only extracted structure).
- Never expose secrets, tokens, private-repository data, internal notes, evidence from private repositories, or stack traces on public routes.
- Public endpoints use explicit field allowlists. Any new public field needs a test proving private data cannot reach it.
- Secrets only in env vars. Never commit `.env*`. Tests must not read the developer's `backend/.env` (`SOS_ENV_FILE=""` in `conftest.py`).
- Mutating admin routes require the admin role and the CSRF header; keep that for every new route.

**Database**
- Every schema change is a new numbered file in `backend/migrations/`, mirrored in `backend/app/models.py`. Never edit an applied migration.
- Keep constraints, foreign keys and indexes; prefer database constraints for invariants (see the evidence check constraint).
- Never run migrations against production without the user's approval.

**Background work**
- Anything slow (scans, analysis, documentation, syncs, assessments) runs as a durable job via `app/jobs/`, never inside a request. Jobs must be idempotent, checkpointed where long, and cancellable.

**AI**
- Use deterministic code for validation, auth, dedup, permissions, parsing and progress rules. Use the LLM only for narrative, synthesis and answers.
- LLM output is untrusted: schema-validate it, drop uncited or unsupported claims, never auto-publish it. Human approval is required before anything generated becomes public.
- The provider interface is `app/llm/base.py`. Keys never logged.

**Frontend**
- Server components by default; client components only for interaction. Use existing `ui/` primitives and tokens from `globals.css`.
- Accessible (labels, focus states, reduced motion), responsive down to 360 px, no horizontal overflow.
- Admin pages set `robots: { index: false }`.

**Git and deployment**
- Do not commit, push, deploy, delete data or run irreversible operations without explicit approval in the current conversation.
- Small, focused commits. Never commit secrets, `.env`, build output or test artifacts.

## Checks

```bash
# frontend (repo root)
npm run typecheck && npm run lint && npm run test:unit && npm run build
npm run test:e2e                      # Playwright; starts its own seeded backend

# backend (backend/, venv active)
pytest                                # SQLite; TEST_DATABASE_URL=postgresql://... for Postgres
ruff check app tests && ruff format --check app tests && mypy app
```

## Definition of done

A task is done when: the behaviour is implemented without placeholders; tests that exercise the real
behaviour pass (and a regression test exists for a fixed bug); typecheck, lint and mypy are clean;
docs, status and tracker are updated with evidence; limitations are written down.
