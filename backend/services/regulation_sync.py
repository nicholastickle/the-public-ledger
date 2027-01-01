import logging

from supabase import Client

from services.db_query import fetch_all_rows
from services.parliament_client import ParliamentClient

logger = logging.getLogger(__name__)

# Live instruments are those whose parliamentary process has not concluded.
# The SI register also holds thousands of historical instruments; those stay
# out of the live product unless they were synced previously.
LIVE_PAGE_SIZE = 50


class RegulationSyncService:
    def __init__(self, supabase: Client, parliament: ParliamentClient) -> None:
        self._db = supabase
        self._parliament = parliament

    async def sync_recent(self) -> dict:
        """Sync every statutory instrument currently before Parliament.

        Uses ParliamentaryProcessConcluded=false rather than a fixed recent
        window. The previous 3×100 page cap stored 300 instruments and still
        missed older drafts whose process had not concluded.
        """
        logger.info("Syncing statutory instruments whose parliamentary process is open")
        live_ids: list[str] = []
        skip = 0
        failed = 0
        while True:
            data = await self._parliament.get_statutory_instruments(
                skip=skip,
                take=LIVE_PAGE_SIZE,
                parliamentary_process_concluded=False,
            )
            items = data.get("items") or []
            if not items:
                break
            for wrapped in items:
                summary = wrapped.get("value") or {}
                instrument_id = summary.get("id")
                if not instrument_id:
                    continue
                try:
                    self._upsert_summary(summary, concluded=False)
                    live_ids.append(instrument_id)
                except Exception:
                    failed += 1
                    logger.exception("Failed to upsert SI %s", instrument_id)
            total = data.get("totalResults", 0)
            skip += LIVE_PAGE_SIZE
            if skip >= total:
                break

        marked_concluded = self._mark_missing_as_concluded(set(live_ids))
        logger.info(
            "Live statutory instrument sync complete — %d processed, %d failed, %d marked concluded",
            len(live_ids),
            failed,
            marked_concluded,
        )
        return {
            "live": len(live_ids),
            "failed": failed,
            "marked_concluded": marked_concluded,
            "ids": live_ids,
        }

    async def sync_details(self) -> dict:
        """Backfill detail fields for every instrument whose process is still open."""
        logger.info("Backfilling statutory instrument detail fields")
        def build_live_query():
            return (
                self._db.table("regulations")
                .select("id")
                .eq("parliamentary_process_concluded", False)
                .order("id")
            )

        ids = [row["id"] for row in fetch_all_rows(build_live_query)]
        # Pre-migration rows have a null flag; include those too so a first
        # sync after deploy still fills detail_url.
        if not ids:
            fallback = (
                self._db.table("regulations")
                .select("id")
                .order("paper_made_date", desc=True)
                .limit(150)
                .execute()
            )
            ids = [row["id"] for row in (fallback.data or [])]

        backfilled = 0
        failed = 0
        for instrument_id in ids:
            try:
                data = await self._parliament.get_statutory_instrument(instrument_id)
            except Exception:
                failed += 1
                logger.exception("Failed to fetch SI detail %s", instrument_id)
                continue
            detail = data.get("value") or {}
            if detail.get("id"):
                self._upsert_detail(detail)
                backfilled += 1
        logger.info("Detail backfill complete — %d instruments updated", backfilled)
        return {"backfilled": backfilled, "failed": failed}

    def _mark_missing_as_concluded(self, live_ids: set[str]) -> int:
        def build_live_query():
            return (
                self._db.table("regulations")
                .select("id")
                .eq("parliamentary_process_concluded", False)
                .order("id")
            )

        marked = 0
        for row in fetch_all_rows(build_live_query):
            instrument_id = row["id"]
            if instrument_id not in live_ids:
                self._db.table("regulations").update(
                    {"parliamentary_process_concluded": True}
                ).eq("id", instrument_id).execute()
                marked += 1
        # Rows synced before this column existed are null, not false. If they
        # are absent from the live set they are no longer before Parliament.
        def build_stale_query():
            return (
                self._db.table("regulations")
                .select("id")
                .is_("parliamentary_process_concluded", "null")
                .order("id")
            )

        for row in fetch_all_rows(build_stale_query):
            instrument_id = row["id"]
            if instrument_id not in live_ids:
                self._db.table("regulations").update(
                    {"parliamentary_process_concluded": True}
                ).eq("id", instrument_id).execute()
                marked += 1
        return marked

    def _upsert_summary(self, summary: dict, concluded: bool) -> None:
        procedure = summary.get("procedure") or {}
        row = {
            "id": summary["id"],
            "title": summary.get("name"),
            "paper_prefix": summary.get("paperPrefix"),
            "paper_number": summary.get("paperNumber"),
            "paper_year": summary.get("paperYear"),
            "procedure_name": procedure.get("name"),
            "paper_made_date": summary.get("paperMadeDate"),
            "commons_laying_date": summary.get("commonsLayingDate"),
            "lords_laying_date": summary.get("lordsLayingDate"),
            "workpackage_id": summary.get("workpackageId"),
            "parliamentary_process_concluded": concluded,
        }
        self._db.table("regulations").upsert(row, on_conflict="id").execute()

    def _upsert_detail(self, detail: dict) -> None:
        laying_body = detail.get("layingBody") or {}
        enabling_acts = detail.get("enablingActs") or []
        row = {
            "id": detail["id"],
            "detail_url": detail.get("link"),
            "laying_body_name": laying_body.get("name"),
            "enabling_act_names": [act.get("name") for act in enabling_acts if act.get("name")],
            "coming_into_force_date": detail.get("paperComingIntoForceDate"),
        }
        self._db.table("regulations").upsert(row, on_conflict="id").execute()
