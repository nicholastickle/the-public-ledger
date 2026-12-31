# Supabase (local)

This directory holds the local Supabase CLI config (`config.jsonc`). Commit it. Do not commit `.temp/` or any secrets.

**Schema source of truth is `backend/migrations/*.sql`**, applied by `backend/migrate.py`. Do not copy those files into `supabase/migrations/` — that would create a second, diverging schema. Local data comes from the backend admin sync endpoints after the API is running (`make seed`).

See the root `README.md` section **Local development**.
