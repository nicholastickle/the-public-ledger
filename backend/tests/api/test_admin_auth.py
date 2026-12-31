from unittest.mock import MagicMock

import pytest

from core.config import settings
from tests.conftest import TEST_ADMIN_API_KEY

ADMIN_SYNC_PATHS = (
    "/api/v1/admin/sync",
    "/api/v1/admin/sync/123",
    "/api/v1/admin/regulations/sync",
)


def _stub_sync_services(app) -> None:
    bill_sync = MagicMock()
    bill_sync.sync_all_active = MagicMock(return_value=None)
    bill_sync.sync_single_bill = MagicMock(return_value=None)
    division_sync = MagicMock()
    division_sync.sync_divisions_for_bill = MagicMock(return_value=None)
    regulation_sync = MagicMock()
    app.state.bill_sync = bill_sync
    app.state.division_sync = division_sync
    app.state.regulation_sync = regulation_sync


@pytest.mark.parametrize("path", ADMIN_SYNC_PATHS)
def test_admin_sync_allows_matching_key(test_client, path: str) -> None:
    client, app, _mock_db = test_client
    _stub_sync_services(app)
    response = client.post(path, headers={"X-Admin-Key": TEST_ADMIN_API_KEY})
    assert response.status_code == 200
    assert "sync" in response.json()["message"].lower()


@pytest.mark.parametrize("path", ADMIN_SYNC_PATHS)
def test_admin_sync_rejects_missing_key(test_client, path: str) -> None:
    client, app, _mock_db = test_client
    _stub_sync_services(app)
    response = client.post(path)
    assert response.status_code == 401


@pytest.mark.parametrize("path", ADMIN_SYNC_PATHS)
def test_admin_sync_rejects_wrong_key(test_client, path: str) -> None:
    client, app, _mock_db = test_client
    _stub_sync_services(app)
    response = client.post(path, headers={"X-Admin-Key": "wrong-key"})
    assert response.status_code == 403


@pytest.mark.parametrize("path", ADMIN_SYNC_PATHS)
def test_admin_sync_fails_closed_when_key_unset_in_production(
    test_client, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    client, app, _mock_db = test_client
    _stub_sync_services(app)
    monkeypatch.setattr(settings, "admin_api_key", "")
    monkeypatch.setattr(settings, "environment", "production")
    response = client.post(path, headers={"X-Admin-Key": TEST_ADMIN_API_KEY})
    assert response.status_code == 403


def test_public_bill_list_does_not_require_admin_key(test_client) -> None:
    client, _app, mock_db = test_client
    (
        mock_db.table.return_value
        .select.return_value
        .eq.return_value
        .eq.return_value
        .is_.return_value
        .order.return_value
        .range.return_value
        .execute.return_value
        .data
    ) = []
    response = client.get("/api/v1/bills")
    assert response.status_code == 200
    assert response.json() == []
