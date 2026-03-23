"""
JobService — business logic for ResearchJob CRUD and workflow execution.

All DB access goes through here. Routers call services, not DB directly.
"""
import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import ResearchJob, JobStatus
from app.models.company import TargetCompany
from app.schemas.job import JobCreate, JobUpdate
from app.orchestration.graph import run_research_workflow
from app.orchestration.state import WorkflowState

logger = logging.getLogger(__name__)


class JobService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Create ─────────────────────────────────────────────────────────────────

    async def create_job(self, payload: JobCreate, user_id: str | None = None) -> ResearchJob:
        """Create a new ResearchJob and its associated TargetCompany record."""
        job = ResearchJob(
            company_name=payload.company_name,
            website=payload.website,
            research_goal=payload.research_goal,
            notes=payload.notes,
            pipeline_id=payload.pipeline_id,
            enabled_stages=payload.enabled_stages,
            status=JobStatus.PENDING,
            user_id=user_id,
        )
        self.db.add(job)
        await self.db.flush()  # get the ID without committing

        # Create the target company record immediately
        target = TargetCompany(
            job_id=job.id,
            name=payload.company_name,
            website=payload.website,
        )
        self.db.add(target)
        await self.db.commit()
        await self.db.refresh(job)

        logger.info(f"Created job {job.id} for {payload.company_name}")
        return job

    # ── Read ───────────────────────────────────────────────────────────────────

    async def get_job(self, job_id: str, user_id: str | None = None) -> ResearchJob | None:
        """Fetch a single job with all relationships eagerly loaded."""
        query = (
            select(ResearchJob)
            .options(
                selectinload(ResearchJob.target_company),
                selectinload(ResearchJob.competitors),
                selectinload(ResearchJob.agent_runs),
                selectinload(ResearchJob.reports),
                selectinload(ResearchJob.insights),
            )
            .where(ResearchJob.id == job_id)
        )
        if user_id is not None:
            query = query.where(ResearchJob.user_id == user_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def list_jobs(
        self, page: int = 1, page_size: int = 20, user_id: str | None = None
    ) -> tuple[list[ResearchJob], int]:
        """Return paginated list of jobs for a user, newest first."""
        offset = (page - 1) * page_size

        count_query = select(func.count(ResearchJob.id))
        list_query = select(ResearchJob).order_by(ResearchJob.created_at.desc())

        if user_id is not None:
            count_query = count_query.where(ResearchJob.user_id == user_id)
            list_query = list_query.where(ResearchJob.user_id == user_id)

        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        result = await self.db.execute(list_query.offset(offset).limit(page_size))
        jobs = result.scalars().all()

        return list(jobs), total

    # ── Update ─────────────────────────────────────────────────────────────────

    async def update_job(self, job_id: str, payload: JobUpdate, user_id: str | None = None) -> ResearchJob | None:
        query = select(ResearchJob).where(ResearchJob.id == job_id)
        if user_id is not None:
            query = query.where(ResearchJob.user_id == user_id)
        result = await self.db.execute(query)
        job = result.scalar_one_or_none()
        if not job:
            return None
        for field, value in payload.model_dump(exclude_none=True).items():
            setattr(job, field, value)
        await self.db.commit()
        await self.db.refresh(job)
        return job

    async def delete_job(self, job_id: str, user_id: str | None = None) -> bool:
        """Delete a job and cascade to all related records. Returns True if deleted."""
        query = select(ResearchJob).where(ResearchJob.id == job_id)
        if user_id is not None:
            query = query.where(ResearchJob.user_id == user_id)
        result = await self.db.execute(query)
        job = result.scalar_one_or_none()
        if not job:
            return False
        await self.db.delete(job)
        await self.db.commit()
        return True

    # ── Workflow execution ─────────────────────────────────────────────────────

    async def run_job(self, job_id: str, user_id: str | None = None) -> ResearchJob | None:
        """
        Trigger the research workflow for a job.

        The workflow runs as an asyncio background task so the API response
        returns immediately. Job status is updated throughout execution.
        """
        job = await self.db.get(ResearchJob, job_id)
        if not job:
            return None
        if job.status == JobStatus.RUNNING:
            logger.warning(f"Job {job_id} is already running — ignoring trigger")
            return job

        job.status = JobStatus.RUNNING
        await self.db.commit()

        # Fire and forget — detach from request lifecycle
        asyncio.create_task(self._run_workflow_task(job_id))

        await self.db.refresh(job)
        return job

    async def _run_workflow_task(self, job_id: str) -> None:
        """
        Background task: builds initial state and runs the workflow graph.
        Updates job status on completion or failure.
        """
        # Import here to avoid circular import
        from app.database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            try:
                job = await db.get(ResearchJob, job_id)
                if not job:
                    logger.error(f"Job {job_id} not found in background task")
                    return

                initial_state: WorkflowState = {
                    "job_id": job.id,
                    "company_name": job.company_name,
                    "website": job.website,
                    "research_goal": job.research_goal,
                    "notes": job.notes,
                }

                final_state = await run_research_workflow(
                    db=db,
                    initial_state=initial_state,
                    enabled_stages=job.enabled_stages,
                )

                # Mark job complete
                job.status = JobStatus.COMPLETED
                errors = final_state.get("errors", [])
                if errors:
                    job.error_message = f"{len(errors)} agent error(s) encountered"
                await db.commit()

                logger.info(f"Job {job_id} completed successfully")

            except Exception as e:
                logger.error(f"Job {job_id} failed: {e}", exc_info=True)
                async with AsyncSessionLocal() as error_db:
                    job = await error_db.get(ResearchJob, job_id)
                    if job:
                        job.status = JobStatus.FAILED
                        job.error_message = str(e)
                        await error_db.commit()
