# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.

# Secrets and safety

This repository is **public**. Treat every secret as already sensitive.

- Never open, `cat`, `grep`, print, summarise, screenshot, or paste `.env`, `.env.local`, `.env.*`, or any other secret file. The only env files agents may read are `frontend/.env.example` and `backend/.env.example`.
- Read `.env.example` for variable **names**. Do not invent values, and do not copy values out of a real env file.
- Never run `vercel env pull`, `flyctl secrets list` / `fly secrets list`, `flyctl secrets get`, or any `supabase` command that prints keys, passwords, JWTs, or connection strings.
- Never paste secrets into chat, logs, pull requests, commits, issues, or screenshots.
- Local development uses only the local Supabase stack and its default local keys. Never point local dev at production, and never put production keys in a local env file.
- Production secrets live only in Fly.io secrets and in Vercel production/preview environment settings. They do not belong in git.
- If a secret is ever exposed, stop work and tell the user to rotate it. Do not repeat the value.

`.cursorignore` blocks Agent/Tab reads of secret files. It is not a hard boundary: terminal commands and MCP tools can still read those files, so the rules above still apply.

# UI Work

Before writing or modifying any UI code, read `DESIGN.md` in full. All colours, typography, spacing, elevation, and component decisions must use the tokens and rules defined there. Do not introduce values that are not derived from the design system.

## Workflow

For every request, create a to-do list at the start and check off each item as it is completed.

After any change to infrastructure (hosting, third-party services, environment variables) or to production/dev dependencies in `package.json`, update both `CLAUDE.md` and `README.md` in the same commit.

After completing any task, run the full frontend test suite (`cd frontend && npm run test:run`) and the backend tests (`cd backend && python -m pytest tests/ -q`). If any tests are failing, fix them before considering the task done.

Work on a feature branch. Open a pull request against `main`. Do not merge unless the user asks. Do not commit secrets.

## What this repo is

The Public Ledger — a civic shadow-voting platform for UK citizens. The live site is a Next.js frontend on Vercel plus a FastAPI backend on Fly.io, backed by Supabase. The homepage shows real Parliament bills and statutory instruments. Public voting, identity verification, and a custom domain are not finished yet.

Live frontend: `https://the-public-ledger-omega.vercel.app`  
Live backend: `https://the-public-ledger-api.fly.dev`

## Commands

### Local stack
```bash
make setup    # first time: deps, local Supabase, migrations
make dev      # start Supabase + backend + frontend
make stop     # stop the local stack
make reset    # wipe local DB and re-apply backend/migrations
make seed     # pull Parliament data via local admin sync endpoints
make migrate  # apply backend/migrations to the local database
```

Local env files point at the local Supabase CLI stack (`http://127.0.0.1:54321`) and `BACKEND_URL=http://localhost:8000`. Never point local dev at production.

### Frontend (Next.js)
```bash
cd frontend
npm run dev         # Dev server at localhost:3000
npm run build       # Production build
npm run start       # Production server
npm run lint        # ESLint
npm run type-check  # TypeScript — tsc --noEmit
npm run test:run    # Vitest, single pass
```

### Backend (FastAPI)
```bash
cd backend && python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd backend && python -m pytest tests/ -q
python scripts/compare_parliament.py --backend http://127.0.0.1:8000
```

`compare_parliament.py` is read-only. It compares a backend against the public Parliament APIs.

## Architecture

Two independently deployed halves: `frontend/` (Vercel, root directory `frontend`) and `backend/` (FastAPI on Fly.io).

```
the-public-ledger/
├── frontend/             # Next.js 16 App Router — Vercel
│   ├── src/app/
│   │   ├── components/   # UI, organised by feature
│   │   ├── data/         # leftover static bill fixtures + nation map data
│   │   ├── api/          # thin Next.js proxies only
│   │   ├── lib/          # frontend utilities and remaining mock helpers
│   │   └── types/
│   ├── __tests__/
│   └── package.json
├── backend/
│   ├── main.py
│   ├── core/             # config + auth dependencies
│   ├── api/v1/           # bills, regulations, votes, health
│   ├── services/         # Parliament sync, votes, scheduler
│   ├── scripts/          # compare_parliament.py
│   ├── migrations/       # numbered SQL — the only schema source
│   ├── tests/
│   ├── Dockerfile
│   └── fly.toml
├── supabase/             # local Supabase CLI config
├── scripts/dev.sh
├── Makefile
├── CLAUDE.md / AGENTS.md / README.md / DESIGN.md / TODO.md
└── .husky/
```

### Current pages

The only App Router page is `/` (`frontend/src/app/page.tsx`). It loads every active bill and every live regulation from the backend and renders the hero, Bill Board, Regulation Board, and footer. Elections and Lobby pages/nav items have been removed.

`frontend/src/app/api/bills/[id]/stages/route.ts` is a thin proxy to the backend stages endpoint.

### Data flow

1. APScheduler in the Fly backend polls the public UK Parliament APIs.
2. Sync services upsert bills, stages, divisions, Acts, and statutory instruments into Supabase.
3. The Next.js frontend reads `BACKEND_URL` and calls the FastAPI `/api/v1/*` endpoints. It does not talk to Supabase and does not need Supabase keys.
4. Vote endpoints exist on the backend. There is no sign-up/login UI yet, so the live boards do not persist public votes.

Parliament sources (no API key):

- Bills API — `https://bills-api.parliament.uk/api/v1`
- Commons Votes API — `https://commonsvotes-api.parliament.uk`
- Lords Votes API — `https://lordsvotes-api.parliament.uk`
- Statutory Instruments API — `https://statutoryinstruments-api.parliament.uk/api/v2`, including `/BusinessItems`
- What's On session calendar — used to resolve the current parliamentary session

### Remaining mock / demo data

These are still in the frontend and are **not** live Parliament or public-vote results:

- AI vote panels and AI tallies — `frontend/src/app/lib/mockVotes.ts`
- Plain-English explainers — `frontend/src/app/lib/mockExplainer.ts`
- Mock Parliament/government tallies used when a live division is missing — `mockLastDivision`, `mockRegulationDivision`, `mockPrayerTabled` in `mockVotes.ts`
- Demo bill/regulation fixtures used only when a board is rendered in demo mode
- Unused static marketing bill list in `frontend/src/app/data/bills.ts` (kept for integrity tests; the homepage does not render it)

`mockStages.ts` has been removed. Passage diagrams now use live stage data via `billPassage.ts` and `regulationPassage.ts`.

### Frontend conventions

App Router + TypeScript. No pages directory. `page.tsx` files import components only. Data is fetched at the page level and passed as props. Push `"use client"` as deep as possible.

`src/app/sitemap.ts` uses `NEXT_PUBLIC_SITE_URL`, falling back to `https://the-public-ledger-omega.vercel.app`.

The dark ledger surface is the site's baseline appearance, not a user-selectable theme. See `DESIGN.md`.

### Backend conventions

FastAPI + Python 3.12, async throughout. Route handlers stay thin; business logic lives in `backend/services/`.

- Type hints on every function; `logger = logging.getLogger(__name__)`; never `print()`.
- Pydantic models for request and response shapes.
- Services are created in `main.py` lifespan and stored on `app.state`.
- **Migrations:** numbered SQL in `backend/migrations/`. Applied by `backend/migrate.py` locally and by Fly `release_command`. Next migration number: **010**.
- **Admin routes:** `POST /api/v1/admin/*` require `X-Admin-Key` matching `ADMIN_API_KEY`. Missing header → 401; wrong or unset key → 403.
- **Health:** Fly probes `GET /health` (cheap `{status: ok}`). `GET /api/v1/health` returns sync counts, current session, recent `sync_runs`, and scheduler state.
- Sentry is mentioned in older notes but is not wired up.

### Database

- Application queries use the Supabase Python SDK with the service role key, server-side only.
- Migrations use `SUPABASE_DB_URL` via psycopg2. Production keeps that value as a Fly secret. Local `.env` may hold the local Postgres URL.
- Schema source of truth is `backend/migrations/*.sql`, not `supabase/migrations/`.
- Parliament tables have RLS enabled and no anon policies. The backend is the only reader.
- `votes` is append-only: insert/select own row, no update/delete policy.
- `profiles` is created by the `handle_new_user()` trigger.
- `sync_state` and `sync_runs` record scheduler health.

Applied migrations:

| File | Purpose |
|---|---|
| `001_bill_tracking.sql` | bills, stages, sittings, divisions |
| `002_bills_detail_url.sql` | bill detail URL |
| `003_regulations.sql` | statutory instruments |
| `004_profiles_and_votes.sql` | profiles, votes, tally views |
| `005_enable_rls_public_tables.sql` | RLS on parliament tables |
| `006_supabase_security_hardening.sql` | `_migrations` RLS, invoker views, lock `handle_new_user()` |
| `007_sync_health_and_scope.sql` | session scope, live SI flag, `sync_state` / `sync_runs` |
| `008_stage_division_outcome.sql` | `division_outcome` / `division_checked_at` |
| `009_parliament_acts_si_outcomes.sql` | Parliament Acts flag and SI outcomes |

## Design System

All visual decisions live in `DESIGN.md`. If you change a token or component class in `globals.css`, update `DESIGN.md` in the same commit.

## Backend

| Path | Purpose |
|---|---|
| `backend/main.py` | App factory, lifespan, routers |
| `backend/core/config.py` | Settings / env vars |
| `backend/core/dependencies.py` | `get_current_user`, `require_admin_key` |
| `backend/api/v1/` | `bills.py`, `regulations.py`, `votes.py`, `health.py` |
| `backend/services/` | sync, votes, scheduler, SI outcomes, Parliament Acts |
| `backend/migrations/` | numbered SQL |
| `backend/scripts/compare_parliament.py` | read-only Parliament comparison |

### Auth

Supabase Auth is the intended user auth. There is no frontend auth UI yet. Do not build a custom OTP or session system. Admin sync uses `ADMIN_API_KEY`, not end-user auth.

### Scheduler

One Fly machine only. Jobs:

- every 5 min: bill RSS poll, missing-bill reconciliation, division sync
- every 30 min: live statutory instrument sync
- 02:00: nightly current-session bill sync, live SI sync, divisions

## Infrastructure

Frontend: Vercel. Push to `main` deploys production; PRs get previews.  
Backend: Fly.io app `the-public-ledger-api`, London (`lhr`), one `shared-cpu-1x` / 512MB machine. `auto_stop_machines = "off"`, `min_machines_running = 1`.  
Database: production Supabase project in `eu-west-2`. Local dev uses the Supabase CLI stack.

CI (`.github/workflows/ci.yml`) runs frontend lint/type-check/tests/build, backend pytest, a backend Docker build, and a gitleaks scan. Backend deploys run from `.github/workflows/deploy-backend.yml` on `main` when `backend/**` changes.

| Service | Purpose | Key env vars |
|---|---|---|
| Vercel | Frontend hosting | `BACKEND_URL`, `NEXT_PUBLIC_SITE_URL` |
| Fly.io | Backend hosting | `FLY_API_TOKEN` (GitHub Actions only) |
| Supabase | Postgres + Auth | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`, `SUPABASE_DB_URL` |
| FastAPI | API + scheduler | `ENVIRONMENT`, `CORS_ORIGINS`, `ADMIN_API_KEY`, `PORT` |
| UK Parliament APIs | Bills, votes, SIs, sessions | none |

## Environment variables

Example files: `frontend/.env.example` and `backend/.env.example`. They list names only. `make dev` fills local values from the local Supabase stack.

Frontend code needs only:

- `BACKEND_URL`
- `NEXT_PUBLIC_SITE_URL`

The frontend must never receive Supabase service-role keys, database passwords, JWT secrets, or Vercel tokens.

Backend local/prod names:

- `ENVIRONMENT`, `CORS_ORIGINS`, `PORT`, `ADMIN_API_KEY`
- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`, `SUPABASE_DB_URL`

When adding a variable, update the matching `.env.example` in the same commit. Set production values only in Vercel or Fly, never in git.

## Tests

Every new piece of code ships with a test. Husky runs gitleaks on staged changes and the frontend test suite on every commit.

### Frontend (Vitest)

- `npm run test:run`
- Utilities → `__tests__/utils/`
- Components → `__tests__/components/`
- API routes → `__tests__/api/`
- Data integrity → `__tests__/data/`

### Backend (Pytest)

- `cd backend && python -m pytest tests/ -q`
- API → `backend/tests/api/`
- Services → `backend/tests/services/`
- Utilities → `backend/tests/utils/`
