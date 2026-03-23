"""
ExecutiveSummaryGenerator — LLM-synthesized executive summary with revenue insights.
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
from app.reports.schemas import ExecutiveSummaryContent, MetricComparison


class ExecRecommendation(BaseModel):
    priority: str = Field(description="Priority level: high/medium/low")
    action: str = Field(description="Specific action to take")
    rationale: str = Field(description="Why this action, with evidence from research")
    impact: str = Field(description="Revenue or percentage impact estimate")
    timeframe: str = Field(description="Expected timeframe to implement")


class ExecKeyMetric(BaseModel):
    metric_name: str = Field(description="Name of the metric")
    target_value: str = Field(description="Current value for target company")
    competitor_avg: str = Field(description="Competitor average value")
    delta: str = Field(description="Difference/gap")
    interpretation: str = Field(description="What this means for revenue")


class ExecutiveSummaryLLM(BaseModel):
    situation: str = Field(description="2-3 paragraph situation analysis with specific data points from the research")
    opportunity: str = Field(description="2-3 paragraph opportunity analysis with specific revenue estimates (dollars or percentages)")
    proposed_approach: str = Field(description="Recommended strategic approach based on findings, in priority order")
    expected_outcomes: list[str] = Field(description="4-6 specific, quantified expected outcomes (e.g. '+20-30% conversion rate', '+$150K ARR within 6 months')")
    key_findings: list[str] = Field(description="Top 5 most impactful findings, each as one clear sentence with a specific number or fact")
    top_recommendations: list[ExecRecommendation] = Field(description="Top 5 recommendations, each with priority, action, rationale, impact, and timeframe")
    key_metrics: list[ExecKeyMetric] = Field(description="4-6 key metrics comparing target vs competitors")
    risk_summary: str = Field(description="2-3 sentences on key risks and the revenue cost of inaction")


def _get_llm():
    from app.config import settings
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    if settings.default_llm_provider == "openai":
        return ChatOpenAI(model=settings.default_llm_model, openai_api_key=settings.openai_api_key, temperature=0)
    return ChatAnthropic(model=settings.default_llm_model, anthropic_api_key=settings.anthropic_api_key, temperature=0)


class ExecutiveSummaryGenerator(BaseReportGenerator):
    report_type = ReportType.EXECUTIVE_SUMMARY
    title_template = "{company_name} — Executive Summary"

    async def generate(self, job_id: str, state: WorkflowState) -> ExecutiveSummaryContent:
        base = self._base_fields(state)

        r = await self.db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
        target = r.scalar_one_or_none()
        r = await self.db.execute(select(Competitor).where(Competitor.job_id == job_id))
        competitors = r.scalars().all()
        r = await self.db.execute(select(ExtractedInsight).where(ExtractedInsight.job_id == job_id))
        insights = r.scalars().all()

        high_insights = [i for i in insights if i.severity.value in ("high", "critical")]
        insight_text = "\n".join([
            f"[{i.severity.value.upper()}] ({i.category.value}) {i.title}: {i.summary[:300]}"
            for i in insights[:25]
        ])
        comp_text = "\n".join([
            f"- {c.name}: messaging={json.dumps((c.messaging or {}).get('headline', ''), default=str)}, "
            f"cta={json.dumps((c.cta_strategy or {}).get('primary_cta', ''), default=str)}, "
            f"icp={json.dumps((c.icp_signals or {}).get('company_size', ''), default=str)}"
            for c in competitors
        ])
        target_data = json.dumps({
            "messaging": target.messaging,
            "services": target.services,
            "metrics": target.metrics,
            "cta_strategy": target.cta_strategy,
            "trust_signals": target.trust_signals,
            "icp_signals": target.icp_signals,
            "positioning": target.positioning,
        }, default=str) if target else "{}"

        llm = _get_llm()
        structured_llm = llm.with_structured_output(ExecutiveSummaryLLM, method="function_calling")

        prompt = f"""You are a senior strategy consultant writing an executive summary for a competitive analysis engagement.

CLIENT: {state.get('company_name', '')} ({state.get('website', '')})
RESEARCH GOAL: {state.get('research_goal', '')}
COMPETITORS ANALYZED: {len(competitors)}
TOTAL FINDINGS: {len(insights)} ({len(high_insights)} high/critical priority)

TARGET COMPANY DATA:
{target_data}

COMPETITOR SUMMARY:
{comp_text}

ALL FINDINGS:
{insight_text}

Write a compelling executive summary that:
1. States the current situation with specific data points from the research
2. Quantifies revenue opportunities with specific numbers (e.g. "$200-400K additional ARR")
3. Prioritizes recommendations by revenue impact — highest ROI first
4. Connects each finding back to the research goal
5. Is readable by a CEO/founder in 3 minutes — direct, data-driven, no filler

Focus on what will MAXIMIZE REVENUE and HOW to get there specifically for this company."""

        result = await structured_llm.ainvoke([
            SystemMessage(content="You are a senior strategy consultant. Write executive summaries that are specific, data-driven, and laser-focused on revenue impact."),
            HumanMessage(content=prompt),
        ])

        metrics_snapshot = [
            MetricComparison(
                metric_name=m.metric_name,
                target_value=m.target_value,
                competitor_avg=m.competitor_avg,
                delta=m.delta,
                interpretation=m.interpretation,
            )
            for m in (result.key_metrics or [])
        ]

        return ExecutiveSummaryContent(
            **base,
            situation=result.situation,
            opportunity=result.opportunity,
            proposed_approach=result.proposed_approach,
            expected_outcomes=result.expected_outcomes,
            risk_summary=result.risk_summary,
            key_findings=result.key_findings,
            recommendations=[
                {"priority": r.priority, "action": r.action, "rationale": r.rationale,
                 "impact": r.impact, "timeframe": r.timeframe}
                for r in result.top_recommendations
            ],
            metrics_snapshot=metrics_snapshot,
            phases=[
                {"name": "Phase I: Quick Wins", "timeframe": "Weeks 1-2", "focus": "CTA + form optimization, messaging updates"},
                {"name": "Phase II: GTM Refinement", "timeframe": "Weeks 3-6", "focus": "ICP targeting, service repositioning"},
                {"name": "Phase III: Conversion Architecture", "timeframe": "Weeks 7-10", "focus": "Full site conversion overhaul"},
                {"name": "Phase IV: Measurement & Scale", "timeframe": "Month 3+", "focus": "A/B testing, revenue attribution"},
            ],
        )
