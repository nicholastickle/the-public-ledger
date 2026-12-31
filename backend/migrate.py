"""
Migration runner. Reads SUPABASE_DB_URL from the environment, or from backend/.env
for local development. Production keeps this value as a Fly secret.
Run before starting the server: python migrate.py
On Fly.io wire this up as a release_command in fly.toml.
"""
import logging
import os
import sys
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

# Local `backend/.env` may set SUPABASE_DB_URL to the local Postgres URL.
# Existing process env (Fly secrets, exported vars) always wins.
load_dotenv(Path(__file__).parent / ".env", override=False)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def run_migrations(db_url: str) -> None:
    conn = psycopg2.connect(db_url)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS _migrations (
                    name TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
            """)
            # Fresh databases must not expose this ledger over the REST API.
            # Table owner / service role still bypass RLS, so migrate.py keeps working.
            cur.execute("ALTER TABLE _migrations ENABLE ROW LEVEL SECURITY")
            cur.execute("REVOKE ALL ON TABLE _migrations FROM PUBLIC, anon, authenticated")
            conn.commit()

            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                name = path.name
                cur.execute("SELECT name FROM _migrations WHERE name = %s", (name,))
                if cur.fetchone():
                    logger.info("Skipping %s (already applied)", name)
                    continue
                logger.info("Applying %s", name)
                cur.execute(path.read_text())
                cur.execute("INSERT INTO _migrations (name) VALUES (%s)", (name,))
                conn.commit()
                logger.info("Applied %s", name)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    db_url = os.environ.get("SUPABASE_DB_URL")
    if not db_url:
        logger.error("SUPABASE_DB_URL environment variable not set")
        sys.exit(1)
    try:
        run_migrations(db_url)
    except psycopg2.Error as exc:
        # Never log the exception text: psycopg2 errors can echo the DSN,
        # host or password. Log only the error class and SQLSTATE code.
        logger.error(
            "Migration failed: %s (pgcode=%s)",
            type(exc).__name__,
            getattr(exc, "pgcode", None),
        )
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        logger.error("Migration failed: %s", type(exc).__name__)
        sys.exit(1)
    logger.info("All migrations complete")
