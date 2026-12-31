from unittest.mock import AsyncMock, MagicMock


def test_health(test_client) -> None:
    client, app, mock_db = test_client
    mock_db.table.return_value.select.return_value.execute.return_value.data = []
    mock_db.table.return_value.select.return_value.eq.return_value.execute.return_value.data = []
    app.state.sync_health = MagicMock()
    app.state.sync_health.get_state.return_value = 40
    app.state.sync_health.latest_runs.return_value = []
    app.state.sync_health.latest_success.return_value = None
    app.state.bill_sync = MagicMock()
    app.state.bill_sync.resolve_current_session_id = AsyncMock(return_value=40)
    app.state.bill_sync.get_active_bill_ids = AsyncMock(return_value=[1, 2])
    app.state.bill_sync._session_bill_ids = MagicMock(return_value=[1, 2, 3])
    app.state.scheduler = None

    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["current_session_id"] == 40
    assert "counts" in body
    assert "scope" in body


def test_root_health() -> None:
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
