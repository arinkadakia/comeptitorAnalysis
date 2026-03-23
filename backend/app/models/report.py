"""
Report — a structured output document generated from a completed ResearchJob.
"""
import enum

from sqlalchemy import ForeignKey, String, Text, Enum as SAEnum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class ReportType(str, enum.Enum):
    EXECUTIVE_SUMMARY = "executive_summary"
    COMPETITIVE_INTELLIGENCE = "competitive_intelligence"
    ICP_REPORT = "icp_report"
    GTM_REVENUE_AUDIT = "gtm_revenue_audit"
    CONVERSION_ARCHITECTURE = "conversion_architecture"
    STRATEGIC_ROADMAP = "strategic_roadmap"
    COMPREHENSIVE = "comprehensive"


class ReportStatus(str, enum.Enum):
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    A generated report associated with a ResearchJob.

    The structured_content field stores the full typed report data.
    The storage_path field points to a rendered artifact (PDF, HTML, etc.)
    when file export is implemented.
    """
    __tablename__ = "reports"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Classification ─────────────────────────────────────────────────────────
    report_type: Mapped[ReportType] = mapped_column(
        SAEnum(ReportType, name="report_type"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[ReportStatus] = mapped_column(
        SAEnum(ReportStatus, name="report_status"),
        default=ReportStatus.GENERATING,
        nullable=False,
    )

    # ── Content ────────────────────────────────────────────────────────────────
    # Full structured report content (typed, matches reports/schemas.py)
    structured_content: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Executive plain-text summary (for quick previews / listings)
    executive_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── File export (TODO: implement when file storage is wired up) ────────────
    # storage_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    # export_format: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # ── Error state ────────────────────────────────────────────────────────────
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    job: Mapped["ResearchJob"] = relationship(  # type: ignore[name-defined]
        "ResearchJob",
        back_populates="reports",
    )
