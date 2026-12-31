import pytest
from unittest.mock import AsyncMock, MagicMock

from services.scheduler import _full_sync, _regulation_sync, _rss_poll, create_scheduler


def test_create_scheduler_registers_three_jobs() -> None:
    scheduler = create_scheduler(MagicMock(), MagicMock(), MagicMock(), MagicMock())
    ids = {job.id for job in scheduler.get_jobs()}
    assert ids == {"rss_poll", "nightly_full_sync", "regulation_sync"}


@pytest.mark.asyncio
async def test_rss_poll_records_success() -> None:
    bill_sync = MagicMock()
    bill_sync.sync_bills_from_rss = AsyncMock(return_value=[1])
    bill_sync.reconcile_missing_session_bills = AsyncMock(
        return_value={"missing": [], "synced": 0}
    )
    division_sync = MagicMock()
    division_sync.sync_divisions_for_bill = AsyncMock()
    health = MagicMock()
    health.start_run.return_value = 9

    await _rss_poll(bill_sync, division_sync, health)

    health.finish_run.assert_called()
    assert health.finish_run.call_args.kwargs["success"] is True


@pytest.mark.asyncio
async def test_rss_poll_records_failure_without_raising() -> None:
    bill_sync = MagicMock()
    bill_sync.sync_bills_from_rss = AsyncMock(side_effect=RuntimeError("down"))
    health = MagicMock()
    health.start_run.return_value = 3

    await _rss_poll(bill_sync, MagicMock(), health)

    assert health.finish_run.call_args.kwargs["success"] is False


@pytest.mark.asyncio
async def test_full_sync_runs_regulation_sync() -> None:
    bill_sync = MagicMock()
    bill_sync.sync_all_active = AsyncMock(return_value={"synced": 2, "failed": 0})
    bill_sync.get_active_bill_ids = AsyncMock(return_value=[])
    regulation_sync = MagicMock()
    regulation_sync.sync_recent = AsyncMock(return_value={"live": 4, "failed": 0})
    regulation_sync.sync_details = AsyncMock(return_value={"backfilled": 4})
    health = MagicMock()
    health.start_run.return_value = 1

    await _full_sync(bill_sync, MagicMock(), regulation_sync, health)

    regulation_sync.sync_recent.assert_awaited_once()
    assert health.finish_run.call_args.kwargs["success"] is True


@pytest.mark.asyncio
async def test_regulation_sync_job_records_live_count() -> None:
    regulation_sync = MagicMock()
    regulation_sync.sync_recent = AsyncMock(return_value={"live": 120, "failed": 0})
    regulation_sync.sync_details = AsyncMock(return_value={"backfilled": 120})
    health = MagicMock()
    health.start_run.return_value = 5

    await _regulation_sync(regulation_sync, health)

    assert health.finish_run.call_args.kwargs["items_processed"] == 120
