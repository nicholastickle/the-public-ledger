import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from write_local_env import apply_status, parse_status  # noqa: E402


LOCAL_STATUS = {
    "API_URL": "http://127.0.0.1:54321",
    "DB_URL": "postgresql://postgres:postgres@127.0.0.1:54322/postgres",
    "ANON_KEY": "local-anon",
    "SERVICE_ROLE_KEY": "local-service",
}


def test_parse_status_accepts_local_urls() -> None:
    parsed = parse_status(json.dumps(LOCAL_STATUS))
    assert parsed["API_URL"] == "http://127.0.0.1:54321"
    assert parsed["SERVICE_ROLE_KEY"] == "local-service"


def test_parse_status_rejects_remote_urls() -> None:
    remote = {**LOCAL_STATUS, "API_URL": "https://example.supabase.co"}
    with pytest.raises(ValueError, match="non-local"):
        parse_status(json.dumps(remote))


def test_apply_status_points_env_files_at_local_stack() -> None:
    backend, frontend = apply_status(
        LOCAL_STATUS,
        "SUPABASE_URL=\nADMIN_API_KEY=local-dev-only-admin-key\n",
        "BACKEND_URL=http://localhost:8000\n",
    )
    assert "SUPABASE_URL=http://127.0.0.1:54321" in backend
    assert "SUPABASE_DB_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres" in backend
    assert "BACKEND_URL=http://localhost:8000" in frontend
    assert "NEXT_PUBLIC_SITE_URL=http://localhost:3000" in frontend
    assert "SUPABASE" not in frontend
    assert "supabase.co" not in backend
    assert "supabase.co" not in frontend
