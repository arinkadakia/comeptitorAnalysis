"""
TargetCompany — the company being analyzed.
Competitor — competitors discovered during the research workflow.
"""
from sqlalchemy import ForeignKey, String, Text, Float, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class TargetCompany(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    The primary company submitted with a ResearchJob.
    Stores both raw scraped data and structured extracted fields.
    """
    __tablename__ = "target_companies"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,  # one target per job
    )

    # ── Identity ───────────────────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    website: Mapped[str] = mapped_column(String(512), nullable=False)
    industry: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Scraped content ────────────────────────────────────────────────────────
    raw_homepage_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_text_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Structured business intelligence (JSON fields) ─────────────────────────
    # Each field stores the output of the extraction agent for that dimension.
    messaging: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    services: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    icp_signals: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    cta_strategy: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    site_hierarchy: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    trust_signals: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    lead_capture_patterns: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    positioning: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    partnerships: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # ── Quantitative metrics (extracted or counted during analysis) ─────────────
    metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Example structure:
    # {
    #   "cta_count": 7,
    #   "service_page_count": 12,
    #   "form_field_count": 5,
    #   "clicks_to_conversion": 3,
    #   "trust_signal_count": 9,
    #   "word_count": 4200,
    #   "page_count": 24
    # }

    # ── Relationships ──────────────────────────────────────────────────────────
    job: Mapped["ResearchJob"] = relationship(  # type: ignore[name-defined]
        "ResearchJob",
        back_populates="target_company",
    )


class Competitor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    A competitor company discovered during the analysis workflow.
    Mirrors the TargetCompany structure for apples-to-apples comparison.
    """
    __tablename__ = "competitors"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Identity ───────────────────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    website: Mapped[str] = mapped_column(String(512), nullable=False)
    industry: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    discovery_source: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Confidence / relevance score assigned by the discovery agent (0.0 – 1.0)
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # ── Scraped content ────────────────────────────────────────────────────────
    raw_homepage_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_text_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Structured business intelligence (mirrors TargetCompany) ───────────────
    messaging: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    services: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    icp_signals: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    cta_strategy: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    site_hierarchy: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    trust_signals: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    lead_capture_patterns: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    positioning: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    partnerships: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # ── Quantitative metrics ────────────────────────────────────────────────────
    metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    job: Mapped["ResearchJob"] = relationship(  # type: ignore[name-defined]
        "ResearchJob",
        back_populates="competitors",
    )
    source_documents: Mapped[list["SourceDocument"]] = relationship(  # type: ignore[name-defined]
        "SourceDocument",
        back_populates="competitor",
        cascade="all, delete-orphan",
    )
