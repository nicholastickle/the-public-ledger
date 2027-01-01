import pytest
from unittest.mock import AsyncMock, MagicMock

from services.regulation_sync import RegulationSyncService


def _make_service() -> tuple[RegulationSyncService, MagicMock, AsyncMock]:
    db = MagicMock()
    db.table.return_value.upsert.return_value.execute.return_value = MagicMock()
    db.table.return_value.update.return_value.eq.return_value.execute.return_value = MagicMock()
    parliament = AsyncMock()
    return RegulationSyncService(db, parliament), db, parliament


def _paged(db: MagicMock, *, live: list[dict] | None = None) -> None:
    live_rows = live if live is not None else []
    empty = MagicMock()
    empty.data = []
    live_result = MagicMock()
    live_result.data = live_rows
    db.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = live_result
    db.table.return_value.select.return_value.eq.return_value.gte.return_value.order.return_value.range.return_value.execute.return_value = empty
    db.table.return_value.select.return_value.eq.return_value.is_.return_value.gte.return_value.order.return_value.range.return_value.execute.return_value = empty
    db.table.return_value.select.return_value.is_.return_value.order.return_value.range.return_value.execute.return_value = empty


_SAMPLE_SUMMARY = {
    "id": "ht3Ga2ie",
    "name": "Town and Country Planning (Amendment) Order 2026",
    "paperPrefix": "SI",
    "paperNumber": 896,
    "paperYear": "2026",
    "procedure": {"id": "5S6p4YsP", "name": "Made negative"},
    "paperMadeDate": "2026-07-29T00:00:00",
    "commonsLayingDate": "2026-07-30T00:00:00",
    "lordsLayingDate": "2026-07-30T00:00:00",
    "workpackageId": "3bCOdsRt",
}

_SAMPLE_DETAIL = {
    "id": "ht3Ga2ie",
    "name": "Town and Country Planning (Amendment) Order 2026",
    "link": "https://www.legislation.gov.uk/uksi/2026/896/made",
    "layingBody": {"id": "fKqMNz79", "name": "Ministry of Housing, Communities and Local Government"},
    "enablingActs": [{"id": "vwCQEWuL", "name": "Town and Country Planning Act 1990"}],
    "paperComingIntoForceDate": "2026-08-27T00:00:00",
    "procedure": {"name": "Made negative"},
}


@pytest.mark.asyncio
async def test_sync_recent_upserts_summary_fields() -> None:
    service, db, parliament = _make_service()
    parliament.get_statutory_instruments.side_effect = [
        {"items": [{"value": _SAMPLE_SUMMARY}], "totalResults": 1},
        {"items": [], "totalResults": 0},
        {"items": [], "totalResults": 0},
    ]
    _paged(db, live=[{"id": "ht3Ga2ie"}])

    await service.sync_recent()

    upserted = db.table.return_value.upsert.call_args_list[0][0][0]
    assert upserted["id"] == "ht3Ga2ie"
    assert upserted["title"] == "Town and Country Planning (Amendment) Order 2026"
    assert upserted["procedure_name"] == "Made negative"
    assert upserted["paper_number"] == 896
    assert upserted["parliamentary_process_concluded"] is False
    first_kwargs = parliament.get_statutory_instruments.call_args_list[0].kwargs
    assert first_kwargs["parliamentary_process_concluded"] is False


@pytest.mark.asyncio
async def test_sync_recent_pages_until_total_results() -> None:
    service, db, parliament = _make_service()
    page1 = [{"value": {**_SAMPLE_SUMMARY, "id": f"id-{i}"}} for i in range(50)]
    parliament.get_statutory_instruments.side_effect = [
        {"items": page1, "totalResults": 51},
        {"items": [{"value": {**_SAMPLE_SUMMARY, "id": "id-50"}}], "totalResults": 51},
        {"items": [], "totalResults": 0},
        {"items": [], "totalResults": 0},
    ]
    _paged(db)

    result = await service.sync_recent()
    assert result["live"] == 51
    assert parliament.get_statutory_instruments.await_count == 4


@pytest.mark.asyncio
async def test_sync_recent_stops_when_a_page_is_empty() -> None:
    service, db, parliament = _make_service()
    parliament.get_statutory_instruments.return_value = {"items": [], "totalResults": 0}
    _paged(db)

    await service.sync_recent()

    assert parliament.get_statutory_instruments.await_count == 3


@pytest.mark.asyncio
async def test_sync_recent_retains_recent_proposed_negatives_only() -> None:
    service, db, parliament = _make_service()
    recent = {
        **_SAMPLE_SUMMARY,
        "id": "recentPN",
        "procedure": {"id": "iCdMN1MW", "name": "Proposed negative statutory instrument"},
        "commonsLayingDate": "2026-12-01T00:00:00",
        "paperMadeDate": None,
    }
    old = {
        **recent,
        "id": "oldPN",
        "commonsLayingDate": "2024-01-01T00:00:00",
        "lordsLayingDate": "2024-01-01T00:00:00",
    }
    parliament.get_statutory_instruments.side_effect = [
        {"items": [], "totalResults": 0},
        {"items": [{"value": recent}, {"value": old}], "totalResults": 2},
        {"items": [], "totalResults": 0},
    ]
    _paged(db)

    result = await service.sync_recent()
    upserted_ids = [call[0][0]["id"] for call in db.table.return_value.upsert.call_args_list]
    assert "recentPN" in upserted_ids
    assert "oldPN" not in upserted_ids
    assert result["retained"] == 1
    assert result["live"] == 0


@pytest.mark.asyncio
async def test_sync_details_backfills_detail_url_and_enabling_acts() -> None:
    service, db, parliament = _make_service()
    _paged(db, live=[{"id": "ht3Ga2ie"}])
    parliament.get_statutory_instrument.return_value = {"value": _SAMPLE_DETAIL}
    parliament.get_statutory_instrument_business_items.return_value = [
        {"steps": ["Instrument approved"], "itemDate": "2026-07-29T00:00:00"}
    ]

    await service.sync_details()

    upserted = db.table.return_value.upsert.call_args_list[0][0][0]
    assert upserted["detail_url"] == "https://www.legislation.gov.uk/uksi/2026/896/made"
    assert upserted["laying_body_name"] == "Ministry of Housing, Communities and Local Government"
    assert upserted["enabling_act_names"] == ["Town and Country Planning Act 1990"]
    assert upserted["outcome"] == "approved"


@pytest.mark.asyncio
async def test_sync_details_skips_failed_fetches() -> None:
    service, db, parliament = _make_service()
    _paged(db, live=[{"id": "bad-id"}])
    parliament.get_statutory_instrument.side_effect = Exception("boom")
    parliament.get_statutory_instrument_business_items.side_effect = Exception("boom")

    await service.sync_details()

    db.table.return_value.upsert.assert_not_called()
