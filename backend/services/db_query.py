"""Helpers for PostgREST queries that must not silently stop at max_rows.

Supabase/PostgREST caps an unpaginated select at ``max_rows`` (1000 by default).
``len(result.data)`` then under-counts, and ID lists drop every row past the
first page. Use ``count_exact`` for totals and ``fetch_all_rows`` for ID lists.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

POSTGREST_PAGE_SIZE = 1000


def fetch_all_rows(
    build_query: Callable[[], Any],
    *,
    page_size: int = POSTGREST_PAGE_SIZE,
) -> list[dict]:
    """Page through a select until a short page arrives.

    ``build_query`` must return a fresh query builder each call. PostgREST
    builders mutate when ``.range()`` is applied, so reusing one builder
    across pages would skip or repeat rows.
    """
    rows: list[dict] = []
    start = 0
    while True:
        result = build_query().range(start, start + page_size - 1).execute()
        batch = list(result.data or [])
        rows.extend(batch)
        if len(batch) < page_size:
            return rows
        start += page_size


def count_exact(
    db: Any,
    table: str,
    *,
    eq: tuple[str, object] | None = None,
) -> int | None:
    """Return ``COUNT(*)`` via PostgREST Prefer: count=exact, without row payloads."""
    query = db.table(table).select("id", count="exact", head=True)
    if eq is not None:
        query = query.eq(eq[0], eq[1])
    result = query.execute()
    if result.count is None:
        return None
    return int(result.count)


def bill_in_session(row: dict, session_id: int) -> bool:
    """True when a bill belongs to ``session_id``, including carry-over.

    Membership is ``included_session_ids`` (a bill introduced in session 39
    and carried into 40 lists both). ``introduced_session_id`` is the fallback
    for rows not yet backfilled, matching ``GET /bills?status=active``.
    """
    included = row.get("included_session_ids") or []
    if session_id in included:
        return True
    return row.get("introduced_session_id") == session_id
