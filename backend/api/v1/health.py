from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(request: Request) -> dict:
    """Public sync-health snapshot. Fly's probe still uses GET /health, which
    stays a cheap {status: ok} so a slow DB read cannot fail the machine check."""
    db = request.app.state.supabase
    bill_sync = getattr(request.app.state, "bill_sync", None)
    health_svc = getattr(request.app.state, "sync_health", None)

    current_session_id = None
    if bill_sync is not None:
        try:
            current_session_id = await bill_sync.resolve_current_session_id()
        except Exception:
            current_session_id = None
    if current_session_id is None and health_svc is not None:
        stored = health_svc.get_state("current_session_id")
        if isinstance(stored, int):
            current_session_id = stored

    bills_total = _count(db, "bills")
    stages_total = _count(db, "bill_stages")
    regulations_total = _count(db, "regulations")
    live_regulations = _count(
        db, "regulations", eq=("parliamentary_process_concluded", False)
    )

    active_bills = None
    session_bills = None
    if bill_sync is not None:
        try:
            active_bills = len(await bill_sync.get_active_bill_ids())
        except Exception:
            active_bills = None
        if current_session_id is not None:
            try:
                session_bills = len(bill_sync._session_bill_ids(current_session_id))
            except Exception:
                session_bills = None

    jobs = {}
    latest = []
    if health_svc is not None:
        latest = health_svc.latest_runs(12)
        for job_name in ("rss_poll", "nightly_full_sync", "regulation_sync"):
            jobs[job_name] = health_svc.latest_success(job_name)

    scheduler = getattr(request.app.state, "scheduler", None)
    scheduled = []
    if scheduler is not None:
        for job in scheduler.get_jobs():
            scheduled.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                }
            )

    return {
        "status": "ok",
        "current_session_id": current_session_id,
        "counts": {
            "bills_total": bills_total,
            "bills_in_current_session": session_bills,
            "bills_active": active_bills,
            "bill_stages": stages_total,
            "regulations_total": regulations_total,
            "regulations_live": live_regulations,
        },
        "jobs": jobs,
        "recent_runs": latest,
        "scheduler": scheduled,
        "scope": {
            "bills": (
                "All bill types in the current parliamentary session, including "
                "government, private members', private, hybrid, consolidation, "
                "carry-over and revival. Active means current-session and not "
                "yet Act, defeated, or withdrawn."
            ),
            "regulations": (
                "Statutory instruments whose parliamentary process has not "
                "concluded, across every procedure the SI API returns."
            ),
        },
    }


def _count(db, table: str, eq: tuple[str, object] | None = None) -> int | None:
    try:
        query = db.table(table).select("id")
        if eq is not None:
            query = query.eq(eq[0], eq[1])
        result = query.execute()
        return len(result.data or [])
    except Exception:
        return None
