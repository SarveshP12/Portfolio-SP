# Changelog

Notable changes. Newest first. Format loosely follows *Keep a Changelog*.

## Unreleased

### Changed
- The site and project are now named SARVESH PATIL instead of SARVESH.OS. The footer wordmark reads from `profile.wordmark`, the same as the header.

### Added
- `/admin/writing`: add, edit, hide and delete LinkedIn posts (and Medium stories) shown in the Writing section. A post is on the site within about a minute, with no deploy. Backed by the new `writing_entries` table (migration 0007, ADR-006), admin routes under `/writing` (admin role + CSRF) and `GET /public/writing` (visible entries, allowlisted fields). Links must be https on LinkedIn or Medium hosts; tracking parameters are dropped; the same link is listed once.
- Writing section and `/articles` now show real Medium stories from medium.com/@sarvesh.2005.1201 (public RSS, refreshed hourly). The draft placeholders are gone now that a published story exists. Medium tags about community service or volunteering now file under Personal Insights instead of the AI fallback. With a single article, the homepage lead card spans the full width.

### Fixed
- The daily sync no longer passes silently when there is no GitHub profile to refresh. With the admin integration in `error` (after the token refresh race) every run queued 0 jobs and exited 0, so the homepage activity stayed on the 25 Nov snapshot for four days unnoticed. It now still drains the queue, then exits 1 with the reason (e.g. "no active admin GitHub integration (status: error): reconnect GitHub in the admin"), turning the workflow run red.
- GitHub token refresh is now serialised per integration (row lock, then re-read). Two daily-sync workers refreshing at once used to send the same single-use refresh token; the loser got `bad_refresh_token`, failed its activity job and set the integration to `error`, which then failed the profile job and would have left every later daily sync with nothing to queue.
- The site's fetch of admin writing entries had no timeout, so a sleeping free-tier backend could hold a page render for 30–60 s. It now gives up after 5 s like the other backend fetches and shows the Medium feed and code entries.
- Admin console errors from validation failures now show the reason (e.g. "url: Not a LinkedIn link.") instead of "Request failed (422)".
- Backend tests: the first test of a run got an empty SQLite schema because models were registered after the schema was created; `conftest.py` now imports `app.models` first (`pytest tests/test_public.py` failed alone before the fix).
- Medium feed: a handle with surrounding spaces (e.g. `" @ "`) requested `/feed/@%40` instead of being treated as empty. Regression test: `returns [] on HTTP errors, network errors, and empty handles` in `tests/unit/medium-feed.test.mjs`.

### Fixed
- With `PROXY_SHARED_SECRET` set, the homepage activity, repository list, published documentation and project progress fell back to sample data or nothing: their server-side fetches did not send the secret and the API refused them. They now go through `src/lib/backend.ts`, which adds it. Playwright now runs with the secret on (regression: `case study shows only approved progress` fails without the fix).

### Security
- `PROXY_SHARED_SECRET`: when set (Vercel and Render), the API refuses every request that did not come through the Next.js proxy (404; `/health` stays open), and the visitor address used for rate limits comes only from the proxy. The proxy no longer forwards a visitor-supplied `X-Forwarded-For`.
- Data retention: the worker prunes expired sessions, finished jobs and their events, and old webhook delivery ids (`RETENTION_JOB_DAYS`, `RETENTION_WEBHOOK_DAYS`, default 90). Evidence is never pruned.
- Project assistant rate limiter: a full client table no longer clears every client's limit. It evicts only expired entries and refuses new clients while full. Previously, rotating `X-Forwarded-For` values could reset all limits.
- Project assistant: site-wide cap on model calls per minute (`ASSISTANT_LLM_CALLS_PER_MINUTE`, default 30). Above it, answers are extractive and make no model call, so cost stays bounded whatever the client sends.
- New `tests/test_route_access.py` enumerates every API route and fails if a non-public route accepts an anonymous caller or a viewer can mutate.

### Fixed
- A webhook delivery whose processing failed was recorded before handling, so GitHub's redelivery (same delivery id) was dropped as a duplicate and the event lost. Failures are now recorded as `error: <type>`, answered 500, and processed again on redelivery.
- The backend test suite and the Playwright test server read the developer's `backend/.env`, so local flags could change results (three privacy tests failed with `PUBLIC_INCLUDE_PRIVATE_CONTRIBUTIONS=true`). Settings now honour `SOS_ENV_FILE`; tests set it to empty.

### Added
- Free hosting: `render.yaml` now defines one free Render web service that runs jobs in-process and migrates at start-up; the paid worker is removed. A scheduled GitHub Actions workflow (`daily-sync.yml`) does the daily refresh and drains queued jobs.
- Homepage activity: recent activity shows the latest 7 events; selected repositories shows every portfolio-visible public repository (up to 12) instead of 3.
- Whole GitHub profile contribution calendar on the homepage, refreshed daily by a scheduled GitHub Actions workflow (`python -m app.daily_sync`, 00:30 UTC; `.github/workflows/daily-sync.yml`) and by a worker, when one runs, every `GITHUB_PROFILE_SYNC_INTERVAL_MINUTES` (default 1440) through GitHub's GraphQL API. Includes work in repositories not imported into SARVESH PATIL. Admin: `GET /activity/profile`, `POST /activity/profile/sync`. Migration `0006_github_profile_contributions.sql`.
- Homepage activity shows public and private contributions separately: badge, contributions stat ("N public · M private"), heatmap footer and per-day tooltip. Private work stays anonymous counts only (no names, messages or links). `render.yaml` now enables `PUBLIC_INCLUDE_PRIVATE_CONTRIBUTIONS`.
- `GET /webhooks/deliveries` and a *Recent deliveries* panel in `/admin/activity` (failures highlighted, no payloads).
- CI job running the backend suite against PostgreSQL 16, with migrations applied twice.
- `robots.txt` (disallows `/admin` and `/api/`), `sitemap.xml` and canonical `metadataBase`, from `SITE_URL` or Vercel's production domain.
- GitHub Actions CI workflow: backend lint, format, types and tests; frontend typecheck, lint and build.
- Documentation system: `CLAUDE.md`, `CONTRIBUTING.md`, `docs/` (vision, roadmap, status, task tracker, architecture, security, testing, deployment, database, API, AI systems, frontend, backend, standards, decisions, feature documents).

### Changed
- `README.md` and `backend/README.md` updated; detailed backend behaviour moved to `docs/features/`.

## Before 2026-11-19
History is in `git log` (portfolio site, backend, repository intelligence, documentation engine, jobs, activity, progress, assistant, browser tests, Render blueprint).
