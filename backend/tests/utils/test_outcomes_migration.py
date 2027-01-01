from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def test_migration_009_adds_parliament_acts_and_si_outcomes() -> None:
    sql = (MIGRATIONS / "009_parliament_acts_si_outcomes.sql").read_text()
    assert "passed_under_parliament_acts" in sql
    assert "ADD COLUMN IF NOT EXISTS outcome TEXT" in sql
    assert "sifting_result" in sql
    assert "followed_by_instrument_id" in sql
