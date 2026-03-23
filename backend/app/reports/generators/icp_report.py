"""
ICPReportGenerator — LLM-synthesized ICP analysis with buyer personas and revenue targeting.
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
from app.reports.schemas import ICPReportContent, Section


class RecommendedICP(BaseModel):
    company_size: str = Field(description="Ideal company size, e.g. 50-500 employees")
    industries: list[str] = Field(description="Target industries")
    buyer_roles: list[str] = Field(description="Primary buyer roles/titles")
    geography: str = Field(description="Target geography")
    pain_points: list[str] = Field(description="Core pain points the ICP experiences")
    annual_revenue_range: str = Field(description="Annual revenue range of ideal customer")
    trigger_events: list[str] = Field(description="Events that trigger a buying decision")


class BuyerPersona(BaseModel):
    name: str = Field(description="Persona name, e.g. 'The Revenue-Focused CMO'")
    role: str = Field(description="Job title/role")
    company_context: str = Field(description="Company situation this persona is in")
    pain_points: list[str] = Field(description="Key pain points")
    goals: list[str] = Field(description="Primary goals")
    objections: list[str] = Field(description="Common objections to buying")
    how_to_reach: str = Field(description="Best channels and messaging to reach this persona")


class ICPRecommendation(BaseModel):
    priority: str = Field(description="Priority: high/medium/low")
    action: str = Field(description="Specific action to take")
    rationale: str = Field(description="Why this action")
    impact: str = Field(description="Revenue or conversion impact estimate")
    timeframe: str = Field(description="Implementation timeframe")


class ICPReportLLM(BaseModel):
    target_icp_assessment: str = Field(description="2-3 paragraph assessment of how clearly the target company defines and communicates their ICP on their website. Include what's missing.")
    recommended_icp: RecommendedICP = Field(description="Recommended ICP definition with company size, industries, buyer roles, geography, pain points, revenue range, and trigger events")
    buyer_personas: list[BuyerPersona] = Field(description="2-3 detailed buyer personas with name, role, company context, pain points, goals, objections, and how to reach")
    icp_gaps: list[str] = Field(description="4-6 specific gaps between current ICP signals on the site and best-practice ICP communication")
    competitor_icp_insights: str = Field(description="2 paragraphs analyzing how competitors define their ICP vs the target. What can be learned?")
    revenue_impact: str = Field(description="2 paragraphs on the revenue impact of clarifying ICP — include specific estimates like sales cycle reduction and lead quality improvement")
    key_findings: list[str] = Field(description="Top 5 ICP-related findings with specific evidence")
    recommendations: list[ICPRecommendation] = Field(description="Top 4 ICP recommendations, each with priority, action, rationale, impact, and timeframe")


def _get_llm():
    from app.config import settings
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    if settings.default_llm_provider == "openai":
        return ChatOpenAI(model=settings.default_llm_model, openai_api_key=settings.openai_api_key, temperature=0)
    return ChatAnthropic(model=settings.default_llm_model, anthropic_api_key=settings.anthropic_api_key, temperature=0)


class ICPReportGenerator(BaseReportGenerator):
    report_type = ReportType.ICP_REPORT
    title_template = "{company_name} — ICP Analysis Report"

    async def generate(self, job_id: str, state: WorkflowState) -> ICPReportContent:
        base = self._base_fields(state)

        r = await self.db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
        target = r.scalar_one_or_none()
        r = await self.db.execute(select(Competitor).where(Competitor.job_id == job_id))
        competitors = r.scalars().all()
        r = await self.db.execute(
            select(ExtractedInsight).where(
                ExtractedInsight.job_id == job_id,
                ExtractedInsight.category.in_([InsightCategory.ICP, InsightCategory.GTM, InsightCategory.POSITIONING])
            )
        )
        icp_insights = r.scalars().all()

        target_icp_data = json.dumps({
            "icp_signals": target.icp_signals,
            "messaging": target.messaging,
            "services": target.services,
            "positioning": target.positioning,
        }, default=str) if target else "{}"

        comp_icp_data = json.dumps([{
            "name": c.name,
            "icp_signals": c.icp_signals,
            "messaging": {"headline": (c.messaging or {}).get("headline", ""), "value_prop": (c.messaging or {}).get("value_proposition", "")},
            "positioning": {"category": (c.positioning or {}).get("category", ""), "differentiators": (c.positioning or {}).get("differentiators", [])},
        } for c in competitors], default=str)

        insight_text = "\n".join([f"- {i.title}: {i.summary[:200]}" for i in icp_insights[:12]])

        llm = _get_llm()
        structured_llm = llm.with_structured_output(ICPReportLLM, method="function_calling")

        prompt = f"""You are an ICP (Ideal Customer Profile) and revenue targeting specialist.

TARGET COMPANY: {state.get('company_name', '')} ({state.get('website', '')})
RESEARCH GOAL: {state.get('research_goal', '')}

TARGET COMPANY ICP DATA:
{target_icp_data}

COMPETITOR ICP DATA ({len(competitors)} competitors):
{comp_icp_data}

RELEVANT FINDINGS:
{insight_text}

Write a comprehensive ICP report that:
1. Assesses how clearly the target signals their ICP vs competitors (be honest if it's unclear)
2. Recommends a specific, tightly-defined ICP based on the competitive landscape and gaps
3. Creates detailed buyer personas that include how to REACH and CONVERT them
4. Quantifies the revenue impact of ICP clarity (sales cycle, close rate, lead quality)
5. Identifies which competitor ICP positioning leaves whitespace the target can own

Key ICP benchmarks to reference:
- Companies with explicit ICP: 2-3x higher landing page conversion rates
- Tight ICP = 30-50% shorter sales cycles (Forrester)
- ICP-aligned messaging = 40-60% better email open rates
- Industry-specific messaging outperforms generic by 2-5x in CTR"""

        result = await structured_llm.ainvoke([
            SystemMessage(content="You are an ICP and revenue targeting specialist. Provide specific, actionable ICP analysis with revenue impact estimates."),
            HumanMessage(content=prompt),
        ])

        competitor_icps = [
            {"competitor": c.name, "icp": c.icp_signals or {}, "messaging_signals": (c.messaging or {}).get("key_themes", [])}
            for c in competitors
        ]

        sections = [
            Section(title="Current ICP Assessment", content=result.target_icp_assessment),
            Section(title="Competitor ICP Landscape", content=result.competitor_icp_insights),
            Section(title="Revenue Impact of ICP Clarity", content=result.revenue_impact),
        ]

        return ICPReportContent(
            **base,
            target_company_icp=target.icp_signals or {} if target else {},
            competitor_icps=competitor_icps,
            icp_gaps=result.icp_gaps,
            recommended_icp={
                "company_size": result.recommended_icp.company_size,
                "industries": result.recommended_icp.industries,
                "buyer_roles": result.recommended_icp.buyer_roles,
                "geography": result.recommended_icp.geography,
                "pain_points": result.recommended_icp.pain_points,
                "annual_revenue_range": result.recommended_icp.annual_revenue_range,
                "trigger_events": result.recommended_icp.trigger_events,
            },
            buyer_personas=[
                {"name": p.name, "role": p.role, "company_context": p.company_context,
                 "pain_points": p.pain_points, "goals": p.goals, "objections": p.objections,
                 "how_to_reach": p.how_to_reach}
                for p in result.buyer_personas
            ],
            key_findings=result.key_findings,
            recommendations=[
                {"priority": r.priority, "action": r.action, "rationale": r.rationale,
                 "impact": r.impact, "timeframe": r.timeframe}
                for r in result.recommendations
            ],
            sections=sections,
        )
