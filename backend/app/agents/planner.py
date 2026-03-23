"""
PlannerAgent — tailors the research plan to the specific research goal using an LLM.
"""
import logging
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.base import BaseAgent, AgentOutput
from app.orchestration.state import WorkflowState

logger = logging.getLogger(__name__)


class ResearchPlan(BaseModel):
    phases: list[dict]
    competitor_count: int
    max_pages_per_site: int
    report_types: list[str]
    priority_dimensions: list[str]


class PlannerOutput(AgentOutput):
    plan: ResearchPlan | None = None


class PlannerPlanLLM(BaseModel):
    competitor_count: int = Field(description="How many competitors to discover, 3-7")
    max_pages_per_site: int = Field(description="Max pages to crawl per site, 5-15")
    priority_dimensions: list[str] = Field(
        description="Which BI dimensions to prioritize based on the research goal. "
        "Choose from: messaging, services, icp_signals, cta_strategy, site_hierarchy, "
        "trust_signals, lead_capture_patterns, positioning, partnerships, metrics"
    )
    focus_areas: list[str] = Field(
        description="2-4 key analysis focus areas based on the research goal "
        "(e.g. 'conversion rate optimization', 'ICP refinement', 'GTM channel mix')"
    )


class PlannerAgent(BaseAgent[PlannerOutput]):
    name = "planner"
    version = "2.0.0"
    description = "Interprets the research goal and produces a tailored research plan"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> PlannerOutput:
        company_name = state.get("company_name", "")
        website = state.get("website", "")
        research_goal = state.get("research_goal", "")
        notes = state.get("notes", "")

        logger.info(f"[PlannerAgent] Planning for '{company_name}': {research_goal}")

        try:
            llm = self.get_llm()
            structured_llm = llm.with_structured_output(PlannerPlanLLM, method="function_calling")

            prompt = f"""You are a strategic research planner for a competitive intelligence platform.

COMPANY: {company_name}
WEBSITE: {website}
RESEARCH GOAL: {research_goal}
ADDITIONAL NOTES: {notes or "None"}

Based on this research goal, determine:
1. How many competitors to analyze (3 = focused, 7 = broad landscape scan)
2. How deep to crawl each site (5 pages = quick, 15 = comprehensive)
3. Which business intelligence dimensions are most relevant to this goal
4. Key focus areas for the analysis

If the goal is about revenue optimization → prioritize: icp_signals, gtm, services, positioning
If the goal is about conversion → prioritize: cta_strategy, lead_capture_patterns, site_hierarchy
If the goal is about market positioning → prioritize: messaging, positioning, trust_signals
If the goal is broad/general → prioritize all dimensions equally"""

            llm_plan = await structured_llm.ainvoke([
                SystemMessage(content="You are a strategic research planner. Return a structured research plan."),
                HumanMessage(content=prompt),
            ])

            plan = ResearchPlan(
                phases=[
                    {
                        "name": "Discovery",
                        "description": "Identify and profile competitors",
                        "agents": ["competitor_discovery", "web_research"],
                    },
                    {
                        "name": "Extraction",
                        "description": f"Extract {len(llm_plan.priority_dimensions)} priority dimensions",
                        "agents": ["extraction"],
                    },
                    {
                        "name": "Analysis",
                        "description": f"Deep analysis: {', '.join(llm_plan.focus_areas)}",
                        "agents": ["positioning", "conversion_audit", "gtm_strategy"],
                    },
                    {
                        "name": "Synthesis",
                        "description": "Generate strategic reports with revenue recommendations",
                        "agents": ["critic", "report_synthesis"],
                    },
                ],
                competitor_count=llm_plan.competitor_count,
                max_pages_per_site=llm_plan.max_pages_per_site,
                report_types=[
                    "executive_summary",
                    "competitive_intelligence",
                    "icp_report",
                    "gtm_revenue_audit",
                    "conversion_architecture",
                    "strategic_roadmap",
                ],
                priority_dimensions=llm_plan.priority_dimensions,
            )

        except Exception as e:
            logger.warning(f"[PlannerAgent] LLM call failed, using default plan: {e}")
            plan = ResearchPlan(
                phases=[
                    {"name": "Discovery", "description": "Find competitors", "agents": ["competitor_discovery", "web_research"]},
                    {"name": "Extraction", "description": "Extract intelligence", "agents": ["extraction"]},
                    {"name": "Analysis", "description": "Analyze findings", "agents": ["positioning", "conversion_audit", "gtm_strategy"]},
                    {"name": "Synthesis", "description": "Generate reports", "agents": ["critic", "report_synthesis"]},
                ],
                competitor_count=5,
                max_pages_per_site=10,
                report_types=["executive_summary", "competitive_intelligence", "icp_report", "gtm_revenue_audit", "conversion_architecture", "strategic_roadmap"],
                priority_dimensions=["messaging", "services", "icp_signals", "cta_strategy", "positioning", "trust_signals", "lead_capture_patterns"],
            )

        return PlannerOutput(agent_name=self.name, success=True, plan=plan)
