import pytest
from unittest.mock import AsyncMock, MagicMock

from services.bill_sync import BillSyncService, strip_house_suffix


def test_strip_house_suffix_removes_hl() -> None:
    assert strip_house_suffix("Data (Use and Access) Bill [HL]") == "Data (Use and Access) Bill"


def test_strip_house_suffix_removes_lords() -> None:
    assert strip_house_suffix("Some Bill [Lords]") == "Some Bill"


def test_strip_house_suffix_leaves_plain_title() -> None:
    assert strip_house_suffix("Renters' Rights Bill") == "Renters' Rights Bill"


def _make_service() -> tuple[BillSyncService, MagicMock, AsyncMock]:
    db = MagicMock()
    db.table.return_value.upsert.return_value.execute.return_value = MagicMock()
    parliament = AsyncMock()
    return BillSyncService(db, parliament), db, parliament


_SAMPLE_BILL = {
    "billId": 123,
    "shortTitle": "Test Bill",
    "longTitle": "A bill to test things",
    "originatingHouse": "Commons",
    "currentHouse": "Commons",
    "currentStage": {"id": 7, "description": "Second Reading"},
    "isAct": False,
    "isDefeated": False,
    "billWithdrawn": None,
    "introducedSessionId": 39,
    "billTypeId": 4,
    "summary": None,
    "lastUpdate": "2024-01-15T10:00:00",
}


@pytest.mark.asyncio
async def test_sync_single_bill_fetches_bill_and_stages() -> None:
    service, _, parliament = _make_service()
    parliament.get_bill.return_value = _SAMPLE_BILL
    parliament.get_bill_stages.return_value = []

    await service.sync_single_bill(123)

    parliament.get_bill.assert_awaited_once_with(123)
    parliament.get_bill_stages.assert_awaited_once_with(123)


@pytest.mark.asyncio
async def test_sync_single_bill_upserts_bill_row() -> None:
    service, db, parliament = _make_service()
    parliament.get_bill.return_value = _SAMPLE_BILL
    parliament.get_bill_stages.return_value = []

    await service.sync_single_bill(123)

    upserted = db.table.return_value.upsert.call_args_list[0][0][0]
    assert upserted["id"] == 123
    assert upserted["short_title"] == "Test Bill"
    assert upserted["is_act"] is False
    assert upserted["current_stage_name"] == "Second Reading"
    assert upserted["included_session_ids"] == [39]


@pytest.mark.asyncio
async def test_sync_stages_upserts_stage_and_sittings() -> None:
    service, db, parliament = _make_service()
    parliament.get_bill.return_value = _SAMPLE_BILL
    parliament.get_bill_stages.return_value = [
        {
            "id": 55,
            "stageId": 6,
            "description": "Second Reading",
            "abbreviation": "2R",
            "house": "Commons",
            "sessionId": 39,
            "sortOrder": 2,
            "lastUpdate": "2024-01-15T10:00:00",
            "stageSittings": [{"date": "2024-01-15T00:00:00"}],
        }
    ]

    await service.sync_single_bill(123)

    tables_upserted = [c[0][0] for c in db.table.call_args_list]
    assert "bill_stages" in tables_upserted
    assert "bill_stage_sittings" in tables_upserted


@pytest.mark.asyncio
async def test_sync_all_active_paginates_current_session() -> None:
    service, db, parliament = _make_service()
    parliament.get_current_session_id.return_value = 40
    # default take=50; totalResults=51 requires 2 pages
    page1 = [_SAMPLE_BILL] * 50
    page2 = [{**_SAMPLE_BILL, "billId": 124}]
    parliament.get_bills.side_effect = [
        {"items": page1, "totalResults": 51},
        {"items": page2, "totalResults": 51},
    ]
    parliament.get_bill_stages.return_value = []

    result = await service.sync_all_active()

    assert parliament.get_bills.call_count == 2
    assert parliament.get_bills.call_args_list[0].kwargs["session"] == 40
    assert result["synced"] == 51
    assert result["session_id"] == 40


@pytest.mark.asyncio
async def test_sync_all_active_continues_after_one_bill_fails() -> None:
    service, db, parliament = _make_service()
    parliament.get_current_session_id.return_value = 40
    parliament.get_bills.return_value = {
        "items": [_SAMPLE_BILL, {**_SAMPLE_BILL, "billId": 124}],
        "totalResults": 2,
    }
    parliament.get_bill_stages.side_effect = [Exception("boom"), []]

    result = await service.sync_all_active()

    assert result["failed"] == 1
    assert result["synced"] == 1


@pytest.mark.asyncio
async def test_get_active_bill_ids_excludes_prior_session_lapsed_bills() -> None:
    from tests.services.test_db_query import CappedDB

    parliament = AsyncMock()
    parliament.get_current_session_id.return_value = 40
    db = CappedDB(
        {
            "bills": [
                {
                    "id": 1,
                    "included_session_ids": [40],
                    "introduced_session_id": 40,
                    "is_act": False,
                    "is_defeated": False,
                    "bill_withdrawn": None,
                },
                {
                    "id": 2,
                    "included_session_ids": [39],
                    "introduced_session_id": 39,
                    "is_act": False,
                    "is_defeated": False,
                    "bill_withdrawn": None,
                },
                {
                    "id": 3,
                    "included_session_ids": [39, 40],
                    "introduced_session_id": 39,
                    "is_act": False,
                    "is_defeated": False,
                    "bill_withdrawn": None,
                },
            ]
        }
    )
    service = BillSyncService(db, parliament)

    ids = await service.get_active_bill_ids()
    assert ids == [1, 3]


@pytest.mark.asyncio
async def test_reconcile_missing_session_bills_syncs_gaps() -> None:
    from tests.services.test_db_query import CappedDB

    parliament = AsyncMock()
    parliament.get_current_session_id.return_value = 40
    parliament.list_session_bill_ids.return_value = [10, 20, 30]
    db = CappedDB(
        {
            "bills": [
                {"id": 10, "included_session_ids": [40], "introduced_session_id": 40},
            ]
        }
    )
    service = BillSyncService(db, parliament)
    service.sync_single_bill = AsyncMock()

    result = await service.reconcile_missing_session_bills()
    assert result["missing"] == [20, 30]
    assert service.sync_single_bill.await_count == 2


@pytest.mark.asyncio
async def test_session_and_active_ids_survive_more_than_1000_bills() -> None:
    """Historical bills push the table past PostgREST's 1000-row cap.

    Session-40 IDs that sit after the first page — including carry-over bill
    4019 — must still be counted, or reconcile reports them missing.
    """
    from tests.services.test_db_query import CappedDB

    historical = [
        {
            "id": i,
            "included_session_ids": [36],
            "introduced_session_id": 36,
            "is_act": False,
            "is_defeated": False,
            "bill_withdrawn": None,
        }
        for i in range(1, 1101)
    ]
    current = [
        {
            "id": 4019,
            "included_session_ids": [39, 40],
            "introduced_session_id": 39,
            "is_act": False,
            "is_defeated": False,
            "bill_withdrawn": None,
        },
        {
            "id": 4124,
            "included_session_ids": [40],
            "introduced_session_id": 40,
            "is_act": False,
            "is_defeated": False,
            "bill_withdrawn": None,
        },
        {
            "id": 4350,
            "included_session_ids": [40],
            "introduced_session_id": 40,
            "is_act": False,
            "is_defeated": False,
            "bill_withdrawn": None,
        },
    ]
    parliament = AsyncMock()
    parliament.get_current_session_id.return_value = 40
    db = CappedDB({"bills": historical + current})
    service = BillSyncService(db, parliament)

    session_ids = service._session_bill_ids(40)
    active_ids = await service.get_active_bill_ids()

    assert session_ids == [4019, 4124, 4350]
    assert active_ids == [4019, 4124, 4350]


@pytest.mark.asyncio
async def test_rss_poll_syncs_each_bill() -> None:
    service, db, parliament = _make_service()
    parliament.get_rss_updated_bill_ids.return_value = [10, 20]
    parliament.get_bill.return_value = _SAMPLE_BILL
    parliament.get_bill_stages.return_value = []

    await service.sync_bills_from_rss()

    assert parliament.get_bill.await_count == 2
