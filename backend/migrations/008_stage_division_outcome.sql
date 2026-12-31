-- Record whether a bill stage was checked for a parliamentary division.
-- NULL  = not yet searched (indistinguishable from "not synced" before this)
-- 'division' = at least one matching division was stored
-- 'no_division' = the sitting window was searched and no division was found
--                 (the stage was agreed without a vote / "on the nod")
-- Idempotent and safe on existing rows: new columns are nullable.

ALTER TABLE bill_stages
    ADD COLUMN IF NOT EXISTS division_outcome TEXT;

ALTER TABLE bill_stages
    ADD COLUMN IF NOT EXISTS division_checked_at TIMESTAMPTZ;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'bill_stages_division_outcome_check'
    ) THEN
        ALTER TABLE bill_stages
            ADD CONSTRAINT bill_stages_division_outcome_check
            CHECK (
                division_outcome IS NULL
                OR division_outcome IN ('division', 'no_division')
            );
    END IF;
END $$;
