from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_backend_env_example_lists_names_only() -> None:
    text = (ROOT / "backend" / ".env.example").read_text()
    for name in (
        "ENVIRONMENT",
        "CORS_ORIGINS",
        "PORT",
        "ADMIN_API_KEY",
        "SUPABASE_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
        "SUPABASE_ANON_KEY",
        "SUPABASE_DB_URL",
    ):
        assert f"{name}=" in text
    assert "eyJ" not in text
    assert "supabase.co" not in text
    assert "fly.dev" not in text


def test_frontend_env_example_lists_only_frontend_names() -> None:
    text = (ROOT / "frontend" / ".env.example").read_text()
    assert "BACKEND_URL=" in text
    assert "NEXT_PUBLIC_SITE_URL=" in text
    assert "SUPABASE" not in text
    assert "eyJ" not in text
    assert "supabase.co" not in text
    assert "fly.dev" not in text
