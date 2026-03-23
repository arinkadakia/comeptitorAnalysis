"""
ComprehensiveReportGenerator — single unified report covering all 9 pipeline stages.

Sections:
  1. Define ICP
  2. Understand Customer Pain
  3. Analyze Competitors
  4. Identify Market Gaps
  5. Map Revenue Funnel
  6. Find Bottlenecks
  7. Quantify Revenue Impact
  8. Recommend Strategy
  9. Prioritize + Roadmap
"""
import json
import logging
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select

from app.models.company import TargetCompany, Competitor
from app.models.insight import ExtractedInsight, InsightCategory
from app.models.report import ReportType
from app.orchestration.state import WorkflowState
from app.reports.base import BaseReportGenerator
from app.reports.schemas import ComprehensiveReportContent, PrioritizedAction

logger = logging.getLogger(__name__)


# ── LLM output schemas ─────────────────────────────────────────────────────────

class Firmographics(BaseModel):
    industry: str = Field(description="Target industry")
    company_size: str = Field(description="Ideal company size range")
    revenue_range: str = Field(description="Annual revenue range of ideal customer")
    geography: str = Field(description="Target geography")
    tech_stack: list[str] = Field(description="Common tech stack signals")


class Psychographics(BaseModel):
    motivations: list[str] = Field(description="Key buyer motivations")
    fears: list[str] = Field(description="Key buyer fears and concerns")
    goals: list[str] = Field(description="Primary goals the buyer wants to achieve")
    decision_criteria: list[str] = Field(description="How the buyer makes purchasing decisions")


class ICPSection(BaseModel):
    primary_icp: str = Field(description="Concise primary ICP definition: industry + company size + job title + key pain")
    firmographics: Firmographics = Field(description="Structured firmographics for the ideal customer profile")
    psychographics: Psychographics = Field(description="Buyer psychology, motivations, fears, and decision criteria")
    icp_clarity_score: str = Field(description="Score 1-10 with rationale on how clearly the ICP is defined currently")
    icp_gaps: list[str] = Field(description="2-4 specific gaps in the current ICP targeting")
    recommended_icp: str = Field(description="Specific recommended ICP refinement with rationale")


class CustomerPainSection(BaseModel):
    primary_pains: list[str] = Field(description="Top 3-5 pains the company currently addresses")
    missed_pains: list[str] = Field(description="Top 3-5 high-value pains the company is NOT addressing")
    pain_language_gaps: list[str] = Field(description="Examples where company language differs from customer vocabulary")
    urgency_score: str = Field(description="Score 1-10 on how urgently the website communicates pain consequences")
    highest_impact_pain: str = Field(description="The single pain point that, if addressed, would most increase conversions")


class CompetitiveSection(BaseModel):
    positioning_gaps: list[str] = Field(description="3-5 specific positioning gaps vs competitors")
    differentiation_opportunities: list[str] = Field(description="3-5 genuine differentiation opportunities")
    competitive_advantages: list[str] = Field(description="2-3 areas where target company genuinely leads")
    market_gaps: list[str] = Field(description="3-5 unserved or underserved market opportunities no competitor addresses well")


class FunnelStage(BaseModel):
    name: str = Field(description="Stage name, e.g. Awareness, Consideration, Decision")
    current_state: str = Field(description="Current state of this funnel stage")
    conversion_estimate: str = Field(description="Estimated conversion rate at this stage")
    main_gap: str = Field(description="The main gap or problem at this stage")


class RevenueFunnelSection(BaseModel):
    funnel_stages: list[FunnelStage] = Field(description="Each funnel stage with name, current state, conversion estimate, and main gap")
    biggest_leakage_point: str = Field(description="The funnel stage with the highest drop-off, with evidence")
    funnel_health_score: str = Field(description="Overall funnel health 1-10 with rationale")


class BottleneckItem(BaseModel):
    bottleneck: str = Field(description="Name/description of the bottleneck")
    evidence: str = Field(description="Evidence from the research supporting this")
    monthly_revenue_loss: str = Field(description="Estimated monthly revenue lost due to this bottleneck")
    resolution_path: str = Field(description="How to resolve this bottleneck")


class BottlenecksSection(BaseModel):
    primary_bottleneck: BottleneckItem = Field(description="The #1 growth constraint with evidence, monthly revenue loss, and resolution path")
    secondary_bottlenecks: list[BottleneckItem] = Field(description="Next 2-3 bottlenecks with same structure")
    quick_removals: list[str] = Field(description="Bottlenecks that can be removed in < 2 weeks")


class RevenueCategoryItem(BaseModel):
    category: str = Field(description="Category name, e.g. Conversion, GTM, ICP")
    opportunity: str = Field(description="Revenue opportunity in this category")
    confidence: str = Field(description="Confidence level: high/medium/low")


class RevenueImpactSection(BaseModel):
    total_opportunity: str = Field(description="Total estimated annual revenue opportunity if all gaps addressed")
    by_category: list[RevenueCategoryItem] = Field(description="Revenue breakdown by category with opportunity and confidence level")
    quick_wins_value: str = Field(description="Estimated revenue from quick wins (< 30 days)")
    twelve_month_potential: str = Field(description="Realistic 12-month revenue impact with specific actions")


class StrategySection(BaseModel):
    positioning_strategy: str = Field(description="2-3 paragraph recommended positioning strategy")
    gtm_strategy: str = Field(description="2-3 paragraph recommended GTM approach")
    key_pivots: list[str] = Field(description="3-5 specific strategic pivots to make")
    north_star_metric: str = Field(description="The single metric to optimize for in next 90 days")


class RoadmapActionItem(BaseModel):
    rank: int = Field(description="Priority rank (1 = highest priority)")
    action: str = Field(description="Specific task to execute")
    rationale: str = Field(description="Why this action and why now")
    estimated_impact: str = Field(description="Expected revenue or conversion impact")
    effort: str = Field(description="Implementation effort: low/medium/high")
    timeframe: str = Field(description="When to complete this")
    owner: str = Field(description="Who should own this action (role or team)")


class RoadmapSection(BaseModel):
    actions: list[RoadmapActionItem] = Field(description="10-15 prioritized actions each with rank, specific task, rationale, estimated impact, effort, timeframe, and owner")
    phase_1_weeks_1_2: list[str] = Field(description="Quick wins: specific tasks for weeks 1-2")
    phase_2_weeks_3_6: list[str] = Field(description="Foundation: specific tasks for weeks 3-6")
    phase_3_weeks_7_12: list[str] = Field(description="Scale: specific tasks for weeks 7-12")
    phase_4_month_3_plus: list[str] = Field(description="Long-term: strategic initiatives for month 3+")


class ComprehensiveLLMOutput(BaseModel):
    icp: ICPSection
    customer_pain: CustomerPainSection
    competitive: CompetitiveSection
    revenue_funnel: RevenueFunnelSection
    bottlenecks: BottlenecksSection
    revenue_impact: RevenueImpactSection
    strategy: StrategySection
    roadmap: RoadmapSection
    executive_narrative: str = Field(
        description="3-4 paragraph executive narrative covering the situation, opportunity, and recommended path forward with specific revenue numbers"
    )
    total_revenue_opportunity: str = Field(
        description="Single line total revenue opportunity statement, e.g. '$400K-$800K additional ARR within 12 months'"
    )
    key_findings: list[str] = Field(
        description="Top 7 most impactful findings, each as one clear sentence with a specific number or fact"
    )


def _get_llm():
    from app.config import settings
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    if settings.default_llm_provider == "openai":
        return ChatOpenAI(model=settings.default_llm_model, openai_api_key=settings.openai_api_key, temperature=0)
    return ChatAnthropic(model=settings.default_llm_model, anthropic_api_key=settings.anthropic_api_key, temperature=0)


class ComprehensiveReportGenerator(BaseReportGenerator):
    report_type = ReportType.COMPREHENSIVE
    title_template = "{company_name} — Comprehensive Strategy Report"

    async def generate(self, job_id: str, state: WorkflowState) -> ComprehensiveReportContent:
        base = self._base_fields(state)

        # Load all data
        r = await self.db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
        target = r.scalar_one_or_none()

        r = await self.db.execute(select(Competitor).where(Competitor.job_id == job_id))
        competitors = r.scalars().all()

        r = await self.db.execute(select(ExtractedInsight).where(ExtractedInsight.job_id == job_id))
        insights = r.scalars().all()

        enabled_stages = state.get("enabled_stages", [])

        # Build context
        target_data = json.dumps({
            "messaging": target.messaging,
            "services": target.services,
            "metrics": target.metrics,
            "cta_strategy": target.cta_strategy,
            "trust_signals": target.trust_signals,
            "icp_signals": target.icp_signals,
            "positioning": target.positioning,
            "lead_capture_patterns": target.lead_capture_patterns,
        }, default=str) if target else "{}"

        comp_text = "\n".join([
            f"- {c.name} ({c.website}): positioning={json.dumps((c.positioning or {}).get('positioning_statement', ''), default=str)}, "
            f"icp={json.dumps((c.icp_signals or {}).get('company_size', ''), default=str)}, "
            f"cta={json.dumps((c.cta_strategy or {}).get('primary_cta', ''), default=str)}"
            for c in competitors
        ])

        # Group insights by category
        insights_by_category: dict[str, list] = {}
        for i in insights:
            cat = i.category.value
            insights_by_category.setdefault(cat, [])
            insights_by_category[cat].append(f"[{i.severity.value.upper()}] {i.title}: {i.summary[:250]}")

        insights_text = ""
        for cat, items in insights_by_category.items():
            insights_text += f"\n### {cat.upper()}\n" + "\n".join(items[:5])

        llm = _get_llm()
        structured_llm = llm.with_structured_output(ComprehensiveLLMOutput, method="function_calling")

        prompt = f"""You are a senior strategy consultant producing a comprehensive strategic analysis report.

CLIENT: {state.get('company_name', '')} ({state.get('website', '')})
RESEARCH GOAL: {state.get('research_goal', '')}
ENABLED ANALYSIS STAGES: {', '.join(enabled_stages) if enabled_stages else 'all stages'}
COMPETITORS ANALYZED: {len(competitors)}
TOTAL FINDINGS: {len(insights)}

TARGET COMPANY DATA:
{target_data}

COMPETITOR LANDSCAPE:
{comp_text}

ALL RESEARCH FINDINGS (grouped by category):
{insights_text}

TASK: Produce a comprehensive 9-section strategic report covering every stage of the analysis:

1. **DEFINE ICP** — Who is the ideal customer? Be specific with firmographics and psychographics.
2. **UNDERSTAND CUSTOMER PAIN** — What pains are addressed vs. missed? What language gaps exist?
3. **ANALYZE COMPETITORS** — Positioning gaps, differentiation opportunities, competitive advantages.
4. **IDENTIFY MARKET GAPS** — Specific unserved opportunities no competitor addresses well.
5. **MAP REVENUE FUNNEL** — Stage-by-stage funnel health, leakage points, conversion estimates.
6. **FIND BOTTLENECKS** — Apply Theory of Constraints. What is the #1 growth constraint?
7. **QUANTIFY REVENUE IMPACT** — Total opportunity with confidence ranges. Quick wins vs long-term.
8. **RECOMMEND STRATEGY** — Positioning, GTM, key pivots, and north star metric.
9. **PRIORITIZE + ROADMAP** — 10-15 prioritized actions across 4 phases (Quick Wins, Foundation, Scale, Long-Term).

REQUIREMENTS:
- Every section must contain SPECIFIC DATA from the research (quotes, metrics, competitor comparisons)
- Every revenue estimate must have a range and confidence level
- The roadmap must be executable — specific tasks, not vague directions
- The executive narrative must tell a compelling story a CEO can act on immediately
- Total revenue opportunity must synthesize all section estimates into a single defensible number"""

        result = await structured_llm.ainvoke([
            SystemMessage(content=(
                "You are a senior strategy consultant. Produce a comprehensive, "
                "data-driven strategy report. Every claim must be grounded in the "
                "research data provided. Prioritize revenue impact over completeness."
            )),
            HumanMessage(content=prompt),
        ])

        # Build prioritized actions
        roadmap_actions = [
            PrioritizedAction(
                rank=a.rank,
                action=a.action,
                rationale=a.rationale,
                estimated_impact=a.estimated_impact,
                effort=a.effort,
                timeframe=a.timeframe,
                owner=a.owner,
            )
            for a in result.roadmap.actions
        ]

        return ComprehensiveReportContent(
            **base,
            icp_definition={
                "primary_icp": result.icp.primary_icp,
                "firmographics": result.icp.firmographics.model_dump(),
                "psychographics": result.icp.psychographics.model_dump(),
                "icp_clarity_score": result.icp.icp_clarity_score,
                "icp_gaps": result.icp.icp_gaps,
                "recommended_icp": result.icp.recommended_icp,
            },
            customer_pain={
                "primary_pains": result.customer_pain.primary_pains,
                "missed_pains": result.customer_pain.missed_pains,
                "pain_language_gaps": result.customer_pain.pain_language_gaps,
                "urgency_score": result.customer_pain.urgency_score,
                "highest_impact_pain": result.customer_pain.highest_impact_pain,
            },
            competitive_analysis={
                "positioning_gaps": result.competitive.positioning_gaps,
                "differentiation_opportunities": result.competitive.differentiation_opportunities,
                "competitive_advantages": result.competitive.competitive_advantages,
            },
            market_gaps=result.competitive.market_gaps,
            revenue_funnel={
                "funnel_stages": [s.model_dump() for s in result.revenue_funnel.funnel_stages],
                "biggest_leakage_point": result.revenue_funnel.biggest_leakage_point,
                "funnel_health_score": result.revenue_funnel.funnel_health_score,
            },
            bottlenecks=[
                result.bottlenecks.primary_bottleneck.model_dump(),
                *[b.model_dump() for b in result.bottlenecks.secondary_bottlenecks],
            ],
            revenue_impact={
                "total_opportunity": result.revenue_impact.total_opportunity,
                "by_category": [c.model_dump() for c in result.revenue_impact.by_category],
                "quick_wins_value": result.revenue_impact.quick_wins_value,
                "twelve_month_potential": result.revenue_impact.twelve_month_potential,
            },
            strategy={
                "positioning_strategy": result.strategy.positioning_strategy,
                "gtm_strategy": result.strategy.gtm_strategy,
                "key_pivots": result.strategy.key_pivots,
                "north_star_metric": result.strategy.north_star_metric,
            },
            roadmap=roadmap_actions,
            total_revenue_opportunity=result.total_revenue_opportunity,
            executive_narrative=result.executive_narrative,
            key_findings=result.key_findings,
            enabled_stages=enabled_stages,
        )
