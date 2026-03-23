"""
AgentRun — tracks the execution of a single agent within a workflow run.
"""
import enum
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text, Float, DateTime, Enum as SAEnum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class AgentRunStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class AgentRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    Represents one execution of a named agent within a ResearchJob's workflow.

    Provides a full audit trail: what the agent received, what it produced,
    how long it took, and what model it used.
    """
    __tablename__ = "agent_runs"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Agent identity ─────────────────────────────────────────────────────────
    agent_name: Mapped[str] = mapped_column(String(128), nullable=False)
    agent_version: Mapped[str] = mapped_column(
        String(32), default="1.0.0", nullable=False
    )

    # ── Execution state ────────────────────────────────────────────────────────
    status: Mapped[AgentRunStatus] = mapped_column(
        SAEnum(AgentRunStatus, name="agent_run_status"),
        default=AgentRunStatus.QUEUED,
        nullable=False,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    # ── LLM usage tracking ─────────────────────────────────────────────────────
    llm_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(
        # Use JSON to avoid circular import from int type confusion
        String(32), nullable=True
    )
    completion_tokens: Mapped[int | None] = mapped_column(String(32), nullable=True)

    # ── Input / output ─────────────────────────────────────────────────────────
    # Full agent input context (truncated if very large)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Structured output from the agent
    output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Error details if status == FAILED
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    job: Mapped["ResearchJob"] = relationship(  # type: ignore[name-defined]
        "ResearchJob",
        back_populates="agent_runs",
    )
    insights: Mapped[list["ExtractedInsight"]] = relationship(  # type: ignore[name-defined]
        "ExtractedInsight",
        back_populates="agent_run",
    )
