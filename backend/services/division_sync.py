import logging
from datetime import date, datetime, timedelta, timezone

from supabase import Client

from services.bill_sync import strip_house_suffix
from services.db_query import fetch_all_rows
from services.parliament_client import ParliamentClient

logger = logging.getLogger(__name__)

_STAGE_HINTS = (
    ("report", "report"),
    ("committee", "committee"),
    ("third reading", "3rd reading"),
    ("3rd reading", "3rd reading"),
    ("second reading", "2nd reading"),
    ("2nd reading", "2nd reading"),
    ("programme", "programme"),
    ("money resolution", "money"),
    ("ways and means", "ways and means"),
)


def _stage_hint(title: str) -> str | None:
    for needle, hint in _STAGE_HINTS:
        if needle in title:
            return hint
    return None


class DivisionSyncService:
    def __init__(self, supabase: Client, parliament: ParliamentClient) -> None:
        self._db = supabase
        self._parliament = parliament

    async def sync_divisions_for_bill(self, bill_id: int) -> None:
        """Search for parliamentary divisions matching each stage sitting of a bill.

        When every sitting search for a stage succeeds and finds nothing, the
        stage is marked `no_division` so the API can say it was agreed without
        a vote. A failed search leaves the outcome unset.
        """
        bill_result = self._db.table("bills").select("short_title").eq("id", bill_id).single().execute()
        if not bill_result.data:
            logger.warning("Bill %d not found in DB — skipping division sync", bill_id)
            return

        search_term = strip_house_suffix(bill_result.data.get("short_title") or "")
        if not search_term:
            return

        def build_stages_query():
            return (
                self._db.table("bill_stages")
                .select("id, house, stage_name, bill_stage_sittings(sitting_date)")
                .eq("bill_id", bill_id)
                .order("id")
            )

        stages = fetch_all_rows(build_stages_query)

        found_by_stage: dict[int, list[tuple[dict, str]]] = {stage["id"]: [] for stage in stages}
        failed_stages: set[int] = set()
        checked_stages: set[int] = set()

        for stage in stages:
            sittings = [
                sitting.get("sitting_date")
                for sitting in (stage.get("bill_stage_sittings") or [])
                if sitting.get("sitting_date")
            ]
            if not sittings:
                continue
            checked_stages.add(stage["id"])
            house = stage.get("house") or ""
            for sitting_date_str in sittings:
                divisions = await self._search(
                    house=house,
                    search_term=search_term,
                    sitting_date=date.fromisoformat(sitting_date_str),
                )
                if divisions is None:
                    failed_stages.add(stage["id"])
                    continue
                for div in divisions:
                    found_by_stage[stage["id"]].append((div, house))

        assigned: dict[int, list[tuple[dict, str]]] = {stage["id"]: [] for stage in stages}
        seen: set[tuple[str, object]] = set()
        for stage in stages:
            for div, house in found_by_stage[stage["id"]]:
                division_id = div.get("DivisionId", div.get("divisionId"))
                key = (house, division_id)
                if division_id is None or key in seen:
                    continue
                target_id = self._best_stage_for_division(div, stages) or stage["id"]
                assigned[target_id].append((div, house))
                seen.add(key)

        for stage_id, rows in assigned.items():
            for div, house in rows:
                self._upsert_division(div, stage_id, house)

        today = date.today()
        for stage in stages:
            stage_id = stage["id"]
            if stage_id not in checked_stages:
                continue
            if assigned[stage_id]:
                self._mark_stage_outcome(stage_id, "division")
                continue
            if stage_id in failed_stages:
                continue
            sittings = [
                date.fromisoformat(sitting["sitting_date"])
                for sitting in (stage.get("bill_stage_sittings") or [])
                if sitting.get("sitting_date")
            ]
            # A future sitting has not happened yet, so an empty search is not
            # evidence that the stage was agreed without a vote.
            if sittings and max(sittings) > today:
                continue
            self._mark_stage_outcome(stage_id, "no_division")

    def _best_stage_for_division(self, div: dict, stages: list[dict]) -> int | None:
        raw_date = str(div.get("Date") or div.get("date") or "")[:10]
        if not raw_date:
            return None
        try:
            division_date = date.fromisoformat(raw_date)
        except ValueError:
            return None
        title = str(div.get("Title") or div.get("title") or "").lower()
        hinted = _stage_hint(title)

        best_id = None
        best_score: tuple[int, int] | None = None
        for stage in stages:
            sittings = [
                sitting.get("sitting_date")
                for sitting in (stage.get("bill_stage_sittings") or [])
                if sitting.get("sitting_date")
            ]
            if not sittings:
                continue
            distance = min(
                abs((date.fromisoformat(sitting) - division_date).days) for sitting in sittings
            )
            name = (stage.get("stage_name") or "").lower()
            hint_penalty = 0 if (hinted and hinted in name) else (1 if hinted else 0)
            score = (hint_penalty, distance)
            if best_score is None or score < best_score:
                best_score = score
                best_id = stage["id"]
        return best_id

    async def _search(
        self,
        house: str,
        search_term: str,
        sitting_date: date,
    ) -> list[dict] | None:
        """Return matching divisions, or None if the search failed."""
        # Search ±1 day to account for late-sitting divisions
        from_date = sitting_date - timedelta(days=1)
        to_date = sitting_date + timedelta(days=1)

        try:
            if "Lords" in house:
                divisions = await self._parliament.search_lords_divisions(
                    search_term=search_term,
                    from_date=from_date,
                    to_date=to_date,
                    take=50,
                )
            else:
                divisions = await self._parliament.search_commons_divisions(
                    search_term=search_term,
                    from_date=from_date,
                    to_date=to_date,
                    take=50,
                )
        except Exception:
            logger.exception(
                "Division search failed (house=%s, date=%s)", house, sitting_date
            )
            return None

        needle = search_term.lower()
        matched = []
        for div in divisions or []:
            title = str(div.get("Title") or div.get("title") or "")
            if needle and needle not in title.lower():
                continue
            matched.append(div)
        return matched

    def _mark_stage_outcome(self, stage_id: int, outcome: str) -> None:
        self._db.table("bill_stages").update(
            {
                "division_outcome": outcome,
                "division_checked_at": datetime.now(timezone.utc).isoformat(),
            }
        ).eq("id", stage_id).execute()

    def _upsert_division(self, div: dict, stage_id: int, house: str) -> bool:
        # Parliament API field names vary in case between Commons and Lords responses
        def get(d: dict, *keys: str) -> object:
            for k in keys:
                if k in d:
                    return d[k]
            return None

        division_id = get(div, "DivisionId", "divisionId")
        raw_date = str(get(div, "Date", "date") or "")
        division_date = raw_date[:10]

        if not division_id or not division_date:
            return False

        is_lords = "Lords" in house
        if is_lords:
            content = int(get(div, "ContentCount", "contentCount") or 0)
            not_content = int(get(div, "NotContentCount", "notContentCount") or 0)
            row = {
                "bill_stage_id": stage_id,
                "division_id": division_id,
                "house": "Lords",
                "division_date": division_date,
                "title": get(div, "Title", "title"),
                "content_count": content,
                "not_content_count": not_content,
                "did_pass": content > not_content,
                "division_number": get(div, "Number", "number"),
            }
        else:
            ayes = int(get(div, "AyeCount", "ayeCount") or 0)
            noes = int(get(div, "NoCount", "noCount") or 0)
            row = {
                "bill_stage_id": stage_id,
                "division_id": division_id,
                "house": "Commons",
                "division_date": division_date,
                "title": get(div, "Title", "title"),
                "aye_count": ayes,
                "no_count": noes,
                "did_pass": ayes > noes,
                "division_number": get(div, "Number", "number"),
            }

        self._db.table("parliamentary_divisions").upsert(
            row, on_conflict="house,division_id"
        ).execute()
        return True
