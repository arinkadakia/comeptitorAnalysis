"""
ExtractedInsight — a structured finding produced by an extraction or analysis agent.
"""
import enum

from sqlalchemy import ForeignKey, String, Text, Float, Enum as SAEnum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class InsightCategory(str, enum.Enum):
    MESSAGING = "messaging"
    ICP = "icp"
    POSITIONING = "positioning"
    CTA = "cta"
    CONVERSION = "conversion"
    GTM = "gtm"
    TRUST = "trust"
    SERVICES = "services"
    COMPETITIVE_GAP = "competitive_gap"
    OPPORTUNITY = "opportunity"
    RISK = "risk"
    OTHER = "other"


class InsightSeverity(str, enum.Enum):
    """For risks and gaps — how important is this finding?"""
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ExtractedInsight(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    A single structured finding extracted from one or more source documents.

    Insights are the atomic unit of analysis. They feed the report generators.
    Each insight references where it came from (source document / agent run),
    and what evidence supports it (including quantitative signals).
    """
    __tablename__ = "extracted_insights"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    agent_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="SET NULL"),
        nullable=True,
    )

    # ── Classification ─────────────────────────────────────────────────────────
    category: Mapped[InsightCategory] = mapped_column(
        SAEnum(InsightCategory, name="insight_category"),
        nullable=False,
    )
    severity: Mapped[InsightSeverity] = mapped_column(
        SAEnum(InsightSeverity, name="insight_severity"),
        default=InsightSeverity.INFO,
        nullable=False,
    )

    # ── Content ────────────────────────────────────────────────────────────────
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    # Structured evidence — should include quantitative signals where possible
    # Example: {"metric": "cta_count", "value": 7, "benchmark": 4, "delta": "+75%"}
    evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Raw supporting quote or excerpt from source
    supporting_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Confidence score from the agent (0.0 – 1.0)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    job: Mapped["ResearchJob"] = relationship(  # type: ignore[name-defined]
        "ResearchJob",
        back_populates="insights",
    )
    agent_run: Mapped["AgentRun | None"] = relationship(  # type: ignore[name-defined]
        "AgentRun",
        back_populates="insights",
    )
