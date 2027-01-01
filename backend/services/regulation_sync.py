import logging
from datetime import datetime, timedelta, timezone

from supabase import Client

from services.db_query import fetch_all_rows
from services.parliament_client import ParliamentClient
from services.si_outcomes import derive_outcome

logger = logging.getLogger(__name__)

# Live instruments are those whose parliamentary process has not concluded.
# Concluded instruments stay in the product for this many days so the outcome
# (approved, annulled, withdrawn, and so on) remains visible after the process
# ends. Older concluded rows stay in the table but drop out of the default list.
LIVE_PAGE_SIZE = 50
OUTCOME_RETENTION_DAYS = 90
PROPOSED_NEGATIVE_PROCEDURE_ID = "iCdMN1MW"


def _parse_day(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class RegulationSyncService:
    def __init__(self, supabase: Client, parliament: ParliamentClient) -> None:
        self._db = supabase
        self._parliament = parliament

    def _retention_cutoff(self) -> datetime:
        return datetime.now(timezone.utc) - timedelta(days=OUTCOME_RETENTION_DAYS)

    def _laid_within_retention(self, summary: dict) -> bool:
        cutoff = self._retention_cutoff()
        for key in ("commonsLayingDate", "lordsLayingDate", "paperMadeDate"):
            laid = _parse_day(summary.get(key))
            if laid is None:
                continue
            if laid.tzinfo is None:
                laid = laid.replace(tzinfo=timezone.utc)
            if laid >= cutoff:
                return True
        return False

    async def _page_instruments(
        self,
        *,
        parliamentary_process_concluded: bool | None = None,
        procedure: str | None = None,
        recommended_for_procedure_change: bool | None = None,
    ) -> list[dict]:
        summaries: list[dict] = []
        skip = 0
        while True:
            data = await self._parliament.get_statutory_instruments(
                skip=skip,
                take=LIVE_PAGE_SIZE,
                parliamentary_process_concluded=parliamentary_process_concluded,
                procedure=procedure,
                recommended_for_procedure_change=recommended_for_procedure_change,
            )
            items = data.get("items") or []
            if not items:
                break
            for wrapped in items:
                summary = wrapped.get("value") or {}
                if summary.get("id"):
                    summaries.append(summary)
            total = data.get("totalResults", 0)
            skip += LIVE_PAGE_SIZE
            if skip >= total:
                break
        return summaries

    async def sync_recent(self) -> dict:
        """Sync live instruments plus recently laid proposed negatives.

        Proposed negatives drop out of the live list as soon as sifting ends,
        so a second pass keeps those laid in the last 90 days. Historical
        proposed negatives (hundreds of rows) are left out of the live set.
        """
        logger.info("Syncing statutory instruments whose parliamentary process is open")
        live_ids: list[str] = []
        retained_ids: list[str] = []
        failed = 0

        for summary in await self._page_instruments(parliamentary_process_concluded=False):
            instrument_id = summary["id"]
            try:
                self._upsert_summary(summary, concluded=False)
                live_ids.append(instrument_id)
            except Exception:
                failed += 1
                logger.exception("Failed to upsert SI %s", instrument_id)

        extra_summaries = await self._page_instruments(procedure=PROPOSED_NEGATIVE_PROCEDURE_ID)
        extra_summaries.extend(
            await self._page_instruments(recommended_for_procedure_change=True)
        )
        seen_extra: set[str] = set()
        for summary in extra_summaries:
            instrument_id = summary["id"]
            if instrument_id in live_ids or instrument_id in seen_extra:
                continue
            if not self._laid_within_retention(summary):
                continue
            seen_extra.add(instrument_id)
            try:
                # Leave concluded unset until detail sync reads the business items.
                self._upsert_summary(summary, concluded=None)
                retained_ids.append(instrument_id)
            except Exception:
                failed += 1
                logger.exception("Failed to upsert retained SI %s", instrument_id)

        marked_concluded = self._mark_missing_as_concluded(set(live_ids))
        logger.info(
            "Live statutory instrument sync complete — %d live, %d retained, %d failed, %d marked concluded",
            len(live_ids),
            len(retained_ids),
            failed,
            marked_concluded,
        )
        return {
            "live": len(live_ids),
            "retained": len(retained_ids),
            "failed": failed,
            "marked_concluded": marked_concluded,
            "ids": live_ids,
        }

    async def sync_details(self) -> dict:
        """Backfill detail, outcome, and sifting fields for live and recently concluded instruments."""
        logger.info("Backfilling statutory instrument detail fields")
        ids = self._detail_ids()
        backfilled = 0
        failed = 0
        for instrument_id in ids:
            try:
                data = await self._parliament.get_statutory_instrument(instrument_id)
                business = await self._parliament.get_statutory_instrument_business_items(instrument_id)
            except Exception:
                failed += 1
                logger.exception("Failed to fetch SI detail %s", instrument_id)
                continue
            detail = data.get("value") or {}
            if detail.get("id"):
                self._upsert_detail(detail, business)
                backfilled += 1
        logger.info("Detail backfill complete — %d instruments updated", backfilled)
        return {"backfilled": backfilled, "failed": failed}

    def _detail_ids(self) -> list[str]:
        live = fetch_all_rows(
            lambda: self._db.table("regulations")
            .select("id")
            .eq("parliamentary_process_concluded", False)
            .order("id")
        )
        ids = [row["id"] for row in live]
        cutoff = self._retention_cutoff().isoformat()
        recent = fetch_all_rows(
            lambda: self._db.table("regulations")
            .select("id")
            .eq("parliamentary_process_concluded", True)
            .gte("process_concluded_at", cutoff)
            .order("id")
        )
        for row in recent:
            if row["id"] not in ids:
                ids.append(row["id"])
        # First sync after this migration: concluded rows have a null
        # process_concluded_at until detail sync writes the API date.
        pending_backfill = fetch_all_rows(
            lambda: self._db.table("regulations")
            .select("id")
            .eq("parliamentary_process_concluded", True)
            .is_("process_concluded_at", "null")
            .gte("updated_at", cutoff)
            .order("id")
        )
        for row in pending_backfill:
            if row["id"] not in ids:
                ids.append(row["id"])
        if not ids:
            fallback = (
                self._db.table("regulations")
                .select("id")
                .order("paper_made_date", desc=True)
                .limit(150)
                .execute()
            )
            ids = [row["id"] for row in (fallback.data or [])]
        return ids

    def _mark_missing_as_concluded(self, live_ids: set[str]) -> int:
        live_rows = fetch_all_rows(
            lambda: self._db.table("regulations")
            .select("id")
            .eq("parliamentary_process_concluded", False)
            .order("id")
        )
        marked = 0
        now = datetime.now(timezone.utc).isoformat()
        for row in live_rows:
            instrument_id = row["id"]
            if instrument_id not in live_ids:
                self._db.table("regulations").update(
                    {
                        "parliamentary_process_concluded": True,
                        "process_concluded_at": now,
                    }
                ).eq("id", instrument_id).execute()
                marked += 1
        # Rows synced before this column existed are null, not false. If they
        # are absent from the live set they are no longer before Parliament.
        stale = fetch_all_rows(
            lambda: self._db.table("regulations")
            .select("id")
            .is_("parliamentary_process_concluded", "null")
            .order("id")
        )
        for row in stale:
            instrument_id = row["id"]
            if instrument_id not in live_ids:
                self._db.table("regulations").update(
                    {
                        "parliamentary_process_concluded": True,
                        "process_concluded_at": now,
                    }
                ).eq("id", instrument_id).execute()
                marked += 1
        return marked

    def _upsert_summary(self, summary: dict, concluded: bool | None) -> None:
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
        }
        if concluded is not None:
            row["parliamentary_process_concluded"] = concluded
        self._db.table("regulations").upsert(row, on_conflict="id").execute()

    def _upsert_detail(self, detail: dict, business_items: list[dict] | None = None) -> None:
        laying_body = detail.get("layingBody") or {}
        enabling_acts = detail.get("enablingActs") or []
        derived = derive_outcome(detail, business_items or [])
        row = {
            "id": detail["id"],
            "detail_url": detail.get("link"),
            "laying_body_name": laying_body.get("name"),
            "enabling_act_names": [act.get("name") for act in enabling_acts if act.get("name")],
            "coming_into_force_date": detail.get("paperComingIntoForceDate"),
            "outcome": derived.get("outcome"),
            "outcome_date": derived.get("outcome_date"),
            "prayer_status": derived.get("prayer_status"),
            "came_into_force": derived.get("came_into_force"),
            "sifting_result": derived.get("sifting_result"),
            "sifting_deadline": derived.get("sifting_deadline"),
            "recommended_for_procedure_change": derived.get("recommended_for_procedure_change"),
            "preceded_by_instrument_id": derived.get("preceded_by_instrument_id"),
            "followed_by_instrument_id": derived.get("followed_by_instrument_id"),
        }
        if derived.get("process_concluded_at"):
            row["process_concluded_at"] = derived.get("process_concluded_at")
            row["parliamentary_process_concluded"] = True
        self._db.table("regulations").upsert(row, on_conflict="id").execute()
