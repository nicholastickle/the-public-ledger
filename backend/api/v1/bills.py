import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from core.dependencies import require_admin_key
from services.db_query import fetch_all_rows

logger = logging.getLogger(__name__)

router = APIRouter()


async def _current_session_id(request: Request) -> int | None:
    health = getattr(request.app.state, "sync_health", None)
    if health is None:
        return None
    stored = health.get_state("current_session_id")
    if isinstance(stored, int):
        return stored
    if isinstance(stored, dict) and stored.get("id") is not None:
        return int(stored["id"])
    return None


class DivisionResult(BaseModel):
    division_id: int
    house: str
    division_date: str
    title: str | None
    aye_count: int | None
    no_count: int | None
    content_count: int | None
    not_content_count: int | None
    did_pass: bool | None
    division_number: int | None


class StageDetail(BaseModel):
    id: int
    stage_name: str | None
    house: str | None
    sort_order: int | None
    last_update: str | None
    sittings: list[str]
    divisions: list[DivisionResult]
    # null = division search has not completed for this stage yet.
    # "division" = at least one division is stored.
    # "no_division" = searched and agreed without a vote.
    division_outcome: str | None = None
    agreed_without_vote: bool = False


class BillSummary(BaseModel):
    id: int
    short_title: str | None
    long_title: str | None
    originating_house: str | None
    current_house: str | None
    current_stage_name: str | None
    is_act: bool
    is_defeated: bool
    bill_withdrawn: str | None
    parliament_last_update: str | None
    detail_url: str | None
    passed_under_parliament_acts: bool = False
    parliament_acts_signal: str | None = None


class BillDetail(BillSummary):
    introduced_session_id: int | None
    summary: str | None


@router.get("/bills", response_model=list[BillSummary])
async def list_bills(
    request: Request,
    status: str = Query("active", pattern="^(active|completed|defeated|withdrawn)$"),
    house: str | None = Query(None),
    search: str | None = Query(None),
    skip: int = Query(0, ge=0),
    take: int = Query(20, ge=1, le=100),
) -> list[dict]:
    db = request.app.state.supabase
    query = db.table("bills").select(
        "id, short_title, long_title, originating_house, current_house, "
        "current_stage_name, is_act, is_defeated, bill_withdrawn, parliament_last_update, detail_url, "
        "passed_under_parliament_acts, parliament_acts_signal"
    )

    if status == "active":
        query = query.eq("is_act", False).eq("is_defeated", False).is_("bill_withdrawn", "null")
        session_id = await _current_session_id(request)
        if session_id is not None:
            # Carry-over bills keep their original introduced_session_id, so
            # membership is included_session_ids. The introduced_session_id
            # fallback covers rows not yet backfilled after this column landed.
            query = query.or_(
                f"included_session_ids.cs.{{{session_id}}},introduced_session_id.eq.{session_id}"
            )
    elif status == "completed":
        query = query.eq("is_act", True)
    elif status == "defeated":
        query = query.eq("is_defeated", True)
    elif status == "withdrawn":
        query = query.not_.is_("bill_withdrawn", "null")

    if house:
        query = query.eq("current_house", house)
    if search:
        # Display titles drop a trailing " [HL]"; searching either form must
        # still hit the stored title, which keeps the tag.
        needle = search.strip()
        if needle.lower().endswith("[hl]"):
            needle = needle[: -len("[hl]")].strip()
        query = query.ilike("short_title", f"%{needle}%")

    result = query.order("parliament_last_update", desc=True).range(skip, skip + take - 1).execute()
    return result.data or []


@router.get("/bills/{bill_id}", response_model=BillDetail)
async def get_bill(bill_id: int, request: Request) -> dict:
    db = request.app.state.supabase
    result = (
        db.table("bills")
        .select(
            "id, short_title, long_title, originating_house, current_house, "
            "current_stage_name, is_act, is_defeated, bill_withdrawn, "
            "parliament_last_update, detail_url, introduced_session_id, summary, "
            "passed_under_parliament_acts, parliament_acts_signal"
        )
        .eq("id", bill_id)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Bill not found")
    return result.data


@router.get("/bills/{bill_id}/stages", response_model=list[StageDetail])
async def get_bill_stages(bill_id: int, request: Request) -> list[dict]:
    """Every stage the bill has passed through (or is at), most-recently-added
    last, each carrying the division(s) — if any — that closed it out. A stage
    with no divisions was agreed without one ("on the nod")."""
    db = request.app.state.supabase

    def build_query():
        return (
            db.table("bill_stages")
            .select(
                "id, stage_name, house, sort_order, last_update, division_outcome, "
                "bill_stage_sittings(sitting_date), "
                "parliamentary_divisions(division_id, house, division_date, title, "
                "aye_count, no_count, content_count, not_content_count, did_pass, division_number)"
            )
            .eq("bill_id", bill_id)
            .order("sort_order")
        )

    stages = []
    for row in fetch_all_rows(build_query):
        divisions = row.get("parliamentary_divisions") or []
        outcome = row.get("division_outcome")
        if divisions and outcome != "division":
            outcome = "division"
        stages.append({
            "id": row["id"],
            "stage_name": row.get("stage_name"),
            "house": row.get("house"),
            "sort_order": row.get("sort_order"),
            "last_update": row.get("last_update"),
            "sittings": [s["sitting_date"] for s in row.get("bill_stage_sittings") or []],
            "divisions": divisions,
            "division_outcome": outcome,
            "agreed_without_vote": outcome == "no_division" and not divisions,
        })
    return stages


async def _run_admin_bill_sync(request: Request) -> None:
    bill_sync = request.app.state.bill_sync
    health = getattr(request.app.state, "sync_health", None)
    run_id = health.start_run("admin_bill_sync") if health is not None else None
    try:
        result = await bill_sync.sync_all_active()
        division_sync = request.app.state.division_sync
        for bill_id in await bill_sync.get_active_bill_ids():
            try:
                await division_sync.sync_divisions_for_bill(bill_id)
            except Exception:
                logger.exception("Division sync failed for bill %d during admin sync", bill_id)
        failed = (result or {}).get("failed") or 0
        if health is not None:
            health.finish_run(
                run_id,
                success=failed == 0,
                items_processed=(result or {}).get("synced"),
                details=result,
                error=None if failed == 0 else f"{failed} bills failed",
            )
    except Exception as exc:
        logger.exception("Admin bill sync failed")
        if health is not None:
            health.finish_run(run_id, success=False, error=str(exc))


@router.post("/admin/sync")
async def trigger_sync(
    request: Request,
    background_tasks: BackgroundTasks,
    _: None = Depends(require_admin_key),
) -> dict:
    background_tasks.add_task(_run_admin_bill_sync, request)
    return {"message": "Full sync started in background"}


@router.post("/admin/sync/{bill_id}")
async def trigger_bill_sync(
    bill_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    _: None = Depends(require_admin_key),
) -> dict:
    bill_sync = request.app.state.bill_sync
    division_sync = request.app.state.division_sync
    background_tasks.add_task(bill_sync.sync_single_bill, bill_id)
    background_tasks.add_task(division_sync.sync_divisions_for_bill, bill_id)
    return {"message": f"Sync started for bill {bill_id}"}
