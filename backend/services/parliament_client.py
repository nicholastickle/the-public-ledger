import asyncio
import logging
from datetime import date, datetime, timezone
from xml.etree import ElementTree

import httpx

logger = logging.getLogger(__name__)

BILLS_API_BASE = "https://bills-api.parliament.uk/api/v1"
COMMONS_VOTES_BASE = "https://commonsvotes-api.parliament.uk"
LORDS_VOTES_BASE = "https://lordsvotes-api.parliament.uk"
STATUTORY_INSTRUMENTS_API_BASE = "https://statutoryinstruments-api.parliament.uk/api/v2"
WHATSON_SESSION_URL = "https://whatson-api.parliament.uk/calendar/sessions/fordate.json/{day}"

_BILL_ID_MARKER = "/bills/"


class ParliamentClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def _get(self, url: str, params: dict | None = None) -> httpx.Response:
        """GET with a short retry so a single timeout does not abort a sync pass."""
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = await self._client.get(url, params=params)
                response.raise_for_status()
                return response
            except (httpx.HTTPError, httpx.TimeoutException) as exc:
                last_error = exc
                logger.warning("Parliament GET failed (attempt %d) %s: %s", attempt + 1, url, exc)
                if attempt < 2:
                    await asyncio.sleep(0.4 * (2 ** attempt))
        assert last_error is not None
        raise last_error

    async def get_bills(
        self,
        skip: int = 0,
        take: int = 50,
        sort_order: str = "DateUpdatedDescending",
        session: int | None = None,
    ) -> dict:
        params: dict = {"Skip": skip, "Take": take, "SortOrder": sort_order}
        if session is not None:
            params["Session"] = session
        response = await self._get(f"{BILLS_API_BASE}/Bills", params=params)
        return response.json()

    async def get_bill(self, bill_id: int) -> dict:
        response = await self._get(f"{BILLS_API_BASE}/Bills/{bill_id}")
        return response.json()

    async def get_bill_publications(self, bill_id: int) -> list[dict]:
        response = await self._get(f"{BILLS_API_BASE}/Bills/{bill_id}/Publications")
        payload = response.json()
        if isinstance(payload, list):
            return payload
        return payload.get("publications") or payload.get("items") or []

    async def get_bill_stages(self, bill_id: int) -> list[dict]:
        """All stages for a bill. The Stages endpoint defaults to Take=20, which
        silently truncates carry-over and ping-pong bills, so this pages until
        totalResults is exhausted."""
        items: list[dict] = []
        skip = 0
        take = 50
        while True:
            response = await self._get(
                f"{BILLS_API_BASE}/Bills/{bill_id}/Stages",
                params={"Skip": skip, "Take": take},
            )
            payload = response.json()
            page = payload.get("items") or []
            items.extend(page)
            total = payload.get("totalResults", len(items))
            skip += take
            if not page or skip >= total:
                break
        return items

    async def get_rss_updated_bill_ids(self) -> list[int]:
        """Bill IDs from the Parliament 'all bills' feed.

        The live feed is RSS 2.0 (`<item><link>https://bills.parliament.uk/bills/N</link>`),
        not Atom. An earlier parser only looked for Atom `<link href=...>`, so the
        5-minute poll extracted zero IDs and never updated anything.
        """
        response = await self._get(f"{BILLS_API_BASE}/Rss/allbills.rss")
        root = ElementTree.fromstring(response.text)
        bill_ids: list[int] = []

        def _add_from_url(url: str) -> None:
            if _BILL_ID_MARKER not in url.lower():
                return
            try:
                bill_ids.append(int(url.rstrip("/").split("/")[-1]))
            except ValueError:
                pass

        for item in root.iter("item"):
            link = item.find("link")
            guid = item.find("guid")
            if link is not None:
                _add_from_url((link.text or "").strip() or (link.get("href") or ""))
            elif guid is not None:
                _add_from_url((guid.text or "").strip())

        for link in root.iter("{http://www.w3.org/2005/Atom}link"):
            _add_from_url(link.get("href") or (link.text or ""))

        # Preserve order while dropping duplicates.
        seen: set[int] = set()
        unique: list[int] = []
        for bill_id in bill_ids:
            if bill_id not in seen:
                seen.add(bill_id)
                unique.append(bill_id)
        return unique

    async def get_current_session_id(self, on_day: date | None = None) -> int | None:
        """Current parliamentary session from the What's On calendar API."""
        day = (on_day or datetime.now(timezone.utc).date()).isoformat()
        try:
            response = await self._get(WHATSON_SESSION_URL.format(day=day))
            payload = response.json()
        except Exception:
            logger.exception("Failed to fetch current parliamentary session")
            return None
        session_id = payload.get("SessionId") or payload.get("sessionId")
        try:
            return int(session_id) if session_id is not None else None
        except (TypeError, ValueError):
            return None

    async def list_session_bill_ids(self, session_id: int) -> list[int]:
        ids: list[int] = []
        skip = 0
        take = 50
        while True:
            data = await self.get_bills(skip=skip, take=take, session=session_id)
            items = data.get("items") or []
            for item in items:
                bill_id = item.get("billId")
                if bill_id is not None:
                    ids.append(int(bill_id))
            total = data.get("totalResults", 0)
            skip += take
            if not items or skip >= total:
                break
        return ids

    async def search_commons_divisions(
        self,
        search_term: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        take: int = 25,
    ) -> list[dict]:
        params: dict = {"take": take}
        if search_term:
            # Commons Votes ignores a bare `searchTerm`; the nested name is required.
            params["queryParameters.searchTerm"] = search_term
        if from_date:
            params["queryParameters.startDate"] = from_date.isoformat()
        if to_date:
            params["queryParameters.endDate"] = to_date.isoformat()
        response = await self._get(
            f"{COMMONS_VOTES_BASE}/data/divisions.json/search",
            params=params,
        )
        return response.json()

    async def search_lords_divisions(
        self,
        search_term: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        take: int = 25,
    ) -> list[dict]:
        params: dict = {"Take": take}
        if search_term:
            params["SearchTerm"] = search_term
        if from_date:
            params["StartDate"] = from_date.isoformat()
        if to_date:
            params["EndDate"] = to_date.isoformat()
        response = await self._get(
            f"{LORDS_VOTES_BASE}/data/Divisions/search",
            params=params,
        )
        return response.json()

    async def get_statutory_instruments(
        self,
        skip: int = 0,
        take: int = 20,
        parliamentary_process_concluded: bool | None = None,
        recommended_for_procedure_change: bool | None = None,
        procedure: str | None = None,
    ) -> dict:
        """List statutory instruments. Pass parliamentary_process_concluded=False
        to page the instruments currently before Parliament."""
        params: dict = {"Skip": skip, "Take": take}
        if parliamentary_process_concluded is not None:
            params["ParliamentaryProcessConcluded"] = str(parliamentary_process_concluded).lower()
        if recommended_for_procedure_change is not None:
            params["RecommendedForProcedureChange"] = str(recommended_for_procedure_change).lower()
        if procedure is not None:
            params["Procedure"] = procedure
        response = await self._get(
            f"{STATUTORY_INSTRUMENTS_API_BASE}/StatutoryInstrument", params=params
        )
        return response.json()

    async def get_statutory_instrument(self, instrument_id: str) -> dict:
        response = await self._get(
            f"{STATUTORY_INSTRUMENTS_API_BASE}/StatutoryInstrument/{instrument_id}"
        )
        return response.json()

    async def get_statutory_instrument_business_items(self, instrument_id: str) -> list[dict]:
        response = await self._get(
            f"{STATUTORY_INSTRUMENTS_API_BASE}/StatutoryInstrument/{instrument_id}/BusinessItems"
        )
        payload = response.json()
        return payload if isinstance(payload, list) else (payload.get("items") or [])
