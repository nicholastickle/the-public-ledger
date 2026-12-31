from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_backend_env_example_points_at_local_supabase() -> None:
    text = (ROOT / "backend" / ".env.example").read_text()
    assert "SUPABASE_URL=http://127.0.0.1:54321" in text
    assert "SUPABASE_DB_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres" in text
    assert "localhost:3000" in text
    assert "supabase.co" not in text
    assert "fly.dev" not in text


def test_frontend_env_example_points_at_local_backend() -> None:
    text = (ROOT / "frontend" / ".env.example").read_text()
    assert "BACKEND_URL=http://localhost:8000" in text
    assert "NEXT_PUBLIC_SUPABASE_URL=http://127.0.0.1:54321" in text
    assert "supabase.co" not in text
    assert "fly.dev" not in text
