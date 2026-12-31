import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from services.bill_sync import BillSyncService
from services.division_sync import DivisionSyncService
from services.regulation_sync import RegulationSyncService
from services.sync_health import SyncHealthService

logger = logging.getLogger(__name__)


def create_scheduler(
    bill_sync: BillSyncService,
    division_sync: DivisionSyncService,
    regulation_sync: RegulationSyncService,
    health: SyncHealthService | None = None,
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()

    scheduler.add_job(
        _rss_poll,
        IntervalTrigger(minutes=5),
        args=[bill_sync, division_sync, health],
        id="rss_poll",
        name="RSS poll (5 min) + missing-bill reconciliation + division sync",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=120,
    )

    # Full current-session sweep nightly at 02:00 — catches anything the RSS
    # missed, then re-syncs divisions for every active bill so parliamentary
    # results stay current even if a division was recorded after its bill's
    # last RSS-triggered sync.
    scheduler.add_job(
        _full_sync,
        CronTrigger(hour=2, minute=0),
        args=[bill_sync, division_sync, regulation_sync, health],
        id="nightly_full_sync",
        name="Nightly current-session bill sync + live SI sync + divisions",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )

    scheduler.add_job(
        _regulation_sync,
        IntervalTrigger(minutes=30),
        args=[regulation_sync, health],
        id="regulation_sync",
        name="Live statutory instrument sync (30 min)",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
    )

    return scheduler


def _start(health: SyncHealthService | None, job_name: str) -> int | None:
    if health is None:
        return None
    return health.start_run(job_name)


def _finish(
    health: SyncHealthService | None,
    run_id: int | None,
    *,
    success: bool,
    items_processed: int | None = None,
    error: str | None = None,
    details: dict | None = None,
) -> None:
    if health is None:
        return
    health.finish_run(
        run_id,
        success=success,
        items_processed=items_processed,
        error=error,
        details=details,
    )


async def _rss_poll(
    bill_sync: BillSyncService,
    division_sync: DivisionSyncService,
    health: SyncHealthService | None = None,
) -> None:
    run_id = _start(health, "rss_poll")
    try:
        bill_ids = await bill_sync.sync_bills_from_rss()
        reconcile = await bill_sync.reconcile_missing_session_bills()
        for bill_id in reconcile.get("missing") or []:
            if bill_id not in bill_ids:
                bill_ids.append(bill_id)
    except Exception as exc:
        logger.exception("RSS poll job failed")
        _finish(health, run_id, success=False, error=str(exc))
        return

    division_failures = 0
    for bill_id in bill_ids:
        try:
            await division_sync.sync_divisions_for_bill(bill_id)
        except Exception:
            division_failures += 1
            logger.exception("Division sync failed for bill %d after RSS poll", bill_id)

    _finish(
        health,
        run_id,
        success=division_failures == 0,
        items_processed=len(bill_ids),
        details={"reconcile": reconcile, "division_failures": division_failures},
        error=None if division_failures == 0 else f"{division_failures} division sync failures",
    )


async def _full_sync(
    bill_sync: BillSyncService,
    division_sync: DivisionSyncService,
    regulation_sync: RegulationSyncService | None = None,
    health: SyncHealthService | None = None,
) -> None:
    run_id = _start(health, "nightly_full_sync")
    try:
        bill_result = await bill_sync.sync_all_active()
    except Exception as exc:
        logger.exception("Nightly full sync job failed")
        _finish(health, run_id, success=False, error=str(exc))
        return

    try:
        active_bill_ids = await bill_sync.get_active_bill_ids()
    except Exception as exc:
        logger.exception("Failed to fetch active bill IDs for nightly division sync")
        _finish(health, run_id, success=False, error=str(exc), details={"bills": bill_result})
        return

    division_failures = 0
    for bill_id in active_bill_ids:
        try:
            await division_sync.sync_divisions_for_bill(bill_id)
        except Exception:
            division_failures += 1
            logger.exception("Division sync failed for bill %d during nightly sync", bill_id)

    si_result = None
    if regulation_sync is not None:
        try:
            si_result = await regulation_sync.sync_recent()
            await regulation_sync.sync_details()
        except Exception:
            logger.exception("Nightly regulation sync failed")

    failed_bills = (bill_result or {}).get("failed") or 0
    success = division_failures == 0 and failed_bills == 0
    _finish(
        health,
        run_id,
        success=success,
        items_processed=(bill_result or {}).get("synced"),
        details={
            "bills": bill_result,
            "active_bills": len(active_bill_ids),
            "division_failures": division_failures,
            "regulations": si_result,
        },
        error=None if success else "Nightly sync completed with failures",
    )


async def _regulation_sync(
    regulation_sync: RegulationSyncService,
    health: SyncHealthService | None = None,
) -> None:
    run_id = _start(health, "regulation_sync")
    try:
        live = await regulation_sync.sync_recent()
        details = await regulation_sync.sync_details()
        failed = (live or {}).get("failed") or 0
        _finish(
            health,
            run_id,
            success=failed == 0,
            items_processed=(live or {}).get("live"),
            details={"live": live, "details": details},
            error=None if failed == 0 else f"{failed} SI upserts failed",
        )
    except Exception as exc:
        logger.exception("Regulation sync job failed")
        _finish(health, run_id, success=False, error=str(exc))
