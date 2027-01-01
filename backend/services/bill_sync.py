import logging
import re

from supabase import Client

from services.db_query import bill_in_session, fetch_all_rows
from services.parliament_acts import detect_parliament_acts
from services.parliament_client import ParliamentClient
from services.sync_health import SyncHealthService

logger = logging.getLogger(__name__)

_HOUSE_SUFFIX_RE = re.compile(r"\s*\[.*?\]\s*$")


def strip_house_suffix(title: str) -> str:
    """Remove trailing [HL], [Lords] etc. from a bill title."""
    return _HOUSE_SUFFIX_RE.sub("", title).strip()


def _house_name(value: object) -> str | None:
    """Parliament API returns house as either a string or a {name, value} dict."""
    if isinstance(value, dict):
        return value.get("name")
    return value  # type: ignore[return-value]


class BillSyncService:
    def __init__(
        self,
        supabase: Client,
        parliament: ParliamentClient,
        health: SyncHealthService | None = None,
    ) -> None:
        self._db = supabase
        self._parliament = parliament
        self._health = health

    async def resolve_current_session_id(self) -> int | None:
        session_id = await self._parliament.get_current_session_id()
        if session_id is None and self._health is not None:
            stored = self._health.get_state("current_session_id")
            if isinstance(stored, int):
                session_id = stored
            elif isinstance(stored, dict) and stored.get("id") is not None:
                session_id = int(stored["id"])
        if session_id is not None and self._health is not None:
            self._health.set_state("current_session_id", session_id)
        return session_id

    async def sync_all_active(self) -> dict:
        """Reconcile every bill in the current parliamentary session.

        Pages `GET /Bills?Session=<current>` (all bill types, including
        carry-over / revived / private / hybrid) and upserts each bill plus
        its full stage list. One bill failing does not abort the rest.
        """
        logger.info("Starting current-session bill reconciliation")
        session_id = await self.resolve_current_session_id()
        skip = 0
        take = 50
        synced = 0
        failed = 0
        seen_ids: list[int] = []

        while True:
            data = await self._parliament.get_bills(
                skip=skip, take=take, session=session_id
            )
            items = data.get("items") or []
            if not items:
                break
            for item in items:
                bill_id = item.get("billId")
                try:
                    await self._upsert_bill(item)
                    if bill_id is not None:
                        stages = await self._sync_stages(int(bill_id))
                        await self._mark_parliament_acts(item, stages)
                        seen_ids.append(int(bill_id))
                    synced += 1
                except Exception:
                    failed += 1
                    logger.exception("Failed to sync bill %s during reconciliation", bill_id)
            total = data.get("totalResults", 0)
            skip += take
            if skip >= total:
                break

        logger.info(
            "Current-session bill reconciliation complete — session=%s synced=%d failed=%d",
            session_id,
            synced,
            failed,
        )
        return {
            "session_id": session_id,
            "synced": synced,
            "failed": failed,
            "bill_ids": seen_ids,
        }

    async def reconcile_missing_session_bills(self) -> dict:
        """Backfill any current-session bill IDs that are absent from the DB.

        Cheap completeness check for the 5-minute poll: list Parliament's
        current-session IDs, compare with ours, and sync only the gaps.
        """
        session_id = await self.resolve_current_session_id()
        if session_id is None:
            logger.warning("Skipping missing-bill reconciliation — current session unknown")
            return {"session_id": None, "missing": [], "synced": 0}

        parliament_ids = set(await self._parliament.list_session_bill_ids(session_id))
        db_ids = set(self._session_bill_ids(session_id))
        missing = sorted(parliament_ids - db_ids)
        synced = 0
        for bill_id in missing:
            try:
                await self.sync_single_bill(bill_id)
                synced += 1
            except Exception:
                logger.exception("Failed to backfill missing bill %d", bill_id)
        if missing:
            logger.info(
                "Backfilled %d/%d missing current-session bills: %s",
                synced,
                len(missing),
                missing,
            )
        return {
            "session_id": session_id,
            "parliament_count": len(parliament_ids),
            "db_count": len(db_ids),
            "missing": missing,
            "synced": synced,
        }

    async def sync_bills_from_rss(self) -> list[int]:
        """Poll RSS feed and re-sync only recently updated bills. Returns the IDs
        successfully synced, so callers (e.g. the scheduler) can chain further
        per-bill work like division sync without re-fetching the RSS feed."""
        logger.info("RSS poll: checking for updated bills")
        try:
            bill_ids = await self._parliament.get_rss_updated_bill_ids()
        except Exception:
            logger.exception("Failed to fetch Parliament RSS feed")
            return []

        synced_ids = []
        for bill_id in bill_ids:
            try:
                await self.sync_single_bill(bill_id)
                synced_ids.append(bill_id)
            except Exception:
                logger.exception("Failed to sync bill %d from RSS", bill_id)

        logger.info("RSS poll complete — %d/%d bills synced", len(synced_ids), len(bill_ids))
        return synced_ids

    def _session_bill_ids(self, session_id: int) -> list[int]:
        def build_query():
            return (
                self._db.table("bills")
                .select("id, included_session_ids, introduced_session_id")
                .order("id")
            )

        return [
            row["id"]
            for row in fetch_all_rows(build_query)
            if bill_in_session(row, session_id)
        ]

    async def get_active_bill_ids(self) -> list[int]:
        """Bill IDs currently in progress in the current session.

        Prior-session bills that lapsed when Parliament moved on stay in the
        table for history, but Parliament never marks them withdrawn — so
        "active" is scoped to the current session as well as the usual
        not-act / not-defeated / not-withdrawn flags. Session membership
        includes carry-over bills via included_session_ids.
        """
        session_id = await self.resolve_current_session_id()

        def build_query():
            return (
                self._db.table("bills")
                .select("id, included_session_ids, introduced_session_id")
                .eq("is_act", False)
                .eq("is_defeated", False)
                .is_("bill_withdrawn", "null")
                .order("id")
            )

        ids: list[int] = []
        for row in fetch_all_rows(build_query):
            if session_id is None or bill_in_session(row, session_id):
                ids.append(row["id"])
        return ids

    async def sync_single_bill(self, bill_id: int) -> None:
        bill_data = await self._parliament.get_bill(bill_id)
        await self._upsert_bill(bill_data)
        stages = await self._sync_stages(bill_id)
        await self._mark_parliament_acts(bill_data, stages)

    async def _upsert_bill(self, data: dict) -> None:
        current_stage = data.get("currentStage") or {}
        included = data.get("includedSessionIds") or []
        if not included and data.get("introducedSessionId") is not None:
            included = [data.get("introducedSessionId")]
        row = {
            "id": data["billId"],
            "short_title": data.get("shortTitle"),
            "long_title": data.get("longTitle"),
            "originating_house": _house_name(data.get("originatingHouse")),
            "current_house": _house_name(data.get("currentHouse")),
            "current_stage_id": current_stage.get("id"),
            "current_stage_name": current_stage.get("description") or current_stage.get("abbreviation"),
            "is_act": data.get("isAct", False),
            "is_defeated": data.get("isDefeated", False),
            "bill_withdrawn": data.get("billWithdrawn"),
            "introduced_session_id": data.get("introducedSessionId"),
            "included_session_ids": included,
            "bill_type_id": data.get("billTypeId"),
            "summary": data.get("summary"),
            "parliament_last_update": data.get("lastUpdate"),
            "detail_url": f"https://bills.parliament.uk/bills/{data['billId']}",
        }
        self._db.table("bills").upsert(row, on_conflict="id").execute()

    async def _mark_parliament_acts(self, bill: dict, stages: list[dict]) -> None:
        publications: list[dict] = []
        if bill.get("isAct"):
            try:
                publications = await self._parliament.get_bill_publications(bill["billId"])
            except Exception:
                logger.exception("Failed to fetch publications for bill %s", bill.get("billId"))
        flagged, signal = detect_parliament_acts(bill, stages, publications)
        self._db.table("bills").update(
            {
                "passed_under_parliament_acts": flagged,
                "parliament_acts_signal": signal,
            }
        ).eq("id", bill["billId"]).execute()

    async def _sync_stages(self, bill_id: int) -> list[dict]:
        try:
            stages = await self._parliament.get_bill_stages(bill_id)
        except Exception:
            logger.exception("Failed to fetch stages for bill %d", bill_id)
            raise

        for stage in stages:
            stage_row = {
                "id": stage["id"],
                "bill_id": bill_id,
                "stage_id": stage.get("stageId"),
                "stage_name": stage.get("description"),
                "abbreviation": stage.get("abbreviation"),
                "house": _house_name(stage.get("house")),
                "session_id": stage.get("sessionId"),
                "sort_order": stage.get("sortOrder"),
                "last_update": stage.get("lastUpdate"),
            }
            self._db.table("bill_stages").upsert(stage_row, on_conflict="id").execute()

            for sitting in stage.get("stageSittings") or []:
                sitting_date = (sitting.get("date") or "")[:10]
                if sitting_date:
                    self._db.table("bill_stage_sittings").upsert(
                        {"bill_stage_id": stage["id"], "sitting_date": sitting_date},
                        on_conflict="bill_stage_id,sitting_date",
                    ).execute()
        return stages
