#!/usr/bin/env bash
# Local development helper for The Public Ledger.
# Usage: ./scripts/dev.sh {setup|start|stop|reset|seed|migrate}
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STATE_DIR="$ROOT/.local-dev"
BACKEND_PID="$STATE_DIR/backend.pid"
FRONTEND_PID="$STATE_DIR/frontend.pid"
BACKEND_LOG="$STATE_DIR/backend.log"
FRONTEND_LOG="$STATE_DIR/frontend.log"

mkdir -p "$STATE_DIR"

need() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

docker_ok() {
  docker info >/dev/null 2>&1
}

ensure_env_files() {
  if [[ ! -f "$ROOT/backend/.env" ]]; then
    cp "$ROOT/backend/.env.example" "$ROOT/backend/.env"
    echo "Created backend/.env from backend/.env.example"
  fi
  if [[ ! -f "$ROOT/frontend/.env.local" ]]; then
    cp "$ROOT/frontend/.env.example" "$ROOT/frontend/.env.local"
    echo "Created frontend/.env.local from frontend/.env.example"
  fi
}

ensure_python() {
  if [[ ! -x "$ROOT/backend/.venv/bin/python" ]]; then
    echo "Creating backend virtualenv…"
    python3 -m venv "$ROOT/backend/.venv"
  fi
  "$ROOT/backend/.venv/bin/pip" install -q -r "$ROOT/backend/requirements.txt"
}

ensure_node() {
  if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
    echo "Installing frontend dependencies…"
    (cd "$ROOT/frontend" && npm install)
  fi
}

supabase_running() {
  (cd "$ROOT" && supabase status >/dev/null 2>&1)
}

start_supabase() {
  need supabase
  if ! docker_ok; then
    echo "Docker is not running. Start Docker Desktop (or your container runtime) and try again." >&2
    exit 1
  fi
  if supabase_running; then
    echo "Local Supabase is already running."
  else
    echo "Starting local Supabase (first run downloads Docker images)…"
    (cd "$ROOT" && supabase start)
  fi
  python3 "$ROOT/scripts/write_local_env.py"
}

run_migrations() {
  echo "Applying backend/migrations via migrate.py…"
  (
    cd "$ROOT/backend"
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
    .venv/bin/python migrate.py
  )
}

pid_alive() {
  local pid_file="$1"
  [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" >/dev/null 2>&1
}

start_backend() {
  if pid_alive "$BACKEND_PID"; then
    echo "Backend already running (pid $(cat "$BACKEND_PID"))."
    return
  fi
  echo "Starting backend on http://localhost:8000 …"
  (
    cd "$ROOT/backend"
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
    nohup .venv/bin/python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000 \
      >"$BACKEND_LOG" 2>&1 &
    echo $! >"$BACKEND_PID"
  )
}

start_frontend() {
  if pid_alive "$FRONTEND_PID"; then
    echo "Frontend already running (pid $(cat "$FRONTEND_PID"))."
    return
  fi
  echo "Starting frontend on http://localhost:3000 …"
  (
    cd "$ROOT/frontend"
    nohup npm run dev >"$FRONTEND_LOG" 2>&1 &
    echo $! >"$FRONTEND_PID"
  )
}

wait_for() {
  local url="$1"
  local label="$2"
  local i
  for i in $(seq 1 60); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      echo "$label is ready."
      return 0
    fi
    sleep 1
  done
  echo "$label did not become ready. Check $STATE_DIR/*.log" >&2
  return 1
}

stop_pid() {
  local pid_file="$1"
  local label="$2"
  if pid_alive "$pid_file"; then
    local pid
    pid="$(cat "$pid_file")"
    echo "Stopping $label (pid $pid)…"
    kill "$pid" >/dev/null 2>&1 || true
    # uvicorn --reload and next dev spawn children
    pkill -P "$pid" >/dev/null 2>&1 || true
    sleep 1
    kill -9 "$pid" >/dev/null 2>&1 || true
  fi
  rm -f "$pid_file"
}

admin_key() {
  (
    cd "$ROOT/backend"
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
    printf '%s' "${ADMIN_API_KEY:-}"
  )
}

seed_data() {
  local key
  key="$(admin_key)"
  if [[ -z "$key" ]]; then
    echo "ADMIN_API_KEY is empty in backend/.env — cannot seed." >&2
    exit 1
  fi
  wait_for "http://127.0.0.1:8000/health" "Backend"
  echo "Triggering Parliament sync against the local backend…"
  curl -fsS -X POST "http://127.0.0.1:8000/api/v1/admin/sync" \
    -H "X-Admin-Key: $key" >/dev/null
  curl -fsS -X POST "http://127.0.0.1:8000/api/v1/admin/regulations/sync" \
    -H "X-Admin-Key: $key" >/dev/null
  echo "Sync started. Waiting for bills to appear in the local database…"
  local i
  for i in $(seq 1 90); do
    local count
    count="$(curl -fsS "http://127.0.0.1:8000/api/v1/bills?take=1" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))')"
    if [[ "$count" != "0" ]]; then
      echo "Local database now has bill data."
      return 0
    fi
    sleep 2
  done
  echo "Sync is still running or returned no bills yet. Check $BACKEND_LOG" >&2
  return 1
}

cmd_setup() {
  need python3
  need node
  need npm
  need curl
  ensure_python
  ensure_node
  ensure_env_files
  start_supabase
  run_migrations
  echo
  echo "First-time setup complete. Next: make dev"
}

cmd_start() {
  need curl
  ensure_python
  ensure_node
  ensure_env_files
  start_supabase
  run_migrations
  start_backend
  start_frontend
  wait_for "http://127.0.0.1:8000/health" "Backend"
  wait_for "http://127.0.0.1:3000" "Frontend"
  # Seed only when the local bills table is empty, so daily starts stay fast.
  local count
  count="$(curl -fsS "http://127.0.0.1:8000/api/v1/bills?take=1" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))' || echo 0)"
  if [[ "$count" == "0" ]]; then
    seed_data || true
  fi
  echo
  echo "The Public Ledger is running locally:"
  echo "  Frontend:  http://localhost:3000"
  echo "  Backend:   http://localhost:8000/health"
  echo "  Studio:    http://127.0.0.1:54323"
  echo "  Logs:      $STATE_DIR"
  echo "Stop with: make stop"
}

cmd_stop() {
  stop_pid "$FRONTEND_PID" "frontend"
  stop_pid "$BACKEND_PID" "backend"
  if command -v supabase >/dev/null 2>&1 && supabase_running; then
    echo "Stopping local Supabase…"
    (cd "$ROOT" && supabase stop)
  fi
  echo "Local stack stopped."
}

cmd_reset() {
  need supabase
  stop_pid "$FRONTEND_PID" "frontend"
  stop_pid "$BACKEND_PID" "backend"
  echo "Resetting the local database (this deletes local data)…"
  (cd "$ROOT" && supabase stop --no-backup)
  start_supabase
  run_migrations
  echo "Local database reset and migrations re-applied."
  echo "Start the app with make dev, then make seed if you want Parliament data again."
}

cmd_migrate() {
  ensure_env_files
  start_supabase
  run_migrations
}

usage() {
  cat <<'EOF'
Usage: ./scripts/dev.sh {setup|start|stop|reset|seed|migrate}

  setup    First-time install: Python venv, npm packages, env files, Supabase, migrations
  start    Start Supabase, apply migrations, run backend + frontend (and seed if empty)
  stop     Stop frontend, backend, and local Supabase
  reset    Wipe the local database, start Supabase again, re-apply migrations
  seed     Pull current Parliament bills and regulations into the local database
  migrate  Apply backend/migrations to the local database
EOF
}

case "${1:-}" in
  setup) cmd_setup ;;
  start) cmd_start ;;
  stop) cmd_stop ;;
  reset) cmd_reset ;;
  seed) seed_data ;;
  migrate) cmd_migrate ;;
  *) usage; exit 1 ;;
esac
