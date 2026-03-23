"""
ResearchJob — the top-level entity representing a research request.
"""
import enum

from sqlalchemy import ForeignKey, String, Text, Enum as SAEnum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ResearchJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    A single research request submitted by a user.
    Drives the full multi-agent analysis workflow.
    """
    __tablename__ = "research_jobs"

    # ── Core fields ────────────────────────────────────────────────────────────
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    website: Mapped[str] = mapped_column(String(512), nullable=False)
    research_goal: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Status ─────────────────────────────────────────────────────────────────
    status: Mapped[JobStatus] = mapped_column(
        SAEnum(JobStatus, name="job_status"),
        default=JobStatus.PENDING,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Pipeline stage customization ────────────────────────────────────────────
    # JSON list of enabled stage names. None = all stages run (default behaviour).
    # Valid stage names are defined in orchestration/graph.py STAGE_NODE_MAP.
    enabled_stages: Mapped[list | None] = mapped_column(JSON, nullable=True)

    # ── User ownership ──────────────────────────────────────────────────────────
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    # ── Pipeline configuration (optional — use default pipeline if null) ───────
    pipeline_id: Mapped[str | None] = mapped_column(
        ForeignKey("pipelines.id"), nullable=True
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    target_company: Mapped["TargetCompany | None"] = relationship(  # type: ignore[name-defined]
        "TargetCompany",
        back_populates="job",
        uselist=False,
        cascade="all, delete-orphan",
    )
    competitors: Mapped[list["Competitor"]] = relationship(  # type: ignore[name-defined]
        "Competitor",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    source_documents: Mapped[list["SourceDocument"]] = relationship(  # type: ignore[name-defined]
        "SourceDocument",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    insights: Mapped[list["ExtractedInsight"]] = relationship(  # type: ignore[name-defined]
        "ExtractedInsight",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    agent_runs: Mapped[list["AgentRun"]] = relationship(  # type: ignore[name-defined]
        "AgentRun",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    reports: Mapped[list["Report"]] = relationship(  # type: ignore[name-defined]
        "Report",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    user: Mapped["User | None"] = relationship(  # type: ignore[name-defined]
        "User",
        back_populates="jobs",
        foreign_keys="[ResearchJob.user_id]",
    )
    pipeline: Mapped["Pipeline | None"] = relationship(  # type: ignore[name-defined]
        "Pipeline",
        back_populates="jobs",
        foreign_keys=[pipeline_id],
    )
