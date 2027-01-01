from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def test_migration_008_adds_division_outcome() -> None:
    sql = (MIGRATIONS / "008_stage_division_outcome.sql").read_text()
    assert "ADD COLUMN IF NOT EXISTS division_outcome TEXT" in sql
    assert "no_division" in sql
    assert "bill_stages_division_outcome_check" in sql
