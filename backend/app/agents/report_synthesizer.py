"""
ReportSynthesisAgent — generates all structured reports from accumulated findings.

Calls each report generator, persists results to the DB.
"""
import logging

from pydantic import BaseModel
from sqlalchemy import select

from app.agents.base import BaseAgent, AgentOutput
from app.models.report import Report, ReportType, ReportStatus
from app.orchestration.state import WorkflowState
from app.reports.orchestrator import generate_all_reports

logger = logging.getLogger(__name__)


class ReportSynthesisOutput(AgentOutput):
    reports_generated: list[str] = []  # list of report IDs
    report_types: list[str] = []


class ReportSynthesisAgent(BaseAgent[ReportSynthesisOutput]):
    """
    Triggers all report generators and persists reports to the DB.
    """
    name = "report_synthesis"
    version = "1.0.0"
    description = "Generates all structured reports from accumulated research"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> ReportSynthesisOutput:
        logger.info(f"[ReportSynthesisAgent] Generating reports for job {state['job_id']}")

        reports = await generate_all_reports(
            db=self.db,
            job_id=state["job_id"],
            state=state,
        )

        report_ids = [r.id for r in reports]
        report_types = [r.report_type.value for r in reports]

        return ReportSynthesisOutput(
            agent_name=self.name,
            success=True,
            reports_generated=report_ids,
            report_types=report_types,
        )
