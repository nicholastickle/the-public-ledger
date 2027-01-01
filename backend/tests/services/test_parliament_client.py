import pytest
from unittest.mock import AsyncMock, MagicMock

from services.parliament_client import ParliamentClient, BILLS_API_BASE


def _make_client(json_data: object, status_code: int = 200) -> ParliamentClient:
    mock_response = MagicMock()
    mock_response.json.return_value = json_data
    mock_response.raise_for_status = MagicMock()
    mock_response.text = ""
    http = AsyncMock()
    http.get = AsyncMock(return_value=mock_response)
    return ParliamentClient(http), http  # type: ignore[return-value]


@pytest.mark.asyncio
async def test_get_bill_calls_correct_url() -> None:
    client, http = _make_client({"billId": 42})
    result = await client.get_bill(42)
    http.get.assert_called_once_with(f"{BILLS_API_BASE}/Bills/42", params=None)
    assert result["billId"] == 42


@pytest.mark.asyncio
async def test_get_bills_passes_pagination_params() -> None:
    client, http = _make_client({"items": [], "totalResults": 0})
    await client.get_bills(skip=50, take=25)
    params = http.get.call_args.kwargs["params"]
    assert params["Skip"] == 50
    assert params["Take"] == 25


@pytest.mark.asyncio
async def test_get_bill_stages_calls_correct_url() -> None:
    client, http = _make_client({"items": [], "totalResults": 0})
    await client.get_bill_stages(99)
    http.get.assert_called_once_with(
        f"{BILLS_API_BASE}/Bills/99/Stages",
        params={"Skip": 0, "Take": 50},
    )


@pytest.mark.asyncio
async def test_get_bill_stages_unwraps_items_envelope() -> None:
    # The live API wraps stages in {"items": [...]}, not a bare array.
    client, http = _make_client(
        {"items": [{"id": 1, "description": "1st reading"}], "totalResults": 1}
    )
    result = await client.get_bill_stages(99)
    assert result == [{"id": 1, "description": "1st reading"}]


@pytest.mark.asyncio
async def test_get_bill_stages_pages_past_default_take() -> None:
    client, http = _make_client({"items": [], "totalResults": 0})
    page1 = {"items": [{"id": i} for i in range(50)], "totalResults": 52}
    page2 = {"items": [{"id": 50}, {"id": 51}], "totalResults": 52}
    responses = []
    for payload in (page1, page2):
        mock_response = MagicMock()
        mock_response.json.return_value = payload
        mock_response.raise_for_status = MagicMock()
        responses.append(mock_response)
    http.get = AsyncMock(side_effect=responses)

    result = await client.get_bill_stages(3381)
    assert [row["id"] for row in result] == list(range(52))
    assert http.get.await_count == 2


@pytest.mark.asyncio
async def test_get_rss_updated_bill_ids_parses_rss2_item_links() -> None:
    rss_xml = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <link>https://bills.parliament.uk/</link>
    <item>
      <guid>https://bills.parliament.uk/bills/3737</guid>
      <link>https://bills.parliament.uk/bills/3737</link>
    </item>
    <item>
      <guid>https://bills.parliament.uk/bills/3800</guid>
      <link>https://bills.parliament.uk/bills/3800</link>
    </item>
  </channel>
</rss>"""
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.text = rss_xml
    http = AsyncMock()
    http.get = AsyncMock(return_value=mock_response)
    client = ParliamentClient(http)

    ids = await client.get_rss_updated_bill_ids()
    assert ids == [3737, 3800]


@pytest.mark.asyncio
async def test_get_rss_updated_bill_ids_still_parses_atom_links() -> None:
    rss_xml = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <link href="https://bills.parliament.uk/bills/3737" rel="alternate"/>
  <link href="https://bills.parliament.uk/bills/3800" rel="alternate"/>
  <link href="https://bills.parliament.uk/bills/3737" rel="alternate"/>
</feed>"""
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.text = rss_xml
    http = AsyncMock()
    http.get = AsyncMock(return_value=mock_response)
    client = ParliamentClient(http)

    ids = await client.get_rss_updated_bill_ids()
    assert sorted(ids) == [3737, 3800]


@pytest.mark.asyncio
async def test_get_bills_passes_session_filter() -> None:
    client, http = _make_client({"items": [], "totalResults": 0})
    await client.get_bills(session=40)
    params = http.get.call_args.kwargs["params"]
    assert params["Session"] == 40
