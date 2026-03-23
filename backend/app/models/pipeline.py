"""
Pipeline — configurable research workflow templates.

A Pipeline defines which agents run, in what order, and with what configuration.
PipelineNode is a single step in a pipeline.
PipelineRun tracks one execution of a pipeline for a given job.
"""
import enum

from sqlalchemy import ForeignKey, String, Text, Integer, Boolean, Enum as SAEnum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class PipelineRunStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Pipeline(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    A named, reusable workflow template.
    The 'default' pipeline is used when no pipeline_id is specified on a job.
    """
    __tablename__ = "pipelines"

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # JSON config passed to the LangGraph graph builder
    graph_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    nodes: Mapped[list["PipelineNode"]] = relationship(
        "PipelineNode",
        back_populates="pipeline",
        order_by="PipelineNode.order",
        cascade="all, delete-orphan",
    )
    runs: Mapped[list["PipelineRun"]] = relationship(
        "PipelineRun",
        back_populates="pipeline",
        cascade="all, delete-orphan",
    )
    jobs: Mapped[list["ResearchJob"]] = relationship(  # type: ignore[name-defined]
        "ResearchJob",
        back_populates="pipeline",
        foreign_keys="ResearchJob.pipeline_id",
    )


class PipelineNode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    A single step (agent) within a Pipeline.
    Stores the agent identifier and any override configuration.
    """
    __tablename__ = "pipeline_nodes"

    pipeline_id: Mapped[str] = mapped_column(
        ForeignKey("pipelines.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Step definition ────────────────────────────────────────────────────────
    order: Mapped[int] = mapped_column(Integer, nullable=False)
    agent_name: Mapped[str] = mapped_column(String(128), nullable=False)
    label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Per-node config overrides (model choice, temperature, custom prompts, etc.)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    pipeline: Mapped[Pipeline] = relationship("Pipeline", back_populates="nodes")


class PipelineRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    Tracks one execution of a Pipeline for a specific ResearchJob.
    """
    __tablename__ = "pipeline_runs"

    pipeline_id: Mapped[str] = mapped_column(
        ForeignKey("pipelines.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    status: Mapped[PipelineRunStatus] = mapped_column(
        SAEnum(PipelineRunStatus, name="pipeline_run_status"),
        default=PipelineRunStatus.PENDING,
        nullable=False,
    )

    # Serialized LangGraph state snapshot for debugging / resumability
    state_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    pipeline: Mapped[Pipeline] = relationship("Pipeline", back_populates="runs")
