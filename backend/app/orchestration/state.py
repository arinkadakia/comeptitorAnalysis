"""
WorkflowState — typed state dict that flows through the LangGraph StateGraph.

This is the single source of truth that all nodes read from and write to.
Using TypedDict ensures type safety across the entire workflow.
"""
from typing import TypedDict, Optional, Any


class WorkflowState(TypedDict, total=False):
    """
    Shared state for the research workflow graph.

    Fields are populated progressively as the workflow executes:
      - Job fields are set at workflow start
      - Agent outputs are merged in as each node completes
      - Error fields are set if a node fails
    """

    # ── Job context (set at workflow start) ────────────────────────────────────
    job_id: str
    company_name: str
    website: str
    research_goal: str
    notes: Optional[str]

    # ── Pipeline configuration ──────────────────────────────────────────────────
    # Which analysis stages to run. If None/empty, all stages run.
    # Valid values: "define_icp", "customer_pain", "competitor_analysis",
    #   "market_gaps", "revenue_funnel", "bottlenecks",
    #   "revenue_impact", "recommend_strategy"
    enabled_stages: list[str]

    # ── Planner output ─────────────────────────────────────────────────────────
    plan: Optional[dict]             # ResearchPlan.model_dump()

    # ── Discovery output ───────────────────────────────────────────────────────
    competitors: list[dict]          # list of DiscoveredCompetitor.model_dump()

    # ── Crawler output ─────────────────────────────────────────────────────────
    crawl_summary: Optional[dict]

    # ── Extraction output ──────────────────────────────────────────────────────
    extraction_complete: bool

    # ── Analysis outputs ───────────────────────────────────────────────────────
    icp_findings: list[dict]
    customer_pain_findings: list[dict]
    positioning_findings: list[dict]
    revenue_funnel_findings: list[dict]
    bottleneck_findings: list[dict]
    conversion_findings: list[dict]
    gtm_findings: list[dict]
    critic_findings: list[dict]

    # ── Report synthesis output ────────────────────────────────────────────────
    report_ids: list[str]

    # ── Error tracking ─────────────────────────────────────────────────────────
    errors: list[dict]              # [{agent, message, timestamp}]

    # ── Workflow metadata ──────────────────────────────────────────────────────
    current_phase: Optional[str]
    completed_agents: list[str]
