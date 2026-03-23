"""
CompetitiveIntelligenceGenerator — LLM-synthesized competitive intelligence report.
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
from app.reports.schemas import (
    CompetitiveIntelligenceContent, CompetitorProfile, MetricComparison, Section
)


class CompIntelRecommendation(BaseModel):
    priority: str = Field(description="Priority: high/medium/low")
    action: str = Field(description="Specific action to take")
    rationale: str = Field(description="Why, with competitor evidence")
    impact: str = Field(description="Revenue or market impact estimate")
    timeframe: str = Field(description="Implementation timeframe")


class ComparisonSection(BaseModel):
    dimension: str = Field(description="Comparison dimension, e.g. 'Messaging', 'Pricing', 'CTA Strategy'")
    analysis: str = Field(description="Specific comparison across all companies for this dimension")


class CompIntelLLM(BaseModel):
    landscape_overview: str = Field(description="2-3 paragraph overview of the competitive landscape. Who's winning and why. What patterns exist across competitors.")
    positioning_analysis: str = Field(description="2-3 paragraph analysis comparing how the target company positions vs each competitor. Specific quotes and examples.")
    market_gaps: list[str] = Field(description="4-6 specific market gaps or underserved segments identified from competitor analysis")
    key_findings: list[str] = Field(description="Top 5 competitive intelligence findings with specific data points")
    recommendations: list[CompIntelRecommendation] = Field(description="Top 4 recommendations, each with priority, action, rationale, impact, and timeframe")
    comparison_sections: list[ComparisonSection] = Field(description="3-4 comparison dimensions across all companies")


def _get_llm():
    from app.config import settings
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    if settings.default_llm_provider == "openai":
        return ChatOpenAI(model=settings.default_llm_model, openai_api_key=settings.openai_api_key, temperature=0)
    return ChatAnthropic(model=settings.default_llm_model, anthropic_api_key=settings.anthropic_api_key, temperature=0)


class CompetitiveIntelligenceGenerator(BaseReportGenerator):
    report_type = ReportType.COMPETITIVE_INTELLIGENCE
    title_template = "{company_name} — Competitive Intelligence Report"

    async def generate(self, job_id: str, state: WorkflowState) -> CompetitiveIntelligenceContent:
        base = self._base_fields(state)

        r = await self.db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
        target = r.scalar_one_or_none()
        r = await self.db.execute(select(Competitor).where(Competitor.job_id == job_id))
        competitors = r.scalars().all()
        r = await self.db.execute(
            select(ExtractedInsight).where(
                ExtractedInsight.job_id == job_id,
                ExtractedInsight.category.in_([
                    InsightCategory.POSITIONING, InsightCategory.MESSAGING,
                    InsightCategory.COMPETITIVE_GAP, InsightCategory.SERVICES,
                ])
            )
        )
        positioning_insights = r.scalars().all()

        # Build rich competitor profiles
        profiles = []
        for comp in competitors:
            profiles.append(CompetitorProfile(
                name=comp.name,
                website=comp.website,
                positioning=(comp.positioning or {}).get("category", ""),
                primary_cta=(comp.cta_strategy or {}).get("primary_cta", ""),
                target_market=(comp.icp_signals or {}).get("company_size", ""),
                key_differentiators=(comp.positioning or {}).get("differentiators", []),
                metrics=comp.metrics or {},
            ))

        # Build full company context for LLM
        def company_summary(name, website, obj):
            return {
                "name": name, "website": website,
                "headline": (obj.messaging or {}).get("headline", "") if obj.messaging else "",
                "value_prop": (obj.messaging or {}).get("value_proposition", "") if obj.messaging else "",
                "differentiators": (obj.positioning or {}).get("differentiators", []) if obj.positioning else [],
                "primary_cta": (obj.cta_strategy or {}).get("primary_cta", "") if obj.cta_strategy else "",
                "icp": (obj.icp_signals or {}).get("company_size", "") if obj.icp_signals else "",
                "industries": (obj.icp_signals or {}).get("industries", []) if obj.icp_signals else [],
                "trust_signals": {k: v for k, v in (obj.trust_signals or {}).items() if k in ["has_testimonials", "has_case_studies", "notable_clients"]} if obj.trust_signals else {},
                "metrics": obj.metrics or {},
            }

        all_companies = []
        if target:
            all_companies.append({"role": "TARGET", **company_summary(target.name, target.website, target)})
        for c in competitors:
            all_companies.append({"role": "COMPETITOR", **company_summary(c.name, c.website, c)})

        insight_text = "\n".join([
            f"- {i.title}: {i.summary[:200]}"
            for i in positioning_insights[:15]
        ])

        llm = _get_llm()
        structured_llm = llm.with_structured_output(CompIntelLLM, method="function_calling")

        prompt = f"""You are a competitive intelligence analyst writing a comprehensive competitive landscape report.

TARGET COMPANY: {state.get('company_name', '')} ({state.get('website', '')})
RESEARCH GOAL: {state.get('research_goal', '')}

FULL COMPANY DATA (target + {len(competitors)} competitors):
{json.dumps(all_companies, indent=2, default=str)}

RELEVANT FINDINGS FROM ANALYSIS:
{insight_text}

Write a competitive intelligence report that:
1. Explains what each competitor is doing well that the target should learn from
2. Identifies specific messaging, CTA, and positioning patterns used across the competitive set
3. Pinpoints clear market gaps — segments or pain points NO competitor is addressing well
4. Quantifies competitive gaps with specific numbers where available
5. Provides actionable intelligence the target company can act on immediately

Be specific — use actual quotes from the data, compare actual numbers, and name actual competitors."""

        result = await structured_llm.ainvoke([
            SystemMessage(content="You are a competitive intelligence analyst. Provide specific, evidence-backed analysis comparing companies across all dimensions."),
            HumanMessage(content=prompt),
        ])

        comparison_matrix = []
        for comp in competitors:
            t_ctas = (target.metrics or {}).get("cta_count", "?") if target else "?"
            c_ctas = (comp.metrics or {}).get("cta_count", "?")
            if t_ctas != "?" and c_ctas != "?":
                try:
                    delta = f"{round((int(t_ctas) - int(c_ctas)) / max(int(c_ctas), 1) * 100)}%"
                except Exception:
                    delta = None
                comparison_matrix.append(MetricComparison(
                    metric_name=f"CTA Count vs {comp.name}",
                    target_value=t_ctas,
                    competitor_avg=c_ctas,
                    delta=delta,
                ))

        sections = [
            Section(title="Competitive Landscape Overview", content=result.landscape_overview),
            Section(title="Positioning & Messaging Analysis", content=result.positioning_analysis),
        ]
        for cs in (result.comparison_sections or []):
            sections.append(Section(title=cs.dimension, content=cs.analysis))

        return CompetitiveIntelligenceContent(
            **base,
            competitor_profiles=profiles,
            comparison_matrix=comparison_matrix,
            market_gaps=result.market_gaps,
            key_findings=result.key_findings,
            recommendations=[
                {"priority": r.priority, "action": r.action, "rationale": r.rationale,
                 "impact": r.impact, "timeframe": r.timeframe}
                for r in result.recommendations
            ],
            sections=sections,
        )
