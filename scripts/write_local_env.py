"""Fill local env files from `supabase status` without pointing at production.

The local Supabase keys are public development defaults, not production secrets.
This script refuses to write a non-local Supabase URL.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
BACKEND_ENV = ROOT / "backend" / ".env"
FRONTEND_ENV = ROOT / "frontend" / ".env.local"
BACKEND_EXAMPLE = ROOT / "backend" / ".env.example"
FRONTEND_EXAMPLE = ROOT / "frontend" / ".env.example"

LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def _is_local_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.hostname in LOCAL_HOSTS


def parse_status(payload: str) -> dict[str, str]:
    data = json.loads(payload)
    mapping = {
        "API_URL": data.get("API_URL") or data.get("api_url") or "",
        "DB_URL": data.get("DB_URL") or data.get("db_url") or "",
        "ANON_KEY": data.get("ANON_KEY") or data.get("anon_key") or data.get("PUBLISHABLE_KEY") or "",
        "SERVICE_ROLE_KEY": (
            data.get("SERVICE_ROLE_KEY")
            or data.get("service_role_key")
            or data.get("SECRET_KEY")
            or ""
        ),
    }
    if not mapping["API_URL"] or not mapping["DB_URL"]:
        raise ValueError("supabase status did not include API_URL and DB_URL")
    if not _is_local_url(mapping["API_URL"]) or not _is_local_url(mapping["DB_URL"]):
        raise ValueError("refusing to write non-local Supabase URLs into env files")
    return mapping


def _upsert(contents: str, key: str, value: str) -> str:
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
    line = f"{key}={value}"
    if pattern.search(contents):
        return pattern.sub(line, contents)
    suffix = "" if contents.endswith("\n") or contents == "" else "\n"
    return f"{contents}{suffix}{line}\n"


def apply_status(status: dict[str, str], backend_text: str, frontend_text: str) -> tuple[str, str]:
    backend = backend_text
    backend = _upsert(backend, "SUPABASE_URL", status["API_URL"])
    backend = _upsert(backend, "SUPABASE_SERVICE_ROLE_KEY", status["SERVICE_ROLE_KEY"])
    backend = _upsert(backend, "SUPABASE_ANON_KEY", status["ANON_KEY"])
    backend = _upsert(backend, "SUPABASE_DB_URL", status["DB_URL"])
    frontend = frontend_text
    frontend = _upsert(frontend, "BACKEND_URL", "http://localhost:8000")
    frontend = _upsert(frontend, "NEXT_PUBLIC_SUPABASE_URL", status["API_URL"])
    frontend = _upsert(frontend, "NEXT_PUBLIC_SUPABASE_ANON_KEY", status["ANON_KEY"])
    return backend, frontend


def _read_or_example(path: Path, example: Path) -> str:
    if path.exists():
        return path.read_text()
    return example.read_text()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--status-json",
        help="Raw supabase status JSON. If omitted, runs `supabase status -o json`.",
    )
    args = parser.parse_args(argv)

    payload = args.status_json
    if payload is None:
        result = subprocess.run(
            ["supabase", "status", "-o", "json"],
            check=True,
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        payload = result.stdout

    status = parse_status(payload)
    backend, frontend = apply_status(
        status,
        _read_or_example(BACKEND_ENV, BACKEND_EXAMPLE),
        _read_or_example(FRONTEND_ENV, FRONTEND_EXAMPLE),
    )
    BACKEND_ENV.write_text(backend)
    FRONTEND_ENV.write_text(frontend)
    print(f"Wrote local env files pointing at {status['API_URL']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
