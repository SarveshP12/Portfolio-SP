# SARVESH PATIL backend

FastAPI modular monolith plus a background worker: GitHub integration, repository intelligence, documentation, activity, progress and the project assistant. Data lives in PostgreSQL (Supabase).

How it works is documented in [`docs/`](../docs/README.md), mainly [BACKEND.md](../docs/BACKEND.md), [API.md](../docs/API.md), [DATABASE.md](../docs/DATABASE.md), [SECURITY.md](../docs/SECURITY.md) and the [feature documents](../docs/features/README.md). This file only covers setup.

## Setup

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -e ".[dev]"
cp .env.example .env              # fill it in; every variable is described there
python -m app.migrate             # applies migrations/*.sql to DATABASE_URL (idempotent)
uvicorn app.main:app --reload --port 8000   # API
python -m app.worker                        # background worker (second terminal)
```

Scans, documentation, activity syncs and progress assessments run in the worker. For quick local experiments, `JOBS_EXECUTION=inline` runs them in the API process instead.

In the repository root, set `BACKEND_URL=http://127.0.0.1:8000` in `.env.local`, run `npm run dev`, and open <http://localhost:3000/admin>.

- GitHub App creation and permissions: [features/github-integration.md](../docs/features/github-integration.md).
- Access control: put numeric GitHub user IDs in `ADMIN_GITHUB_USER_IDS` / `VIEWER_GITHUB_USER_IDS` (`curl https://api.github.com/users/<login>` → `id`).
- Claude (optional): `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY` in `.env`. See [AI_SYSTEMS.md](../docs/AI_SYSTEMS.md).
- `SOS_ENV_FILE` selects a different dotenv file; an empty value reads none (the tests use this).

## Checks

```bash
pytest                                      # SQLite, fake GitHub; never reads .env
TEST_DATABASE_URL=postgresql://... pytest   # same suite against a real, migrated Postgres
ruff check app tests && ruff format --check app tests
mypy app
ANTHROPIC_API_KEY=... pytest tests/test_anthropic_live.py -v   # live Claude (skipped without a key)
```

Browser tests run from the repository root with `npm run test:e2e`. See [TESTING.md](../docs/TESTING.md).
