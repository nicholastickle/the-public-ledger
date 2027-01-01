import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock

from services.parliament_client import ParliamentClient, COMMONS_VOTES_BASE, LORDS_VOTES_BASE


def _client(payload: object) -> tuple[ParliamentClient, AsyncMock]:
    mock_response = MagicMock()
    mock_response.json.return_value = payload
    mock_response.raise_for_status = MagicMock()
    http = AsyncMock()
    http.get = AsyncMock(return_value=mock_response)
    return ParliamentClient(http), http


@pytest.mark.asyncio
async def test_commons_division_search_uses_nested_search_term() -> None:
    client, http = _client([])
    await client.search_commons_divisions(
        search_term="Health Bill",
        from_date=date(2026, 6, 1),
        to_date=date(2026, 6, 2),
    )
    url = http.get.call_args.args[0]
    params = http.get.call_args.kwargs["params"]
    assert url == f"{COMMONS_VOTES_BASE}/data/divisions.json/search"
    assert params["queryParameters.searchTerm"] == "Health Bill"
    assert "searchTerm" not in params


@pytest.mark.asyncio
async def test_lords_division_search_uses_search_term() -> None:
    client, http = _client([])
    await client.search_lords_divisions(search_term="Health Bill")
    params = http.get.call_args.kwargs["params"]
    assert http.get.call_args.args[0] == f"{LORDS_VOTES_BASE}/data/Divisions/search"
    assert params["SearchTerm"] == "Health Bill"
