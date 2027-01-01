# TODO

This file tracks what is done, what to do next, and the longer product vision for The Public Ledger. Pick the next job from **Now**.

Last checked against the code and the public API on 31 December 2026.

---

## Done / current state

No secrets here. Production as of 31 December 2026:

- Frontend is on Vercel. The live site works at `https://the-public-ledger-omega.vercel.app`. `BACKEND_URL` points at `https://the-public-ledger-api.fly.dev`.
- Backend is on Fly.io: app `the-public-ledger-api`, London, one always-on machine. APScheduler runs in that process, so the app must stay at one machine until the scheduler is split out.
- Production database is Supabase project `the-public-ledger-prod` in `eu-west-2`. Migrations `001`–`006` are applied. The old test project has been deleted.
- GitHub Actions runs CI on pull requests and `main`. Merging `backend/**` to `main` deploys the backend to Fly. Fly's `release_command` runs `python migrate.py`.
- Admin/sync endpoints require `X-Admin-Key`. `migrate.py` never logs connection details.
- Local development uses the Supabase CLI plus `make setup`, `make dev`, `make stop`, `make reset`, `make seed`, and `make migrate`.
- Supabase security advisor findings from migration `006` are closed: `_migrations` has RLS, tally views use `security_invoker`, and `handle_new_user()` is not callable over the REST API.
- Bill and regulation sync is live: schema, `migrate.py`, Parliament API client, bill/division/regulation sync, scheduler, and the REST API.
- After the fresh production sync, the public API lists the 12 bill IDs that were missing on 9 August 2026. See the closed note under **Now**.

Public API snapshot on 31 December 2026 (`GET /api/v1/bills` and `/regulations`, read-only): 515 bills currently counted as active, 72 completed, 1 defeated, 15 withdrawn, 300 regulations. Of the 515 "active" bills, 204 are from session 40 and 311 are from earlier sessions.

---

## Now

These are the next few jobs.

- [ ] **Choose and buy a custom domain** — `thepublicledger.co.uk` does not appear to be ours (registered via Porkbun on 18 Sep 2026 by an unknown owner; it only shows a parked page). It has been removed from the sitemap and from the backend's `CORS_ORIGINS`. Once a domain is bought: add it to the Vercel project, set `NEXT_PUBLIC_SITE_URL`, and add it to `CORS_ORIGINS` on Fly.

- [ ] **Stale prior-session bills read as still active** — still true. The public API currently returns 515 bills for `status=active`. Only 204 of those are from the current session (40). The other 311 are from sessions 39, 38, 37, and 36, still flagged `is_act=false`, `is_defeated=false`, `bill_withdrawn=null`. Parliament's API never marks a lapsed bill as withdrawn, so sync never stops counting them. This inflates every "bills currently before Parliament" count that uses `get_active_bill_ids()` or the same frontend rule (`!is_act && !is_defeated && !bill_withdrawn`). Likely fix: scope "active" to the current `introduced_session_id`, or exclude prior sessions once a new one is underway.

- [ ] **Distinguish "no division called" from "not yet synced"** — still true in the database. `GET /bills/{bill_id}/stages` now returns every stage, including those with an empty `divisions` list, and the frontend types treat an empty list as "agreed without a vote". `DivisionSyncService` still writes nothing when its search finds no division, so an empty list can also mean "not synced yet". On 31 December 2026 the public stages for bills 3896, 4019, and 4124 all had empty `divisions` on every stage. Add a `checked_no_division` marker (or similar) once the sync has searched a stage and found nothing, so the results UI can say "Parliament agreed without a vote" only when that is actually known. The old `GET /bills/{bill_id}/result` endpoint is no longer in the code.

- [ ] **Frontend live-update polling** — still true. `GET /api/v1/votes/recent` exists on the backend. The frontend still fetches bills and regulations on the server with a 60-second cache, and nothing polls while the page is open. Add a client component that polls the recent-votes endpoint to (a) show a temporary "someone just voted yes/no" badge, and (b) refresh the bill and regulation tables without a manual reload.

Closed after the 31 December 2026 check:

- [x] **Bill sync dropping bills** — on 9 August 2026, 12 session-40 bills were missing from the old database. On 31 December 2026 all 12 IDs are present on the production API: 3094, 3381, 3896, 3897, 4019, 4022, 4030, 4035, 4044, 4065, 4080, 4083. The original root cause was never written down. If bills go missing again, start from the RSS poll versus the full sync.

---

## Next

- [ ] **Sentry error monitoring** — add Sentry to the backend (and frontend if useful) so production errors are tracked. The backend already lists Sentry in its conventions; it is not wired up.

- [ ] **Supabase Auth for voting** — the vote API can already cast a vote for a signed-in user, but there is no sign-up or login UI, and the frontend does not yet keep a Supabase session. Needed before real public voting.

---

## Later / vision

Keep these as the product direction. They are not the next coding jobs.

### Identity & Verification

#### Accepted Verification Methods (UK)
- [ ] UK Passport (NFC chip read)
- [ ] UK Driving Licence
- [ ] National Insurance + bank account match
- [ ] GOV.UK One Login (government digital ID)
- [ ] Yoti (or another verification provider) for document and liveness checks

#### Verification Flow
- [ ] User downloads app and creates anonymous account (email + password)
- [ ] User is prompted to verify identity to unlock voting
- [ ] Document scan via in-app camera — liveness check + NFC chip read for passports
- [ ] Face match against document photo (biometric liveness detection)
- [ ] Verification status stored as a cryptographic token — platform never stores raw document data
- [ ] Duplicate detection via biometric hash comparison to enforce one verified identity per human

#### Architecture
- [ ] Raw biometric and document data processed entirely by the verification provider (Onfido / Yoti)
- [ ] Platform receives only: verified / not verified + a unique cryptographic identifier
- [ ] Cryptographic identifier must be non-reversible — cannot be used to reveal identity
- [ ] Voting records stored separately from identity — votes must not be linkable to a person, even internally
- [ ] Full GDPR Article 9 compliance (special category biometric data)

#### Verification Levels
- [ ] **Level 1 — Unverified:** browse and read only
- [ ] **Level 2 — Email verified:** browse, read, set alerts, bookmark
- [ ] **Level 3 — Identity verified:** can vote on national issues

### Responsive Design & Native App

- [ ] Plan for an eventual native app (React Native or similar)

### Public Vote Engine

- [ ] National government vote scheduled on a regular basis — citizens choose between registered political parties
- [ ] Shadow parliament: citizens vote on the same bills / regulations and motions currently before parliament
- [ ] Live results of parliament votes shown alongside public position
- [ ] Historical archive of all votes with outcome tracking
- [ ] Comparison view: platform result vs. contemporary polling data vs. actual parliamentary vote

### Vote Integrity

- [ ] Votes committed to an append-only, immutable log
- [ ] Blockchain anchoring for a full audit trail
- [ ] Daily hash anchoring of vote tallies, as a cheaper alternative to blockchain
- [ ] Results cannot be deleted or retroactively altered
- [ ] Public audit: vote tallies independently verifiable by anyone

The `votes` table is already append-only at the database layer (insert and select own row only). The public audit trail is not built yet.

### Anti-Manipulation

- [ ] Anomaly detection: sudden vote surges flagged for review
- [ ] Results hidden until after the user has voted (no social pressure — exit poll model)
- [ ] All vote questions written to a strict neutrality standard

The board UI currently shows tallies without waiting for a vote (`revealed = true`).

### Government Activity Feed

- [ ] Real-time stream of parliamentary activity
- [ ] Breaking alerts for major votes, emergency legislation, and budget announcements
