"""
FastAPI application entrypoint.

Start with:
  uvicorn app.main:app --reload --port 8000
"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base
from app.routers import health, jobs, reports, auth
import app.models  # noqa: F401 — ensure all models are registered

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    description="Multi-agent competitor analysis and strategic research platform",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ───────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ────────────────────────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(reports.router)

# ── Startup / shutdown events ──────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    logger.info(f"Starting {settings.app_name} in {settings.app_env} mode")
    await _ensure_database_and_tables()
    logger.info("Database tables ready")
    await _reset_stuck_jobs()


async def _reset_stuck_jobs():
    """Mark any RUNNING jobs as FAILED on startup — they can't be running if the server just started."""
    from sqlalchemy import update
    from app.database import AsyncSessionLocal
    from app.models.job import ResearchJob, JobStatus

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            update(ResearchJob)
            .where(ResearchJob.status == JobStatus.RUNNING)
            .values(status=JobStatus.FAILED, error_message="Server restarted while job was running")
            .returning(ResearchJob.id)
        )
        reset_ids = result.fetchall()
        await db.commit()
        if reset_ids:
            logger.warning(f"Reset {len(reset_ids)} stuck RUNNING job(s) to FAILED: {[r[0] for r in reset_ids]}")


async def _ensure_database_and_tables():
    """Create the database if it doesn't exist, then create all tables."""
    import asyncpg
    from sqlalchemy import text

    # Parse the DB name and build a URL pointing to the default 'postgres' DB
    db_url = settings.database_url
    db_name = db_url.rsplit("/", 1)[-1]
    base_url = db_url.rsplit("/", 1)[0] + "/postgres"

    # Step 1: create the database if missing (connect to 'postgres' first)
    try:
        conn_url = base_url.replace("postgresql+asyncpg://", "")
        # Parse user:pass@host:port
        raw = conn_url
        if "@" in raw:
            userpass, hostport = raw.rsplit("@", 1)
        else:
            userpass, hostport = "", raw
        user, password = (userpass.split(":", 1) + [""])[:2] if ":" in userpass else (userpass, "")
        host, port = (hostport.split(":", 1) + ["5432"])[:2] if ":" in hostport else (hostport, "5432")
        port = port.split("/")[0]

        sys_conn = await asyncpg.connect(
            host=host, port=int(port), user=user, password=password or None, database="postgres"
        )
        exists = await sys_conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", db_name
        )
        if not exists:
            await sys_conn.execute(f'CREATE DATABASE "{db_name}"')
            logger.info(f"Created database: {db_name}")
        else:
            logger.info(f"Database already exists: {db_name}")
        await sys_conn.close()
    except Exception as e:
        logger.warning(f"Could not auto-create database (may already exist): {e}")

    # Step 2: create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.on_event("shutdown")
async def shutdown():
    logger.info("Shutting down")
