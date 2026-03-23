"""
Pydantic schemas for TargetCompany and Competitor.
"""
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel


class CompanyMetrics(BaseModel):
    """Quantitative metrics extracted from a company's web presence."""
    cta_count: Optional[int] = None
    service_page_count: Optional[int] = None
    form_field_count: Optional[int] = None
    clicks_to_conversion: Optional[int] = None
    trust_signal_count: Optional[int] = None
    word_count: Optional[int] = None
    page_count: Optional[int] = None
    # Extendable — add more as extraction agents surface them


class TargetCompanyResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    job_id: str
    name: str
    website: str
    industry: Optional[str]
    description: Optional[str]
    messaging: Optional[dict[str, Any]]
    services: Optional[dict[str, Any]]
    icp_signals: Optional[dict[str, Any]]
    cta_strategy: Optional[dict[str, Any]]
    site_hierarchy: Optional[dict[str, Any]]
    trust_signals: Optional[dict[str, Any]]
    lead_capture_patterns: Optional[dict[str, Any]]
    positioning: Optional[dict[str, Any]]
    partnerships: Optional[dict[str, Any]]
    metrics: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime


class CompetitorResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    job_id: str
    name: str
    website: str
    industry: Optional[str]
    description: Optional[str]
    relevance_score: Optional[float]
    discovery_source: Optional[str]
    messaging: Optional[dict[str, Any]]
    services: Optional[dict[str, Any]]
    icp_signals: Optional[dict[str, Any]]
    cta_strategy: Optional[dict[str, Any]]
    site_hierarchy: Optional[dict[str, Any]]
    trust_signals: Optional[dict[str, Any]]
    lead_capture_patterns: Optional[dict[str, Any]]
    positioning: Optional[dict[str, Any]]
    partnerships: Optional[dict[str, Any]]
    metrics: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime
