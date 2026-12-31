import logging
from datetime import datetime, timezone
from typing import Any

from supabase import Client

logger = logging.getLogger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SyncHealthService:
    """Persists current-session metadata and per-job sync outcomes."""

    def __init__(self, supabase: Client) -> None:
        self._db = supabase

    def set_state(self, key: str, value: Any) -> None:
        try:
            self._db.table("sync_state").upsert(
                {"key": key, "value": value, "updated_at": _now()},
                on_conflict="key",
            ).execute()
        except Exception:
            logger.exception("Failed to write sync_state %s", key)

    def get_state(self, key: str) -> Any:
        try:
            result = (
                self._db.table("sync_state")
                .select("value")
                .eq("key", key)
                .limit(1)
                .execute()
            )
        except Exception:
            logger.exception("Failed to read sync_state %s", key)
            return None
        rows = result.data or []
        if not rows:
            return None
        return rows[0].get("value")

    def start_run(self, job_name: str) -> int | None:
        try:
            result = (
                self._db.table("sync_runs")
                .insert({"job_name": job_name, "started_at": _now()})
                .execute()
            )
            rows = result.data or []
            if rows:
                return rows[0].get("id")
        except Exception:
            logger.exception("Failed to start sync_runs row for %s", job_name)
        return None

    def finish_run(
        self,
        run_id: int | None,
        *,
        success: bool,
        items_processed: int | None = None,
        error: str | None = None,
        details: dict | None = None,
    ) -> None:
        if run_id is None:
            return
        try:
            self._db.table("sync_runs").update(
                {
                    "finished_at": _now(),
                    "success": success,
                    "items_processed": items_processed,
                    "error": error,
                    "details": details,
                }
            ).eq("id", run_id).execute()
        except Exception:
            logger.exception("Failed to finish sync_runs row %s", run_id)

    def latest_runs(self, limit: int = 20) -> list[dict]:
        try:
            result = (
                self._db.table("sync_runs")
                .select(
                    "id, job_name, started_at, finished_at, success, "
                    "items_processed, error, details"
                )
                .order("started_at", desc=True)
                .limit(limit)
                .execute()
            )
            return result.data or []
        except Exception:
            logger.exception("Failed to read sync_runs")
            return []

    def latest_success(self, job_name: str) -> dict | None:
        try:
            result = (
                self._db.table("sync_runs")
                .select(
                    "id, job_name, started_at, finished_at, success, "
                    "items_processed, error, details"
                )
                .eq("job_name", job_name)
                .eq("success", True)
                .order("started_at", desc=True)
                .limit(1)
                .execute()
            )
            rows = result.data or []
            return rows[0] if rows else None
        except Exception:
            logger.exception("Failed to read latest successful run for %s", job_name)
            return None
