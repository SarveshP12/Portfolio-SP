# SARVESH.OS

Portfolio of Sarvesh Patil, Applied AI Engineer. Next.js (App Router) · React 19 · strict TypeScript · Tailwind CSS v4.

## Commands

```bash
npm install
npm run dev        # http://localhost:3000
npm run build      # production build
npm start          # serve the production build
npm run lint
npm run typecheck
npm run test:e2e   # Playwright browser tests (see backend/README.md → Checks)
```

Full local stack: in `backend/`, run `uvicorn app.main:app --port 8000` and `python -m app.worker`; then run `npm run dev` with `BACKEND_URL=http://127.0.0.1:8000` in `.env.local`.

## Private repository console (`/admin`)

A FastAPI backend in [`backend/`](backend/README.md) handles GitHub sign-in and connection, repository import and static repository intelligence, backed by Supabase Postgres. The site reaches it through the same-origin proxy `src/app/api/backend/[...path]/route.ts`. Copy `.env.example` to `.env.local` and set `BACKEND_URL`. Setup, GitHub App permissions and the security model are covered in `backend/README.md`. Nothing from the console appears on the public portfolio.

## Where things live

| Path | Purpose |
| --- | --- |
| `src/app/globals.css` | **All design tokens** (palette, specialisation colours, type scale) |
| `src/data/` | Editable content: profile, education, specialisations, projects, collections |
| `src/types/content.ts` | Content models shared by data and UI |
| `src/components/sections/` | The 11 homepage sections, in order |
| `src/components/admin/`, `src/lib/admin/`, `src/types/admin.ts` | Private repository console (client side) |
| `backend/` | FastAPI service, SQL migrations, tests |
| `src/components/ui/` | Button, Badge, Card, Divider, Section primitives, CV / social actions |
| `src/components/three/` | Lazy-loaded hero scene + static SVG fallback |

## Filling in placeholders

Unknown facts are `null` or empty arrays, never invented. Search for `PLACEHOLDER` in `src/data/`.

- **CV**: put a PDF in `public/` and set `profile.cvPath` (e.g. `"/cv/sarvesh-patil-cv.pdf"`). Until then CV actions show a disabled “Soon” state.
- **LinkedIn / GitHub / email**: set `href` in `profile.socials`. Unset links are hidden.
- **Projects**: `src/data/projects.ts` holds four labelled template entries. Replace them with real case studies; `/projects/[slug]` is generated from this list.
- **Experience, publications, articles, current work**: `src/data/collections.ts`.
- **Campus imagery**: add authentic photos under `public/images/education/` and set `image` in `src/data/education.ts`.
