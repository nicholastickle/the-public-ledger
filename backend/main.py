import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client

from api.v1 import bills, health, regulations, votes
from core.config import settings
from services.bill_sync import BillSyncService
from services.division_sync import DivisionSyncService
from services.parliament_client import ParliamentClient
from services.regulation_sync import RegulationSyncService
from services.scheduler import create_scheduler
from services.sync_health import SyncHealthService
from services.vote_service import VoteService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting up (environment=%s)", settings.environment)

    http_client = httpx.AsyncClient(timeout=30.0)
    parliament = ParliamentClient(http_client)
    supabase = create_client(settings.supabase_url, settings.supabase_service_role_key)

    sync_health = SyncHealthService(supabase)
    bill_sync = BillSyncService(supabase, parliament, sync_health)
    division_sync = DivisionSyncService(supabase, parliament)
    regulation_sync = RegulationSyncService(supabase, parliament)
    vote_service = VoteService(supabase)

    app.state.supabase = supabase
    app.state.parliament = parliament
    app.state.sync_health = sync_health
    app.state.bill_sync = bill_sync
    app.state.division_sync = division_sync
    app.state.regulation_sync = regulation_sync
    app.state.vote_service = vote_service

    try:
        await bill_sync.resolve_current_session_id()
    except Exception:
        logger.exception("Could not resolve current parliamentary session at startup")

    scheduler = create_scheduler(bill_sync, division_sync, regulation_sync, sync_health)
    scheduler.start()
    app.state.scheduler = scheduler
    logger.info("Scheduler started")

    yield

    scheduler.shutdown(wait=False)
    await http_client.aclose()
    logger.info("Shutting down")


app = FastAPI(title="The Public Ledger API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_root() -> dict:
    """Lightweight probe for Fly.io / Docker. Same payload as /api/v1/health."""
    return {"status": "ok"}


app.include_router(health.router, prefix="/api/v1")
app.include_router(bills.router, prefix="/api/v1")
app.include_router(regulations.router, prefix="/api/v1")
app.include_router(votes.router, prefix="/api/v1")
