"""
Pydantic schemas for ExtractedInsight API responses.
"""
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel

from app.models.insight import InsightCategory, InsightSeverity


class InsightResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    job_id: str
    agent_run_id: Optional[str]
    category: InsightCategory
    severity: InsightSeverity
    title: str
    summary: str
    evidence: Optional[dict[str, Any]]
    supporting_quote: Optional[str]
    source_url: Optional[str]
    confidence: Optional[float]
    created_at: datetime
    updated_at: datetime
