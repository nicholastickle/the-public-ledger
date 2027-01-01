import logging

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from core.dependencies import require_admin_key

logger = logging.getLogger(__name__)

router = APIRouter()

# Keep concluded instruments on the default list for this long so outcomes
# remain visible after the parliamentary process ends.
OUTCOME_RETENTION_DAYS = 90


def _map_procedure(name: str | None) -> str:
    """Map the SI API's free-text procedure name to the frontend's 4-value enum."""
    if not name:
        return "none"
    lowered = name.lower()
    if "super" in lowered and "affirmative" in lowered:
        return "super-affirmative"
    # These procedures need more than a single approval motion, so they share
    # the super-affirmative bucket the frontend already understands.
    if any(
        token in lowered
        for token in (
            "enhanced affirmative",
            "legislative reform",
            "remedial order",
        )
    ):
        return "super-affirmative"
    if "affirmative" in lowered:
        return "affirmative"
    if "negative" in lowered:
        return "negative"
    return "none"


def _derive_status(row: dict) -> str:
    outcome = row.get("outcome")
    if outcome in ("approved", "annulled", "withdrawn"):
        return outcome
    if outcome in ("made", "revoked", "not_approved", "lapsed"):
        return "made" if outcome == "made" else outcome
    # Live instruments are those still before Parliament. Made-negative SIs
    # have a paper_made_date while the prayer window is still open, so
    # "pending" tracks parliamentary_process_concluded rather than made date.
    concluded = row.get("parliamentary_process_concluded")
    if concluded is False:
        return "pending"
    if concluded is True:
        return "made" if row.get("paper_made_date") else "pending"
    # Pre-migration rows: fall back to the old made-date heuristic.
    return "made" if row.get("paper_made_date") else "pending"


def _derive_house(commons_date: str | None, lords_date: str | None) -> str | None:
    if commons_date and lords_date:
        return "Both"
    if commons_date:
        return "Commons"
    if lords_date:
        return "Lords"
    return None


def _to_response(row: dict) -> dict:
    return {
        "id": row["id"],
        "title": row.get("title"),
        "enabling_act": ", ".join(row.get("enabling_act_names") or []) or None,
        "procedure": _map_procedure(row.get("procedure_name")),
        "laid_date": row.get("commons_laying_date") or row.get("lords_laying_date"),
        "made_date": row.get("paper_made_date"),
        "deadline": None,  # not derivable from the SI API — see regulation_sync.py
        "status": _derive_status(row),
        "house": _derive_house(row.get("commons_laying_date"), row.get("lords_laying_date")),
        "last_update": row.get("updated_at"),
        "detail_url": row.get("detail_url"),
        "paper_number": row.get("paper_number"),
        "outcome": row.get("outcome"),
        "outcome_date": row.get("outcome_date"),
        "prayer_status": row.get("prayer_status"),
        "came_into_force": row.get("came_into_force"),
        "sifting_result": row.get("sifting_result"),
        "sifting_deadline": row.get("sifting_deadline"),
        "recommended_for_procedure_change": row.get("recommended_for_procedure_change"),
        "preceded_by_instrument_id": row.get("preceded_by_instrument_id"),
        "followed_by_instrument_id": row.get("followed_by_instrument_id"),
    }


class RegulationSummary(BaseModel):
    id: str
    title: str | None
    enabling_act: str | None
    procedure: str
    laid_date: str | None
    made_date: str | None
    deadline: str | None
    status: str
    house: str | None
    last_update: str | None
    detail_url: str | None
    paper_number: int | None
    outcome: str | None = None
    outcome_date: str | None = None
    prayer_status: str | None = None
    came_into_force: bool | None = None
    sifting_result: str | None = None
    sifting_deadline: str | None = None
    recommended_for_procedure_change: bool | None = None
    preceded_by_instrument_id: str | None = None
    followed_by_instrument_id: str | None = None


@router.get("/regulations", response_model=list[RegulationSummary])
async def list_regulations(
    request: Request,
    status: str | None = Query(
        None, pattern="^(pending|approved|made|annulled|withdrawn|revoked|not_approved|lapsed)$"
    ),
    procedure: str | None = Query(None, pattern="^(affirmative|negative|super-affirmative|none)$"),
    skip: int = Query(0, ge=0),
    take: int = Query(20, ge=1, le=100),
) -> list[dict]:
    # status/procedure are derived, not stored columns (see _to_response), so
    # filtering happens against the underlying raw columns here — never filter
    # in Python *after* paginating, or a filtered page can come back short even
    # when more matching rows exist past the current range.
    db = request.app.state.supabase
    query = db.table("regulations").select(
        "id, title, enabling_act_names, procedure_name, commons_laying_date, "
        "lords_laying_date, paper_made_date, detail_url, updated_at, paper_number, "
        "parliamentary_process_concluded, outcome, outcome_date, prayer_status, "
        "came_into_force, sifting_result, sifting_deadline, recommended_for_procedure_change, "
        "preceded_by_instrument_id, followed_by_instrument_id, process_concluded_at"
    )

    if status == "pending":
        query = query.eq("parliamentary_process_concluded", False)
    elif status == "made":
        query = query.eq("parliamentary_process_concluded", True)
    elif status in ("approved", "annulled", "withdrawn", "revoked", "not_approved", "lapsed"):
        query = query.eq("outcome", status)
    else:
        # Default list: live instruments plus recently concluded ones so
        # outcomes stay visible for OUTCOME_RETENTION_DAYS.
        cutoff = (datetime.now(timezone.utc) - timedelta(days=OUTCOME_RETENTION_DAYS)).isoformat()
        query = query.or_(
            "parliamentary_process_concluded.eq.false,"
            f"process_concluded_at.gte.{cutoff},"
            "and(parliamentary_process_concluded.eq.true,process_concluded_at.is.null,"
            f"updated_at.gte.{cutoff})"
        )

    if procedure == "none":
        query = query.not_.ilike("procedure_name", "%affirmative%").not_.ilike("procedure_name", "%negative%")
    elif procedure == "super-affirmative":
        query = query.ilike("procedure_name", "%super%affirmative%")
    elif procedure == "affirmative":
        query = query.ilike("procedure_name", "%affirmative%").not_.ilike("procedure_name", "%super%affirmative%")
    elif procedure == "negative":
        query = query.ilike("procedure_name", "%negative%")

    result = query.order("paper_made_date", desc=True).range(skip, skip + take - 1).execute()
    return [_to_response(r) for r in (result.data or [])]


@router.get("/regulations/{regulation_id}", response_model=RegulationSummary)
async def get_regulation(regulation_id: str, request: Request) -> dict:
    db = request.app.state.supabase
    result = (
        db.table("regulations")
        .select(
            "id, title, enabling_act_names, procedure_name, commons_laying_date, "
            "lords_laying_date, paper_made_date, detail_url, updated_at, "
            "parliamentary_process_concluded, outcome, outcome_date, prayer_status, "
            "came_into_force, sifting_result, sifting_deadline, recommended_for_procedure_change, "
            "preceded_by_instrument_id, followed_by_instrument_id"
        )
        .eq("id", regulation_id)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Regulation not found")
    return _to_response(result.data)


async def _run_admin_regulation_sync(request: Request) -> None:
    regulation_sync = request.app.state.regulation_sync
    health = getattr(request.app.state, "sync_health", None)
    run_id = health.start_run("admin_regulation_sync") if health is not None else None
    try:
        live = await regulation_sync.sync_recent()
        details = await regulation_sync.sync_details()
        failed = (live or {}).get("failed") or 0
        if health is not None:
            health.finish_run(
                run_id,
                success=failed == 0,
                items_processed=(live or {}).get("live"),
                details={"live": live, "details": details},
                error=None if failed == 0 else f"{failed} SI upserts failed",
            )
    except Exception as exc:
        logger.exception("Admin regulation sync failed")
        if health is not None:
            health.finish_run(run_id, success=False, error=str(exc))


@router.post("/admin/regulations/sync")
async def trigger_regulation_sync(
    request: Request,
    background_tasks: BackgroundTasks,
    _: None = Depends(require_admin_key),
) -> dict:
    background_tasks.add_task(_run_admin_regulation_sync, request)
    return {"message": "Regulation sync started in background"}
