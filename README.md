# The Public Ledger

An unofficial public voting platform for UK citizens — giving the public a direct, transparent voice on government and societal issues.

## What is The Public Ledger?

The Public Ledger is an open platform where British citizens can vote on the issues that matter to them — from government policy to societal concerns. It exists to provide a realistic, data-driven snapshot of what the public actually wants from those in power, without waiting for official polls or elections.

Regular votes are scheduled on a range of topics. As participation grows, the platform aims to reduce the reliance on traditional polling by providing more frequent, direct insight into public opinion.

## Guiding Principles

- **Transparency** — All voting results are recorded on-chain and publicly available
- **Verification** — One verified person, one vote per issue
- **Neutrality** — The platform has no political affiliation or opinion. We show only what the public thinks
- **Privacy** — All voters and votes are anonymous. Identity verification data is never used, sold, or profited on
- **Open Source** — The entire codebase shall be open source to give full transparency on the data processing and scoring engines

## How It Works

- **Scheduled votes** are published on a regular basis covering government and societal topics
- **Your vote is anonymous** — participation is private, results are public
- **All results are recorded on a blockchain**, making them verifiable and tamper-proof
- **The entire codebase is publicly visible** — full transparency, no black boxes

## Who Can Vote?

The Public Ledger is currently available to **UK residents only**.

To participate, you must be a British citizen aged 18 or over, and verify your identity through one of our trusted verification partners. This ensures every vote counts once and counts legitimately.

## The Name

The Public Ledger takes its name from one of the world's longest-running newspapers. Founded in London in 1760 by John Newbery, the original *Public Ledger* published commodity prices alongside political, commercial, and societal news and commentary — making public information freely available at a time when it was tightly controlled. It was London's fourth daily newspaper, born in an era when the press was beginning to find its independence from political patronage.

The original publication eventually folded in the late 20th century, unable to adapt to a changing world. This platform borrows its name and spirit: the idea that public information — including what the public actually thinks — should be open, recorded, and accessible to all.

## Tech Stack

- **Frontend** — Next.js 16 (App Router), TypeScript, Tailwind CSS v4, hosted on Vercel
- **Backend** — FastAPI (Python 3.12), APScheduler for background sync jobs, hosted on Fly.io (London)
- **Database** — Supabase (Postgres + Auth), provisioned via the Vercel Marketplace integration
- **Data** — UK Parliament Bills API, Commons Votes API, Lords Votes API, Statutory Instruments API (all public, no key required)

### Local development

Use this when you want to run and test the whole app on your own computer. Local development uses a **local** database. It does not talk to the live site, the live Fly backend, or the production Supabase project.

#### What you need to install (Mac)

1. **Homebrew** — the Mac package manager. If you do not already have it, paste this into Terminal:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

2. **Docker Desktop** — runs the local database. Install from [docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/), open the app, and wait until it says Docker is running.

3. **The rest of the tools:**

```bash
brew install supabase/tap/supabase python@3.12 node git
```

You also need `make`, which comes with Apple's Command Line Tools (`xcode-select --install` if `make` is missing).

#### First-time setup

In Terminal, go to the project folder, then run:

```bash
make setup
```

That installs the Python and JavaScript packages, copies the example env files, starts a local Supabase database in Docker, and creates the tables. The first run can take several minutes while Docker downloads images.

#### Daily workflow

1. Create a branch for your change (`git checkout -b my-change`).
2. Start everything:

```bash
make dev
```

3. Open [http://localhost:3000](http://localhost:3000). The first start also pulls current UK Parliament bills and regulations into your local database so the pages are not empty. That sync can take a few minutes.
4. When you are finished:

```bash
make stop
```

5. Open a pull request. GitHub runs the automated checks, and Vercel builds a preview of the frontend. After review, merging to `main` is what updates production (Vercel for the site, Fly.io for the backend).

Useful addresses while it is running:

| What | Address |
|---|---|
| Website | http://localhost:3000 |
| Backend health check | http://localhost:8000/health |
| Local Supabase Studio (database browser) | http://127.0.0.1:54323 |

Other commands:

```bash
make seed     # pull Parliament data into the local database again
make migrate  # apply new files from backend/migrations/
make reset    # wipe the local database and recreate the empty tables
```

`backend/migrations/` is the only schema source. The local stack applies those files with `migrate.py`, the same runner production uses. Do not copy them into `supabase/migrations/`.

The tracker keeps every bill in the current parliamentary session (all bill types, including carry-over and revival) and every statutory instrument whose parliamentary process has not concluded. `GET /api/v1/health` reports last successful sync times and counts. After a backend deploy, trigger `POST /api/v1/admin/sync` and `POST /api/v1/admin/regulations/sync` once to backfill.

To apply a new migration on an already-running local stack: `git pull`, then `make migrate`. In local Studio (`http://127.0.0.1:54323`) the `_migrations` table should no longer show as unrestricted after migration 006.

#### Reset the local database

If the local data looks wrong or you want a clean start:

```bash
make reset
make dev
```

`make reset` deletes local data only. It does not touch production.

The example env files (`backend/.env.example` and `frontend/.env.example`) list variable names only. `make dev` writes local values into `backend/.env` and `frontend/.env.local`. The frontend only needs `BACKEND_URL` and `NEXT_PUBLIC_SITE_URL`. Do not paste production keys into any env file, and do not run `vercel env pull` into this repo. This repository is public.

### Deploying the backend (Fly.io)

The API runs on Fly.io in London (`lhr`) as **one always-on machine**. APScheduler lives in the API process, so do not scale above one machine until the scheduler is split out — extra machines would duplicate the 5/30 min and nightly sync jobs.

One-time setup (owner):

1. Create a [Fly.io](https://fly.io) account and install [`flyctl`](https://fly.io/docs/flyctl/install/).
2. From `backend/`: `fly apps create the-public-ledger-api` (or rename `app` in `backend/fly.toml` first).
3. Set Fly secrets (never commit these):

```bash
cd backend
fly secrets set \
  SUPABASE_URL="..." \
  SUPABASE_SERVICE_ROLE_KEY="..." \
  SUPABASE_DB_URL="..." \
  ADMIN_API_KEY="..." \
  CORS_ORIGINS='["https://your-frontend.example"]' \
  ENVIRONMENT="production"
```

4. Create a Fly deploy token (`fly tokens create deploy`) and add it to the GitHub repo as the Actions secret `FLY_API_TOKEN`.
5. Point the Vercel frontend `BACKEND_URL` at the Fly app URL (e.g. `https://the-public-ledger-api.fly.dev`).

After that, a push to `main` that touches `backend/**` runs `.github/workflows/deploy-backend.yml` (`flyctl deploy --remote-only`). Migrations run first as the Fly `release_command` (`python migrate.py`). You can also deploy by hand from `backend/` with `fly deploy`.

Required secrets:

| Where | Name |
|---|---|
| GitHub Actions | `FLY_API_TOKEN` |
| Fly.io | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_DB_URL`, `ADMIN_API_KEY`, `CORS_ORIGINS`, `ENVIRONMENT` |

## Contributing

Want to help build The Public Ledger? Contributions are welcome — whether that's code, design, ideas, or feedback.

Reach out to get involved.

## Sponsorship

If you believe in what The Public Ledger is trying to do, consider supporting the project financially. See the [sponsorship issue](https://github.com/nicholastickle/the-public-ledger/issues/1) for details on how to help.
