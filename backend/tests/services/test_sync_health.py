from unittest.mock import MagicMock

from services.sync_health import SyncHealthService


def test_set_and_get_state() -> None:
    db = MagicMock()
    db.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
        {"value": 40}
    ]
    service = SyncHealthService(db)
    service.set_state("current_session_id", 40)
    db.table.return_value.upsert.assert_called()
    assert service.get_state("current_session_id") == 40


def test_latest_success_returns_first_row() -> None:
    db = MagicMock()
    row = {"job_name": "rss_poll", "success": True}
    (
        db.table.return_value
        .select.return_value
        .eq.return_value
        .eq.return_value
        .order.return_value
        .limit.return_value
        .execute.return_value
        .data
    ) = [row]
    service = SyncHealthService(db)
    assert service.latest_success("rss_poll") == row
