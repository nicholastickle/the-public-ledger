from unittest.mock import MagicMock

from services.db_query import bill_in_session, count_exact, fetch_all_rows


class CappedQuery:
    """Mimics PostgREST: an unpaginated execute() returns at most max_rows."""

    def __init__(self, rows: list[dict], max_rows: int = 1000) -> None:
        self._rows = list(rows)
        self._max_rows = max_rows
        self._range: tuple[int, int] | None = None
        self._eq: list[tuple[str, object]] = []
        self._is_null: list[str] = []
        self._count_exact = False
        self._head = False

    def select(self, *columns: str, count: str | None = None, head: bool | None = None):
        self._count_exact = count == "exact"
        self._head = bool(head)
        return self

    def eq(self, column: str, value: object):
        self._eq.append((column, value))
        return self

    def is_(self, column: str, value: object):
        if value == "null":
            self._is_null.append(column)
        return self

    def order(self, *args, **kwargs):
        return self

    def range(self, start: int, end: int):
        self._range = (start, end)
        return self

    def _filtered(self) -> list[dict]:
        rows = self._rows
        for column, value in self._eq:
            rows = [row for row in rows if row.get(column) == value]
        for column in self._is_null:
            rows = [row for row in rows if row.get(column) is None]
        return rows

    def execute(self):
        filtered = self._filtered()
        result = MagicMock()
        result.count = len(filtered) if self._count_exact else None
        if self._head:
            result.data = None
            return result
        if self._range is None:
            result.data = filtered[: self._max_rows]
            return result
        start, end = self._range
        result.data = filtered[start : end + 1]
        return result


class CappedDB:
    def __init__(self, tables: dict[str, list[dict]], max_rows: int = 1000) -> None:
        self._tables = tables
        self._max_rows = max_rows

    def table(self, name: str) -> CappedQuery:
        return CappedQuery(self._tables.get(name, []), max_rows=self._max_rows)


def test_unpaginated_select_is_capped_at_1000() -> None:
    rows = [{"id": i} for i in range(1205)]
    query = CappedQuery(rows)
    result = query.select("id").execute()
    assert len(result.data) == 1000


def test_fetch_all_rows_pages_past_the_1000_cap() -> None:
    rows = [{"id": i} for i in range(1205)]
    db = CappedDB({"bills": rows})

    fetched = fetch_all_rows(lambda: db.table("bills").select("id").order("id"))

    assert [row["id"] for row in fetched] == list(range(1205))


def test_count_exact_returns_full_table_size() -> None:
    rows = [{"id": i} for i in range(1205)]
    db = CappedDB({"bills": rows})

    assert count_exact(db, "bills") == 1205


def test_count_exact_honours_equality_filter() -> None:
    rows = [{"id": i, "live": i < 40} for i in range(1205)]
    db = CappedDB({"regulations": rows})

    assert count_exact(db, "regulations", eq=("live", True)) == 40


def test_bill_in_session_includes_carry_over() -> None:
    carry_over = {
        "id": 4019,
        "included_session_ids": [39, 40],
        "introduced_session_id": 39,
    }
    assert bill_in_session(carry_over, 40) is True
    assert bill_in_session(carry_over, 39) is True
    assert bill_in_session(carry_over, 38) is False


def test_bill_in_session_falls_back_to_introduced_session() -> None:
    row = {"id": 4124, "included_session_ids": None, "introduced_session_id": 40}
    assert bill_in_session(row, 40) is True
    assert bill_in_session(row, 39) is False
