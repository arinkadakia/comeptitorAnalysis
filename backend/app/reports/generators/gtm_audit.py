"""
GTMRevenueAuditGenerator — LLM-synthesized GTM and revenue audit with specific levers.
"""
import json
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select

from app.models.company import TargetCompany, Competitor
from app.models.insight import ExtractedInsight, InsightCategory
from app.models.report import ReportType
from app.orchestration.state import WorkflowState
from app.reports.base import BaseReportGenerator
from app.reports.schemas import GTMRevenueAuditContent, MetricComparison, Section


class RevenueLever(BaseModel):
    lever: str = Field(description="Name of the revenue lever")
    priority: str = Field(description="Priority: high/medium/low")
    current_state: str = Field(description="What exists now")
    recommended_change: str = Field(description="What to change")
    estimated_impact: str = Field(description="Dollar or percentage impact estimate")
    effort: str = Field(description="Implementation effort: low/medium/high")
    timeframe: str = Field(description="Expected timeframe")


class GTMRecommendation(BaseModel):
    priority: str = Field(description="Priority: high/medium/low")
    action: str = Field(description="Specific action to take")
    rationale: str = Field(description="Why this action")
    impact: str = Field(description="Dollar or percentage impact estimate")
    timeframe: str = Field(description="Implementation timeframe")
    owner: str = Field(description="Who should execute this (role/team)")


class GTMComparisonMetric(BaseModel):
    metric_name: str = Field(description="Name of the metric")
    target_value: str = Field(description="Value for target company")
    competitor_avg: str = Field(description="Competitor average")
    delta: str = Field(description="Difference")
    revenue_implication: str = Field(description="Revenue impact of this gap")


class GTMAuditLLM(BaseModel):
    current_gtm_assessment: str = Field(description="2-3 paragraph honest assessment of current GTM motion based on website signals. What channels are they using? What's working? What's broken?")
    revenue_levers: list[RevenueLever] = Field(description="5-7 specific revenue levers with lever name, priority, current state, recommended change, estimated impact, effort, and timeframe")
    lead_gen_analysis: str = Field(description="2-3 paragraphs analyzing lead generation infrastructure vs competitors. Form fields, CTAs, lead magnets, chat, trial options.")
    service_positioning_analysis: str = Field(description="2 paragraphs on how services are packaged and positioned. Are high-margin services prominent? Is pricing clear enough?")
    channel_recommendations: list[str] = Field(description="4-6 specific GTM channel recommendations based on the competitive landscape and company positioning")
    key_findings: list[str] = Field(description="Top 5 GTM/revenue findings with specific evidence and numbers")
    recommendations: list[GTMRecommendation] = Field(description="Top 5 revenue recommendations, each with priority, action, rationale, impact, timeframe, and owner")
    comparison_metrics: list[GTMComparisonMetric] = Field(description="4-6 metrics comparing target vs competitor average")


def _get_llm():
    from app.config import settings
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    if settings.default_llm_provider == "openai":
        return ChatOpenAI(model=settings.default_llm_model, openai_api_key=settings.openai_api_key, temperature=0)
    return ChatAnthropic(model=settings.default_llm_model, anthropic_api_key=settings.anthropic_api_key, temperature=0)


class GTMRevenueAuditGenerator(BaseReportGenerator):
    report_type = ReportType.GTM_REVENUE_AUDIT
    title_template = "{company_name} — GTM & Revenue Audit"

    async def generate(self, job_id: str, state: WorkflowState) -> GTMRevenueAuditContent:
        base = self._base_fields(state)

        r = await self.db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
        target = r.scalar_one_or_none()
        r = await self.db.execute(select(Competitor).where(Competitor.job_id == job_id))
        competitors = r.scalars().all()
        r = await self.db.execute(
            select(ExtractedInsight).where(
                ExtractedInsight.job_id == job_id,
                ExtractedInsight.category.in_([
                    InsightCategory.GTM, InsightCategory.ICP, InsightCategory.SERVICES,
                    InsightCategory.OPPORTUNITY, InsightCategory.RISK,
                ])
            )
        )
        gtm_insights = r.scalars().all()

        target_data = json.dumps({
            "services": target.services,
            "icp_signals": target.icp_signals,
            "cta_strategy": target.cta_strategy,
            "lead_capture_patterns": target.lead_capture_patterns,
            "positioning": target.positioning,
            "metrics": target.metrics,
            "trust_signals": target.trust_signals,
            "partnerships": target.partnerships,
        }, default=str) if target else "{}"

        comp_data = json.dumps([{
            "name": c.name,
            "services": {"primary_services": (c.services or {}).get("primary_services", []), "pricing_model": (c.services or {}).get("pricing_model", "")},
            "cta_strategy": c.cta_strategy,
            "lead_capture_patterns": c.lead_capture_patterns,
            "icp_signals": c.icp_signals,
            "metrics": c.metrics,
        } for c in competitors], default=str)

        insight_text = "\n".join([f"- [{i.severity.value.upper()}] {i.title}: {i.summary[:200]}" for i in gtm_insights[:15]])

        llm = _get_llm()
        structured_llm = llm.with_structured_output(GTMAuditLLM, method="function_calling")

        prompt = f"""You are a GTM strategy and revenue optimization consultant conducting a deep audit.

TARGET COMPANY: {state.get('company_name', '')} ({state.get('website', '')})
RESEARCH GOAL: {state.get('research_goal', '')}

TARGET COMPANY DATA:
{target_data}

COMPETITOR GTM DATA ({len(competitors)} competitors):
{comp_data}

GTM & REVENUE FINDINGS:
{insight_text}

Write a comprehensive GTM & Revenue Audit that:
1. Assesses current GTM motion honestly — what channels, what's working, what's costing revenue
2. Identifies 5-7 specific revenue levers with dollar or percentage impact estimates
3. Benchmarks lead gen infrastructure vs competitors (form fields, CTAs, lead magnets, pricing transparency)
4. Analyzes service packaging for revenue optimization — are high-margin services promoted first?
5. Recommends the 5 highest-ROI changes with specific implementation guidance

Revenue optimization benchmarks:
- Pricing page → 3x more qualified leads (reduces unqualified inquiries)
- Case studies on service pages → 70% higher close rate
- Free trial/freemium → 40-80% more pipeline entry points
- Reducing form fields from 8→4 → 30-50% more completions
- ICP-aligned landing pages → 2-5x conversion improvement
- Live chat → 20-40% conversion lift on high-intent pages

Estimate revenue impact in actual dollar ranges where possible (e.g., "for a company doing $500K ARR, this change could unlock $75-150K in new ARR")."""

        result = await structured_llm.ainvoke([
            SystemMessage(content="You are a GTM strategy and revenue optimization consultant. Provide specific, quantified revenue analysis with actionable recommendations."),
            HumanMessage(content=prompt),
        ])

        comparison_matrix = [
            MetricComparison(
                metric_name=m.metric_name,
                target_value=m.target_value,
                competitor_avg=m.competitor_avg,
                delta=m.delta,
                interpretation=m.revenue_implication,
            )
            for m in (result.comparison_metrics or [])
        ]

        lead_gen_audit = {
            "analysis": result.lead_gen_analysis,
            "cta_count": (target.metrics or {}).get("cta_count", "unknown") if target else "unknown",
            "form_fields": (target.metrics or {}).get("form_field_count", "unknown") if target else "unknown",
            "has_live_chat": (target.lead_capture_patterns or {}).get("has_live_chat", False) if target else False,
            "has_free_resource": (target.lead_capture_patterns or {}).get("has_free_resource", False) if target else False,
        }

        service_audit = {
            "analysis": result.service_positioning_analysis,
            "primary_services": (target.services or {}).get("primary_services", []) if target else [],
            "pricing_model": (target.services or {}).get("pricing_model", "unknown") if target else "unknown",
            "has_pricing_page": (target.services or {}).get("has_pricing_page", False) if target else False,
        }

        sections = [
            Section(title="Current GTM Assessment", content=result.current_gtm_assessment),
            Section(title="Lead Generation Infrastructure", content=result.lead_gen_analysis),
            Section(title="Service Positioning for Revenue", content=result.service_positioning_analysis),
            Section(title="Channel Strategy Recommendations", content="\n".join(f"• {r}" for r in result.channel_recommendations)),
        ]

        return GTMRevenueAuditContent(
            **base,
            current_gtm_assessment=result.current_gtm_assessment,
            revenue_levers=[
                {"lever": l.lever, "priority": l.priority, "current_state": l.current_state,
                 "recommended_change": l.recommended_change, "estimated_impact": l.estimated_impact,
                 "effort": l.effort, "timeframe": l.timeframe}
                for l in result.revenue_levers
            ],
            lead_gen_audit=lead_gen_audit,
            service_positioning_audit=service_audit,
            comparison_matrix=comparison_matrix,
            key_findings=result.key_findings,
            recommendations=[
                {"priority": r.priority, "action": r.action, "rationale": r.rationale,
                 "impact": r.impact, "timeframe": r.timeframe, "owner": r.owner}
                for r in result.recommendations
            ],
            sections=sections,
        )
