"""
BaseReportGenerator — abstract interface for all report generators.
"""
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.report import Report, ReportType, ReportStatus
from app.orchestration.state import WorkflowState
from app.reports.schemas import BaseReportContent


class BaseReportGenerator(ABC):
    """
    Abstract base for report generators.

    Subclasses implement `generate()` and return a populated content schema.
    The base class handles DB persistence.
    """

    report_type: ReportType
    title_template: str = "{company_name} — Report"

    def __init__(self, db: AsyncSession):
        self.db = db

    async def run(self, job_id: str, state: WorkflowState) -> Report:
        """
        Generate the report, persist it to DB, and return the ORM object.
        """
        company_name = state.get("company_name", "")
        title = self.title_template.format(company_name=company_name)

        # Create report record in GENERATING state
        report = Report(
            job_id=job_id,
            report_type=self.report_type,
            title=title,
            status=ReportStatus.GENERATING,
        )
        self.db.add(report)
        await self.db.commit()
        await self.db.refresh(report)

        try:
            content = await self.generate(job_id=job_id, state=state)
            report.structured_content = content.model_dump()
            report.executive_summary = self._extract_summary(content)
            report.status = ReportStatus.READY
        except Exception as e:
            import traceback
            import logging
            logging.getLogger(__name__).error(
                f"[BaseReportGenerator] {self.__class__.__name__} failed:\n{traceback.format_exc()}"
            )
            report.status = ReportStatus.FAILED
            report.error_message = str(e)

        await self.db.commit()
        await self.db.refresh(report)
        return report

    @abstractmethod
    async def generate(self, job_id: str, state: WorkflowState) -> BaseReportContent:
        """Produce the typed report content. Implemented by each subclass."""
        ...

    def _extract_summary(self, content: BaseReportContent) -> str:
        """Extract a plain-text executive summary from report content."""
        if content.key_findings:
            return "Key findings:\n" + "\n".join(f"• {f}" for f in content.key_findings[:5])
        return f"Report generated for {content.company_name}"

    def _base_fields(self, state: WorkflowState) -> dict:
        """Common fields all report generators need."""
        return {
            "company_name": state.get("company_name", ""),
            "website": state.get("website", ""),
            "research_goal": state.get("research_goal", ""),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
