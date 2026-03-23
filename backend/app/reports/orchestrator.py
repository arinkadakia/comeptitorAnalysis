"""
Report orchestrator — runs all report generators for a given job.
"""
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.report import Report
from app.orchestration.state import WorkflowState
from app.reports.generators import (
    ExecutiveSummaryGenerator,
    CompetitiveIntelligenceGenerator,
    ICPReportGenerator,
    GTMRevenueAuditGenerator,
    ConversionArchitectureGenerator,
    StrategicRoadmapGenerator,
    ComprehensiveReportGenerator,
)

logger = logging.getLogger(__name__)

ALL_GENERATORS = [
    # Comprehensive report goes first — it's the primary deliverable
    ComprehensiveReportGenerator,
    ExecutiveSummaryGenerator,
    CompetitiveIntelligenceGenerator,
    ICPReportGenerator,
    GTMRevenueAuditGenerator,
    ConversionArchitectureGenerator,
    StrategicRoadmapGenerator,
]


async def generate_all_reports(
    db: AsyncSession, job_id: str, state: WorkflowState
) -> list[Report]:
    """
    Run all report generators and return a list of persisted Report objects.

    Failed generators log an error and are skipped — other reports still generate.
    """
    reports = []
    for GeneratorClass in ALL_GENERATORS:
        try:
            generator = GeneratorClass(db)
            report = await generator.run(job_id=job_id, state=state)
            reports.append(report)
            logger.info(f"Generated report: {report.report_type} (id={report.id})")
        except Exception as e:
            logger.error(f"Report generator {GeneratorClass.__name__} failed: {e}", exc_info=True)

    return reports
