from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"
MIGRATE_PY = Path(__file__).resolve().parents[2] / "migrate.py"


def test_migration_006_hardens_public_schema() -> None:
    sql = (MIGRATIONS / "006_supabase_security_hardening.sql").read_text()
    assert "ALTER TABLE IF EXISTS public._migrations ENABLE ROW LEVEL SECURITY" in sql
    assert "security_invoker = true" in sql
    assert "bill_vote_tallies" in sql
    assert "regulation_vote_tallies" in sql
    assert "REVOKE ALL ON FUNCTION public.handle_new_user()" in sql
    # Parliament tables stay locked down; 006 must not add anon read policies.
    assert "CREATE POLICY" not in sql


def test_migrate_py_enables_rls_on_migrations_ledger() -> None:
    source = MIGRATE_PY.read_text()
    assert "CREATE TABLE IF NOT EXISTS _migrations" in source
    assert "ALTER TABLE _migrations ENABLE ROW LEVEL SECURITY" in source
    assert "REVOKE ALL ON TABLE _migrations FROM PUBLIC, anon, authenticated" in source
