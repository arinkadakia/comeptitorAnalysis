"""
ConversionArchitectureGenerator — LLM-synthesized conversion blueprint with page-level recommendations.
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
from app.reports.schemas import ConversionArchitectureContent, MetricComparison, Section


class SiteHierarchyRecommendation(BaseModel):
    nav_items: list[str] = Field(description="Main nav items in recommended order")
    rationale: str = Field(description="Why this navigation order")
    key_pages_to_add: list[str] = Field(description="New pages to add")


class WireframeNote(BaseModel):
    page: str = Field(description="Page name, e.g. Homepage, Services")
    current_issues: list[str] = Field(description="Current conversion issues on this page")
    recommended_changes: list[str] = Field(description="Specific changes to make")
    priority_cta: str = Field(description="Primary CTA text/placement recommendation")
    expected_conversion_lift: str = Field(description="Expected lift, e.g. +15-25%")


class ConversionMetric(BaseModel):
    metric_name: str = Field(description="Metric name")
    target_value: str = Field(description="Current value for target company")
    competitor_avg: str = Field(description="Competitor average")
    delta: str = Field(description="Difference")
    conversion_impact: str = Field(description="Impact on conversion rate")


class ConversionRecommendation(BaseModel):
    priority: str = Field(description="Priority: high/medium/low")
    action: str = Field(description="Specific page or element change")
    rationale: str = Field(description="Why this change")
    impact: str = Field(description="Conversion percentage or revenue impact")
    effort: str = Field(description="Implementation effort: low/medium/high")
    timeframe: str = Field(description="Implementation timeframe")


class ConversionArchLLM(BaseModel):
    current_state_analysis: str = Field(description="2-3 paragraph honest assessment of current conversion architecture. What's the conversion path? Where are the bottlenecks?")
    cta_strategy_analysis: str = Field(description="2 paragraphs on CTA count, placement, copy, and design vs competitors. Be specific with numbers.")
    recommended_architecture: str = Field(description="2-3 paragraphs describing the recommended new conversion architecture — what changes to make, in what order, and why.")
    site_hierarchy_recommendation: SiteHierarchyRecommendation = Field(description="Recommended site hierarchy with nav items, rationale, and key pages to add")
    wireframe_notes: list[WireframeNote] = Field(description="4-6 page wireframe notes with current issues, recommended changes, priority CTA, and expected lift")
    conversion_metrics: list[ConversionMetric] = Field(description="5-6 conversion metrics comparing target vs competitors")
    key_findings: list[str] = Field(description="Top 5 conversion findings with specific numbers")
    recommendations: list[ConversionRecommendation] = Field(description="Top 5 conversion recommendations with priority, action, rationale, impact, effort, and timeframe")


def _get_llm():
    from app.config import settings
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    if settings.default_llm_provider == "openai":
        return ChatOpenAI(model=settings.default_llm_model, openai_api_key=settings.openai_api_key, temperature=0)
    return ChatAnthropic(model=settings.default_llm_model, anthropic_api_key=settings.anthropic_api_key, temperature=0)


class ConversionArchitectureGenerator(BaseReportGenerator):
    report_type = ReportType.CONVERSION_ARCHITECTURE
    title_template = "{company_name} — Conversion Architecture Blueprint"

    async def generate(self, job_id: str, state: WorkflowState) -> ConversionArchitectureContent:
        base = self._base_fields(state)

        r = await self.db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
        target = r.scalar_one_or_none()
        r = await self.db.execute(select(Competitor).where(Competitor.job_id == job_id))
        competitors = r.scalars().all()
        r = await self.db.execute(
            select(ExtractedInsight).where(
                ExtractedInsight.job_id == job_id,
                ExtractedInsight.category.in_([
                    InsightCategory.CTA, InsightCategory.CONVERSION, InsightCategory.TRUST,
                ])
            )
        )
        conversion_insights = r.scalars().all()

        target_data = json.dumps({
            "cta_strategy": target.cta_strategy,
            "lead_capture_patterns": target.lead_capture_patterns,
            "site_hierarchy": target.site_hierarchy,
            "trust_signals": target.trust_signals,
            "metrics": target.metrics,
            "messaging": {"headline": (target.messaging or {}).get("headline", ""), "value_prop": (target.messaging or {}).get("value_proposition", "")},
        }, default=str) if target else "{}"

        comp_conversion_data = json.dumps([{
            "name": c.name,
            "cta_strategy": c.cta_strategy,
            "lead_capture_patterns": c.lead_capture_patterns,
            "trust_signals": {"has_testimonials": (c.trust_signals or {}).get("has_testimonials"), "has_case_studies": (c.trust_signals or {}).get("has_case_studies")},
            "metrics": {"cta_count": (c.metrics or {}).get("cta_count"), "form_field_count": (c.metrics or {}).get("form_field_count")},
        } for c in competitors], default=str)

        insight_text = "\n".join([f"- [{i.severity.value.upper()}] {i.title}: {i.summary[:200]}" for i in conversion_insights[:12]])

        llm = _get_llm()
        structured_llm = llm.with_structured_output(ConversionArchLLM, method="function_calling")

        prompt = f"""You are a conversion rate optimization (CRO) specialist designing a conversion architecture blueprint.

TARGET COMPANY: {state.get('company_name', '')} ({state.get('website', '')})
RESEARCH GOAL: {state.get('research_goal', '')}

TARGET CONVERSION DATA:
{target_data}

COMPETITOR CONVERSION DATA ({len(competitors)} competitors):
{comp_conversion_data}

CONVERSION FINDINGS:
{insight_text}

Design a comprehensive conversion architecture blueprint that:
1. Diagnoses exactly where leads are being lost in the current conversion path
2. Provides page-by-page wireframe recommendations with specific CTA copy suggestions
3. Recommends a conversion hierarchy (primary vs secondary CTAs for each buyer stage)
4. Quantifies the expected conversion lift from each change
5. Prioritizes quick wins (low effort, high impact) vs longer-term architectural changes

CRO benchmarks to reference:
- Reducing form fields: each field removed = ~11% more completions
- Above-fold CTA: 40-70% of conversions come from above the fold
- Social proof near CTA: 34% higher conversion
- Dual CTA (primary + secondary): captures both high and low intent visitors
- Video testimonials: 80% higher conversion than text
- Exit-intent popup: 10-15% recovery of abandoning visitors
- Sticky nav with CTA: 10-25% more CTA clicks

For the wireframe notes, be specific about what text, button placement, and social proof elements to use."""

        result = await structured_llm.ainvoke([
            SystemMessage(content="You are a CRO specialist. Design specific, page-level conversion architecture recommendations with quantified impact estimates."),
            HumanMessage(content=prompt),
        ])

        comparison_matrix = [
            MetricComparison(
                metric_name=m.metric_name,
                target_value=m.target_value,
                competitor_avg=m.competitor_avg,
                delta=m.delta,
                interpretation=m.conversion_impact,
            )
            for m in (result.conversion_metrics or [])
        ]

        current_state = {
            "analysis": result.current_state_analysis,
            "primary_cta": (target.cta_strategy or {}).get("primary_cta", "unknown") if target else "unknown",
            "cta_count": (target.metrics or {}).get("cta_count", "unknown") if target else "unknown",
            "form_fields": (target.metrics or {}).get("form_field_count", "unknown") if target else "unknown",
            "has_chat": (target.lead_capture_patterns or {}).get("has_live_chat", False) if target else False,
        }

        sections = [
            Section(title="Current Conversion State", content=result.current_state_analysis),
            Section(title="CTA Strategy Analysis", content=result.cta_strategy_analysis),
            Section(title="Recommended Architecture", content=result.recommended_architecture),
        ]

        return ConversionArchitectureContent(
            **base,
            current_conversion_state=current_state,
            cta_audit={"analysis": result.cta_strategy_analysis, "primary_cta": (target.cta_strategy or {}).get("primary_cta", "") if target else ""},
            site_hierarchy_recommendation={
                "nav_items": result.site_hierarchy_recommendation.nav_items,
                "rationale": result.site_hierarchy_recommendation.rationale,
                "key_pages_to_add": result.site_hierarchy_recommendation.key_pages_to_add,
            },
            wireframe_notes=[
                {"page": w.page, "current_issues": w.current_issues,
                 "recommended_changes": w.recommended_changes, "priority_cta": w.priority_cta,
                 "expected_conversion_lift": w.expected_conversion_lift}
                for w in result.wireframe_notes
            ],
            comparison_matrix=comparison_matrix,
            key_findings=result.key_findings,
            recommendations=[
                {"priority": r.priority, "action": r.action, "rationale": r.rationale,
                 "impact": r.impact, "effort": r.effort, "timeframe": r.timeframe}
                for r in result.recommendations
            ],
            sections=sections,
        )
