-- Parliament Acts flag, statutory-instrument outcomes, and proposed-negative
-- sifting. Idempotent and safe on existing production rows: new columns are
-- nullable or default false, and existing data is left in place until the
-- next sync backfills the new fields.

ALTER TABLE bills
    ADD COLUMN IF NOT EXISTS passed_under_parliament_acts BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE bills
    ADD COLUMN IF NOT EXISTS parliament_acts_signal TEXT;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS outcome TEXT;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS outcome_date TIMESTAMPTZ;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS prayer_status TEXT;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS came_into_force BOOLEAN;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS sifting_result TEXT;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS sifting_deadline TIMESTAMPTZ;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS recommended_for_procedure_change BOOLEAN;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS preceded_by_instrument_id TEXT;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS followed_by_instrument_id TEXT;

ALTER TABLE regulations
    ADD COLUMN IF NOT EXISTS process_concluded_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS bills_parliament_acts_idx
    ON bills (passed_under_parliament_acts);

CREATE INDEX IF NOT EXISTS regulations_outcome_idx
    ON regulations (outcome);

CREATE INDEX IF NOT EXISTS regulations_process_concluded_at_idx
    ON regulations (process_concluded_at DESC);
