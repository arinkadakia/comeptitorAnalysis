"""
Pydantic schemas for ResearchJob API contracts.
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, HttpUrl, field_validator

from app.models.job import JobStatus


# ── Request schemas ────────────────────────────────────────────────────────────

class JobCreate(BaseModel):
    """Payload to create a new ResearchJob."""
    company_name: str
    website: str
    research_goal: str
    notes: Optional[str] = None
    pipeline_id: Optional[str] = None
    # Which pipeline stages to enable. None = run all stages.
    # Valid values: "define_icp", "customer_pain", "competitor_analysis",
    #   "market_gaps", "revenue_funnel", "bottlenecks",
    #   "revenue_impact", "recommend_strategy"
    enabled_stages: Optional[list[str]] = None

    @field_validator("website")
    @classmethod
    def normalize_website(cls, v: str) -> str:
        """Ensure website starts with http(s)://."""
        if not v.startswith(("http://", "https://")):
            return f"https://{v}"
        return v


class JobUpdate(BaseModel):
    """Partial update for a ResearchJob."""
    research_goal: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[JobStatus] = None


# ── Response schemas ───────────────────────────────────────────────────────────

class JobResponse(BaseModel):
    """Full ResearchJob response."""
    model_config = {"from_attributes": True}

    id: str
    company_name: str
    website: str
    research_goal: str
    notes: Optional[str]
    status: JobStatus
    error_message: Optional[str]
    pipeline_id: Optional[str]
    enabled_stages: Optional[list[str]]
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    """Paginated list of jobs."""
    items: list[JobResponse]
    total: int
    page: int
    page_size: int
