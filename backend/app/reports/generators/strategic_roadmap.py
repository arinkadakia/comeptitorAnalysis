"""
StrategicRoadmapGenerator — LLM-synthesized strategic roadmap with phased implementation.
"""
import json
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select

from app.models.company import TargetCompany, Competitor
from app.models.insight import ExtractedInsight
from app.models.report import ReportType
from app.orchestration.state import WorkflowState
from app.reports.base import BaseReportGenerator
from app.reports.schemas import StrategicRoadmapContent, RoadmapPhase, Section


class RoadmapPhaseLLM(BaseModel):
    name: str = Field(description="Phase name (e.g. 'Phase I: Quick Wins')")
    timeframe: str = Field(description="Timeframe (e.g. 'Week 1-2', 'Month 1')")
    description: str = Field(description="2-3 sentences on what happens and why it comes first")
    deliverables: list[str] = Field(description="3-5 specific deliverables")
    success_metrics: list[str] = Field(description="2-4 measurable success metrics")
    revenue_target: str = Field(description="Expected revenue or conversion impact by end of phase")
    dependencies: list[str] = Field(description="What must be done before this phase starts")


class Top3Priority(BaseModel):
    action: str
    why_now: str
    revenue_impact: str
    timeframe: str


class SuccessFramework(BaseModel):
    north_star_metric: str = Field(description="The single most important metric to track")
    leading_indicators: list[str] = Field(description="Early signals of success to track weekly")
    lagging_indicators: list[str] = Field(description="Outcome metrics to track monthly")
    review_cadence: str = Field(description="How often to review progress, e.g. weekly standup + monthly review")


class StrategicRoadmapLLM(BaseModel):
    executive_overview: str = Field(description="2-3 paragraph overview of the full strategic roadmap and transformation journey")
    phases: list[RoadmapPhaseLLM] = Field(description="4 implementation phases from quick wins to long-term strategic changes")
    implementation_notes: str = Field(description="2-3 paragraphs on HOW to implement — ownership, resources, risks")
    success_framework: SuccessFramework = Field(description="Success measurement framework with north star metric, leading/lagging indicators, and review cadence")
    budget_estimate: str = Field(description="2 paragraphs on estimated investment and ROI timeline per phase")
    key_findings: list[str] = Field(description="Top 5 strategic findings from the full analysis")
    top_3_priorities: list[Top3Priority] = Field(description="The 3 highest-impact actions")


def _get_llm():
    from app.config import settings
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    if settings.default_llm_provider == "openai":
        return ChatOpenAI(model=settings.default_llm_model, openai_api_key=settings.openai_api_key, temperature=0)
    return ChatAnthropic(model=settings.default_llm_model, anthropic_api_key=settings.anthropic_api_key, temperature=0)


class StrategicRoadmapGenerator(BaseReportGenerator):
    report_type = ReportType.STRATEGIC_ROADMAP
    title_template = "{company_name} — Strategic Roadmap"

    async def generate(self, job_id: str, state: WorkflowState) -> StrategicRoadmapContent:
        base = self._base_fields(state)

        r = await self.db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
        target = r.scalar_one_or_none()
        r = await self.db.execute(select(Competitor).where(Competitor.job_id == job_id))
        competitors = r.scalars().all()
        r = await self.db.execute(select(ExtractedInsight).where(ExtractedInsight.job_id == job_id))
        all_insights = r.scalars().all()

        priority_insights = [i for i in all_insights if i.severity.value in ("critical", "high")]
        all_findings = "\n".join([
            f"[{i.severity.value.upper()}] ({i.category.value}) {i.title}: {i.summary[:250]}"
            + (f" | Impact: {(i.evidence or {}).get('revenue_impact', '')}" if i.evidence and i.evidence.get("revenue_impact") else "")
            for i in all_insights[:30]
        ])

        target_snapshot = json.dumps({
            "name": target.name if target else "",
            "services": (target.services or {}).get("primary_services", []) if target else [],
            "positioning": (target.positioning or {}).get("category", "") if target else "",
            "icp": (target.icp_signals or {}).get("company_size", "") if target else "",
            "current_metrics": target.metrics if target else {},
        }, default=str)

        llm = _get_llm()
        structured_llm = llm.with_structured_output(StrategicRoadmapLLM, method="function_calling")

        prompt = f"""You are a senior strategy consultant writing the final strategic roadmap for a competitive analysis engagement.

CLIENT: {state.get('company_name', '')} ({state.get('website', '')})
RESEARCH GOAL: {state.get('research_goal', '')}
COMPETITORS ANALYZED: {len(competitors)}

COMPANY SNAPSHOT:
{target_snapshot}

ALL FINDINGS ({len(all_insights)} total, {len(priority_insights)} high/critical):
{all_findings}

Write the definitive strategic roadmap that:
1. Sequences changes for maximum revenue impact — quick wins first for momentum
2. Is realistic about timeframes and resources
3. Provides a success measurement framework tied to revenue
4. Identifies the 3 highest-impact actions to start immediately

Roadmap sequence:
- Phase I (Week 1-2): Zero-cost quick wins — form optimization, CTA additions, messaging tweaks
- Phase II (Month 1-2): GTM refinement — ICP messaging, service page optimization
- Phase III (Month 2-4): Conversion architecture — site restructure, new landing pages
- Phase IV (Month 4+): Strategic positioning — full brand/market repositioning

Make this the action plan the CEO can hand to their team on Monday."""

        result = await structured_llm.ainvoke([
            SystemMessage(content="You are a senior strategy consultant. Write a specific, actionable, revenue-focused strategic roadmap."),
            HumanMessage(content=prompt),
        ])

        phases = [
            RoadmapPhase(
                name=p.name,
                timeframe=p.timeframe,
                description=p.description,
                deliverables=p.deliverables,
                success_metrics=p.success_metrics,
                dependencies=p.dependencies,
            )
            for p in result.phases
        ]

        recommendations = [
            {"priority": "immediate", "action": p.action, "rationale": p.why_now, "impact": p.revenue_impact, "timeframe": p.timeframe}
            for p in result.top_3_priorities
        ]

        sections = [
            Section(title="Executive Overview", content=result.executive_overview),
            Section(title="Implementation Guide", content=result.implementation_notes),
            Section(title="Investment & ROI", content=result.budget_estimate),
        ]

        return StrategicRoadmapContent(
            **base,
            phases=phases,
            implementation_notes=result.implementation_notes,
            budget_considerations=result.budget_estimate,
            success_framework={
                "north_star_metric": result.success_framework.north_star_metric,
                "leading_indicators": result.success_framework.leading_indicators,
                "lagging_indicators": result.success_framework.lagging_indicators,
                "review_cadence": result.success_framework.review_cadence,
            },
            key_findings=result.key_findings,
            recommendations=recommendations,
            sections=sections,
        )
