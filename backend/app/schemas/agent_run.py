"""
Pydantic schemas for AgentRun API responses.
"""
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel

from app.models.agent_run import AgentRunStatus


class AgentRunResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    job_id: str
    agent_name: str
    agent_version: str
    status: AgentRunStatus
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_seconds: Optional[float]
    llm_provider: Optional[str]
    llm_model: Optional[str]
    input_summary: Optional[str]
    output: Optional[dict[str, Any]]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime
