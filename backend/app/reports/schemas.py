"""
Typed Pydantic schemas for all report types.

These schemas define the exact structure of each report's structured_content field.
All report generators must produce output conforming to these schemas.
Adding a new report: create a subclass of BaseReportContent and a generator.
"""
from typing import Optional, Any
from pydantic import BaseModel


# ── Shared building blocks ─────────────────────────────────────────────────────

class MetricComparison(BaseModel):
    """A single quantitative comparison: target vs competitors."""
    metric_name: str
    target_value: Any
    competitor_avg: Optional[Any] = None
    benchmark: Optional[Any] = None
    delta: Optional[str] = None         # e.g. "-57%", "+2x"
    interpretation: Optional[str] = None


class Section(BaseModel):
    """A labeled section within a report."""
    title: str
    content: str
    subsections: list["Section"] = []
    metrics: list[MetricComparison] = []
    recommendations: list[str] = []


class BaseReportContent(BaseModel):
    """All reports share this base structure."""
    report_type: str
    generated_at: str                   # ISO 8601 timestamp
    company_name: str
    website: str
    research_goal: str
    # Top-level key findings for quick scanning
    key_findings: list[str] = []
    # Prioritized recommendations
    recommendations: list[dict] = []    # [{priority, action, rationale, impact}]


# ── Executive Summary ──────────────────────────────────────────────────────────

class ExecutiveSummaryContent(BaseReportContent):
    report_type: str = "executive_summary"
    situation: str
    opportunity: str
    proposed_approach: str
    expected_outcomes: list[str] = []
    risk_summary: Optional[str] = None
    metrics_snapshot: list[MetricComparison] = []
    phases: list[dict] = []             # high-level project phases


# ── Competitive Intelligence ───────────────────────────────────────────────────

class CompetitorProfile(BaseModel):
    name: str
    website: str
    positioning: Optional[str] = None
    primary_cta: Optional[str] = None
    target_market: Optional[str] = None
    key_differentiators: list[str] = []
    metrics: dict[str, Any] = {}


class CompetitiveIntelligenceContent(BaseReportContent):
    report_type: str = "competitive_intelligence"
    competitor_profiles: list[CompetitorProfile] = []
    comparison_matrix: list[MetricComparison] = []
    market_gaps: list[str] = []
    positioning_map: Optional[dict] = None
    sections: list[Section] = []


# ── ICP Report ─────────────────────────────────────────────────────────────────

class ICPReportContent(BaseReportContent):
    report_type: str = "icp_report"
    target_company_icp: dict = {}       # extracted ICP for target
    competitor_icps: list[dict] = []    # [{competitor, icp}]
    icp_gaps: list[str] = []
    recommended_icp: dict = {}
    buyer_personas: list[dict] = []
    sections: list[Section] = []


# ── GTM + Revenue Audit ────────────────────────────────────────────────────────

class GTMRevenueAuditContent(BaseReportContent):
    report_type: str = "gtm_revenue_audit"
    current_gtm_assessment: str = ""
    revenue_levers: list[dict] = []     # [{lever, priority, estimated_impact}]
    lead_gen_audit: dict = {}
    service_positioning_audit: dict = {}
    comparison_matrix: list[MetricComparison] = []
    sections: list[Section] = []


# ── Conversion Architecture Blueprint ─────────────────────────────────────────

class ConversionArchitectureContent(BaseReportContent):
    report_type: str = "conversion_architecture"
    current_conversion_state: dict = {}
    cta_audit: dict = {}
    site_hierarchy_recommendation: dict = {}
    wireframe_notes: list[dict] = []    # [{page, description, priority_cta}]
    comparison_matrix: list[MetricComparison] = []
    sections: list[Section] = []


# ── Strategic Roadmap ──────────────────────────────────────────────────────────

class RoadmapPhase(BaseModel):
    name: str
    timeframe: str
    description: str
    deliverables: list[str] = []
    success_metrics: list[str] = []
    dependencies: list[str] = []


class StrategicRoadmapContent(BaseReportContent):
    report_type: str = "strategic_roadmap"
    phases: list[RoadmapPhase] = []
    implementation_notes: str = ""
    budget_considerations: Optional[str] = None
    success_framework: dict = {}
    sections: list[Section] = []


# ── Comprehensive Strategy Report ─────────────────────────────────────────────

class PrioritizedAction(BaseModel):
    rank: int
    action: str
    rationale: str
    estimated_impact: str       # revenue or % improvement
    effort: str                 # "low" | "medium" | "high"
    timeframe: str              # e.g. "Week 1-2", "Month 1"
    owner: Optional[str] = None


class ComprehensiveReportContent(BaseReportContent):
    """
    Single unified report covering all 9 pipeline stages.
    Each stage maps to a top-level section.
    """
    report_type: str = "comprehensive"

    # Section 1: ICP Definition
    icp_definition: dict = {}           # {primary_icp, firmographics, psychographics, icp_score, gaps}

    # Section 2: Customer Pain
    customer_pain: dict = {}            # {primary_pains, missed_pains, pain_language_gaps, urgency_score}

    # Section 3: Competitive Analysis
    competitive_analysis: dict = {}     # {competitor_profiles, positioning_gaps, differentiation_opportunities}

    # Section 4: Market Gaps
    market_gaps: list[str] = []         # Specific unaddressed market opportunities

    # Section 5: Revenue Funnel
    revenue_funnel: dict = {}           # {stages, leakage_points, funnel_conversion_estimates}

    # Section 6: Bottlenecks
    bottlenecks: list[dict] = []        # [{bottleneck, evidence, monthly_revenue_loss, resolution}]

    # Section 7: Revenue Impact Quantification
    revenue_impact: dict = {}           # {total_opportunity, by_category, quick_wins, long_term}

    # Section 8: Strategy Recommendations
    strategy: dict = {}                 # {positioning_strategy, gtm_strategy, key_pivots}

    # Section 9: Prioritized Roadmap
    roadmap: list[PrioritizedAction] = []

    # Summary roll-up
    total_revenue_opportunity: str = ""
    executive_narrative: str = ""
    enabled_stages: list[str] = []
