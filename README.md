# SARVESH PATIL

Personal engineering platform of Sarvesh Patil, Applied AI Engineer. It combines a public portfolio with a private project-intelligence system. Project claims on the site are meant to trace back to evidence: code, tests, CI results, or a human approval.

## Capabilities

- **Public portfolio:** homepage sections, project case studies, research, writing (Medium RSS), engineering activity.
- **GitHub integration:** GitHub App sign-in and import, verified webhooks, scheduled and manual activity sync.
- **Repository intelligence:** static analysis of 13 languages (Python `ast`, Tree-sitter), with no repository code ever executed. It builds a versioned knowledge graph and call graph with confidence levels.
- **Documentation engine:** evidence-backed and versioned per commit, with Mermaid diagrams, optional Claude narrative, and human approval before publishing.
- **Progress intelligence:** a deterministic rules engine suggests feature statuses from code, tests and CI; a person approves them.
- **Project assistant:** answers only from published documentation, with file, line and commit citations.
- **Private admin console** at `/admin`.

Current verified state: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

## Architecture

```
Vercel: Next.js 16 (App Router, React 19, TS strict, Tailwind v4)
   └─ /api/backend/* proxy ──► Render: FastAPI API ─┐
                               Render: worker ───────┼─► Supabase Postgres (data + job queue)
GitHub (App, webhooks) ◄──► API/worker   Anthropic (optional) ◄── worker/assistant
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Local development

```bash
npm install
cp .env.example .env.local          # BACKEND_URL=http://127.0.0.1:8000
npm run dev                         # http://localhost:3000
```

The site works without the backend: it falls back to the hand-written content in `src/data/`. For the full stack, see [backend/README.md](backend/README.md) for the API and worker setup.

| Command | Does |
| --- | --- |
| `npm run dev` / `build` / `start` | Develop, build, serve |
| `npm run typecheck` / `lint` | TypeScript and ESLint |
| `npm run test:e2e` | Playwright at desktop, tablet and mobile sizes, against a seeded throwaway backend (no credentials needed) |
| `cd backend && pytest` | Backend suite (SQLite, fake GitHub) |

## Content

Hand-edited content lives in `src/data/`. Unknown facts are `null` and never invented; search for `PLACEHOLDER`. Missing so far: the CV PDF (`profile.cvPath`), several project GitHub links (`src/data/projects.ts`) and one workshop status. Design tokens are in `src/app/globals.css`.

## Deployment

Vercel (site) + Render (`render.yaml`: API and worker) + Supabase. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Documentation

- [CLAUDE.md](CLAUDE.md): engineering rules
- [docs/README.md](docs/README.md): documentation index
- [CONTRIBUTING.md](CONTRIBUTING.md) · [CHANGELOG.md](CHANGELOG.md)
