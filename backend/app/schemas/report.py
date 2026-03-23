"""
Pydantic schemas for Report API responses.
"""
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel

from app.models.report import ReportType, ReportStatus


class ReportResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    job_id: str
    report_type: ReportType
    title: str
    status: ReportStatus
    executive_summary: Optional[str]
    structured_content: Optional[dict[str, Any]]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime


class ReportListResponse(BaseModel):
    items: list[ReportResponse]
    total: int
