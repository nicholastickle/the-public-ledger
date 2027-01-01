from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def test_migration_007_adds_scope_and_sync_health() -> None:
    sql = (MIGRATIONS / "007_sync_health_and_scope.sql").read_text()
    assert "ADD COLUMN IF NOT EXISTS included_session_ids INTEGER[]" in sql
    assert "ADD COLUMN IF NOT EXISTS parliamentary_process_concluded BOOLEAN" in sql
    assert "CREATE TABLE IF NOT EXISTS sync_state" in sql
    assert "CREATE TABLE IF NOT EXISTS sync_runs" in sql
    assert "ENABLE ROW LEVEL SECURITY" in sql
