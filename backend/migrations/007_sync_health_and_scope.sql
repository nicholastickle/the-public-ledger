-- Sync completeness, current-session scope, and live statutory instruments.
-- Idempotent and safe on existing production rows: new columns are nullable
-- or have defaults, and existing bill/SI data is left in place until the next
-- sync backfills the new fields.

ALTER TABLE bills
    ADD COLUMN IF NOT EXISTS included_session_ids INTEGER[];

CREATE INDEX IF NOT EXISTS bills_included_session_ids_idx
    ON bills USING GIN (included_session_ids);

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS parliamentary_process_concluded BOOLEAN;

CREATE INDEX IF NOT EXISTS regulations_process_concluded_idx
    ON regulations (parliamentary_process_concluded);

-- Last-known Parliament session and per-job sync outcomes. The FastAPI
-- backend is the only reader/writer (service role); RLS stays enabled with
-- no policies, matching the other parliament tables.
CREATE TABLE IF NOT EXISTS sync_state (
    key TEXT PRIMARY KEY,
    value JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS sync_runs (
    id SERIAL PRIMARY KEY,
    job_name TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    success BOOLEAN,
    items_processed INTEGER,
    error TEXT,
    details JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS sync_runs_job_name_started_at_idx
    ON sync_runs (job_name, started_at DESC);

ALTER TABLE sync_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE sync_runs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE sync_state FROM PUBLIC, anon, authenticated;
REVOKE ALL ON TABLE sync_runs FROM PUBLIC, anon, authenticated;
