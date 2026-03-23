"""
ReportService — fetch and manage reports for a job.
"""
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.report import Report

logger = logging.getLogger(__name__)


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_reports_for_job(self, job_id: str) -> list[Report]:
        result = await self.db.execute(
            select(Report)
            .where(Report.job_id == job_id)
            .order_by(Report.created_at.asc())
        )
        return list(result.scalars().all())

    async def get_report(self, report_id: str) -> Report | None:
        return await self.db.get(Report, report_id)
