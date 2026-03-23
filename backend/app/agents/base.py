"""
BaseAgent — abstract interface for all research agents.

Every agent in the system:
  - Receives the current workflow state
  - Produces typed output
  - Records its run in the database (AgentRun)
  - Is versioned for traceability

Design principle: agents are pure functions on state + side effects in DB.
They should not hold mutable state between calls.
"""
import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.agent_run import AgentRun, AgentRunStatus
from app.orchestration.state import WorkflowState

logger = logging.getLogger(__name__)

OutputT = TypeVar("OutputT", bound=BaseModel)


class AgentOutput(BaseModel):
    """Base class for all agent outputs. Enforces typed, validated results."""
    agent_name: str
    success: bool
    error: str | None = None


class BaseAgent(ABC, Generic[OutputT]):
    """
    Abstract base for all research agents.

    Subclasses implement `_run()` with their core logic.
    The `run()` method wraps `_run()` with DB tracking, timing, and error handling.
    """

    # Override in each subclass
    name: str = "base_agent"
    version: str = "1.0.0"
    description: str = ""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._llm = None  # lazy-loaded in subclasses

    def get_llm(self, provider: str | None = None, model: str | None = None):
        """
        Lazy-load a LangChain LLM instance.
        Subclasses can call this to get a configured model.
        """
        provider = provider or settings.default_llm_provider
        model = model or settings.default_llm_model

        if provider == "openai":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model=model,
                openai_api_key=settings.openai_api_key,
                temperature=0,
            )
        elif provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(
                model=model,
                anthropic_api_key=settings.anthropic_api_key,
                temperature=0,
            )
        else:
            raise ValueError(f"Unknown LLM provider: {provider!r}")

    async def run(self, state: WorkflowState) -> OutputT:
        """
        Public entrypoint. Wraps `_run()` with:
          - AgentRun creation in DB
          - Timing
          - Error handling
          - Status updates
        """
        agent_run = AgentRun(
            job_id=state["job_id"],
            agent_name=self.name,
            agent_version=self.version,
            status=AgentRunStatus.RUNNING,
            started_at=datetime.now(timezone.utc),
            llm_provider=settings.default_llm_provider,
            llm_model=settings.default_llm_model,
            input_summary=self._summarize_input(state),
        )
        self.db.add(agent_run)
        await self.db.commit()
        await self.db.refresh(agent_run)

        start_time = time.monotonic()
        try:
            logger.info(f"[{self.name}] Starting for job {state['job_id']}")
            output = await self._run(state, agent_run_id=agent_run.id)
            duration = time.monotonic() - start_time

            agent_run.status = AgentRunStatus.COMPLETED
            agent_run.completed_at = datetime.now(timezone.utc)
            agent_run.duration_seconds = duration
            agent_run.output = output.model_dump() if hasattr(output, "model_dump") else {}
            await self.db.commit()

            logger.info(f"[{self.name}] Completed in {duration:.2f}s")
            return output

        except Exception as e:
            duration = time.monotonic() - start_time
            logger.error(f"[{self.name}] Failed after {duration:.2f}s: {e}", exc_info=True)

            agent_run.status = AgentRunStatus.FAILED
            agent_run.completed_at = datetime.now(timezone.utc)
            agent_run.duration_seconds = duration
            agent_run.error_message = str(e)
            await self.db.commit()
            raise

    @abstractmethod
    async def _run(self, state: WorkflowState, agent_run_id: str) -> OutputT:
        """Core agent logic. Implemented by each concrete agent."""
        ...

    def _summarize_input(self, state: WorkflowState) -> str:
        """
        Create a short summary of the input state for audit trail.
        Override in subclasses to include more relevant context.
        """
        return (
            f"Job: {state.get('job_id')} | "
            f"Company: {state.get('company_name')} | "
            f"Website: {state.get('website')}"
        )
