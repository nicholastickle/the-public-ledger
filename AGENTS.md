# Agent instructions

Read `CLAUDE.md` in full before changing this repo. The secrets rules below also apply if you skip the rest.

## Secrets and safety

This repository is **public**.

- Never open, `cat`, `grep`, print, summarise, screenshot, or paste `.env`, `.env.local`, `.env.*`, or any other secret file. The only env files you may read are `frontend/.env.example` and `backend/.env.example`.
- Use `.env.example` for variable names only.
- Never run `vercel env pull`, `flyctl secrets` / `fly secrets` commands that reveal values, or `supabase` commands that print keys, passwords, JWTs, or connection strings.
- Never paste secrets into chat, logs, pull requests, commits, issues, or screenshots.
- Local development uses only the local Supabase stack and its default local keys. Never point local dev at production.
- Production secrets live only in Fly.io and in Vercel production/preview settings.
- If a secret is exposed, stop and tell the user to rotate it. Do not repeat the value.

`.cursorignore` hides secret files from Agent and Tab. Terminal commands and MCP tools can still read those files, so these rules still apply.
