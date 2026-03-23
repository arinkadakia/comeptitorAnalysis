"""
Analysis agents — LLM-powered strategic analysis producing revenue-focused findings.

Each agent loads extracted company data from DB, runs a targeted LLM analysis,
and persists InsightRows with specific evidence and revenue impact estimates.
"""
import json
import logging
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select

from app.agents.base import BaseAgent, AgentOutput
from app.models.company import TargetCompany, Competitor
from app.models.insight import ExtractedInsight, InsightCategory, InsightSeverity
from app.orchestration.state import WorkflowState

logger = logging.getLogger(__name__)


# ── Shared models ─────────────────────────────────────────────────────────────

class Finding(BaseModel):
    title: str
    summary: str
    category: str
    severity: str = "medium"
    evidence: dict | None = None


class InsightFindingLLM(BaseModel):
    title: str = Field(description="Short specific title, max 12 words, no jargon")
    summary: str = Field(description="2-4 sentences with specific numbers, quotes from website, and direct comparison to competitors")
    category: str = Field(description="One of: messaging, icp, positioning, cta, conversion, gtm, trust, services, competitive_gap, opportunity, risk")
    severity: str = Field(description="critical (immediate revenue risk), high (significant opportunity), medium (important improvement), low (minor optimization), info (context)")
    evidence: dict = Field(default_factory=dict, description="Key-value pairs of specific data points, e.g. {'target_cta_count': 2, 'competitor_avg': 7, 'gap': '-71%'}")
    revenue_impact: str = Field(description="Estimated revenue impact or % improvement potential (e.g. '+15-25% conversion rate', '$50K+ ARR opportunity')")
    recommended_action: str = Field(description="One specific, actionable next step (1-2 sentences)")


class AnalysisFindingsLLM(BaseModel):
    findings: list[InsightFindingLLM] = Field(description="5-8 specific, evidence-backed findings")


class AnalysisOutput(AgentOutput):
    findings: list[Finding] = []


# ── Shared DB helper ──────────────────────────────────────────────────────────

async def _build_company_context(db, job_id: str, dimensions: list[str] | None = None) -> tuple[str, dict, list]:
    """
    Load target + competitor extracted data from DB and build a rich context string.
    Returns (context_str, target_dict, competitors_list)
    """
    # Load target
    result = await db.execute(select(TargetCompany).where(TargetCompany.job_id == job_id))
    target = result.scalar_one_or_none()

    # Load competitors
    result = await db.execute(select(Competitor).where(Competitor.job_id == job_id))
    competitors = result.scalars().all()

    if not target:
        return "No target company data available.", {}, []

    def _fmt(label: str, data: dict | None, keys: list[str] | None = None) -> str:
        if not data:
            return f"  {label}: not extracted\n"
        if keys:
            subset = {k: data[k] for k in keys if k in data}
        else:
            subset = {k: v for k, v in data.items() if not k.startswith("_")}
        return f"  {label}: {json.dumps(subset, default=str)}\n"

    ctx = f"═══ TARGET COMPANY: {target.name} ({target.website}) ═══\n"
    ctx += _fmt("Messaging", target.messaging)
    ctx += _fmt("Services", target.services)
    ctx += _fmt("ICP Signals", target.icp_signals)
    ctx += _fmt("CTA Strategy", target.cta_strategy)
    ctx += _fmt("Trust Signals", target.trust_signals)
    ctx += _fmt("Positioning", target.positioning)
    ctx += _fmt("Lead Capture", target.lead_capture_patterns)
    ctx += _fmt("Metrics", target.metrics)

    comp_dicts = []
    for i, comp in enumerate(competitors, 1):
        ctx += f"\n─── COMPETITOR {i}: {comp.name} ({comp.website}) ───\n"
        ctx += _fmt("Messaging", comp.messaging)
        ctx += _fmt("Services", comp.services)
        ctx += _fmt("ICP Signals", comp.icp_signals)
        ctx += _fmt("CTA Strategy", comp.cta_strategy)
        ctx += _fmt("Trust Signals", comp.trust_signals)
        ctx += _fmt("Positioning", comp.positioning)
        ctx += _fmt("Lead Capture", comp.lead_capture_patterns)
        ctx += _fmt("Metrics", comp.metrics)
        comp_dicts.append({
            "name": comp.name,
            "website": comp.website,
            "messaging": comp.messaging,
            "cta_strategy": comp.cta_strategy,
            "metrics": comp.metrics,
            "positioning": comp.positioning,
            "icp_signals": comp.icp_signals,
        })

    target_dict = {
        "name": target.name, "website": target.website,
        "messaging": target.messaging, "services": target.services,
        "icp_signals": target.icp_signals, "cta_strategy": target.cta_strategy,
        "trust_signals": target.trust_signals, "positioning": target.positioning,
        "lead_capture_patterns": target.lead_capture_patterns, "metrics": target.metrics,
    }

    return ctx, target_dict, comp_dicts


async def _persist_insights(db, job_id: str, agent_run_id: str, findings: list[InsightFindingLLM]):
    for f in findings:
        evidence = f.evidence or {}
        # Enrich evidence with revenue context
        evidence["revenue_impact"] = f.revenue_impact
        evidence["recommended_action"] = f.recommended_action

        insight = ExtractedInsight(
            job_id=job_id,
            agent_run_id=agent_run_id,
            category=next(
                (m for m in InsightCategory if m.value == f.category),
                InsightCategory.OTHER
            ),
            severity=next(
                (s for s in InsightSeverity if s.value == f.severity),
                InsightSeverity.MEDIUM
            ),
            title=f.title,
            summary=f.summary,
            evidence=evidence,
            confidence=0.85,
        )
        db.add(insight)
    await db.commit()


# ── Positioning Agent ──────────────────────────────────────────────────────────

class PositioningAgent(BaseAgent[AnalysisOutput]):
    name = "positioning"
    version = "2.0.0"
    description = "LLM-powered competitive positioning and market gap analysis"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[PositioningAgent] Analyzing positioning for {state.get('company_name')}")

        context, target, competitors = await _build_company_context(self.db, state["job_id"])

        if not target:
            return AnalysisOutput(agent_name=self.name, success=True, findings=[])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        num_competitors = len(competitors)

        prompt = f"""You are a competitive positioning strategist analyzing a company versus its competitors.

RESEARCH GOAL: {state.get('research_goal', 'Improve competitive positioning and revenue')}

COMPANY DATA:
{context}

ANALYSIS FOCUS: Competitive Positioning & Market Differentiation

Analyze the target company's positioning vs {num_competitors} competitors and generate 5-8 findings covering:

1. MESSAGING GAPS: How does the headline/value prop compare? Is it specific enough? Do competitors quantify outcomes and the target doesn't?
2. DIFFERENTIATION WEAKNESSES: Where are differentiators weak, generic, or identical to competitors?
3. POSITIONING CATEGORY: Are they in the right category? Is there a better frame they're missing?
4. COMPETITIVE ADVANTAGES: Where does the target genuinely outperform competitors?
5. MARKET GAPS: What segments or pain points do NO competitors address well?
6. MESSAGING OPPORTUNITIES: What specific language/claims would differentiate them?

For each finding:
- Use EXACT quotes from the website data where possible
- Compare specific numbers (e.g. "headline uses 0 quantified outcomes vs competitor avg of 2.3")
- Estimate revenue impact of closing the gap
- Give one concrete, actionable recommendation

Severity guide:
- critical: messaging actively repels customers or is factually misleading
- high: significant revenue opportunity being missed (>10% potential improvement)
- medium: important but not urgent improvement
- low: minor polish
- info: context/benchmark data"""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a competitive positioning strategist. Provide specific, data-backed findings with revenue impact estimates."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[PositioningAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence={**(f.evidence or {}), "revenue_impact": f.revenue_impact})
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)


# ── Conversion Audit Agent ─────────────────────────────────────────────────────

class ConversionAuditAgent(BaseAgent[AnalysisOutput]):
    name = "conversion_audit"
    version = "2.0.0"
    description = "LLM-powered conversion path and CTA analysis"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[ConversionAuditAgent] Auditing conversion for {state.get('company_name')}")

        context, target, competitors = await _build_company_context(self.db, state["job_id"])

        if not target:
            return AnalysisOutput(agent_name=self.name, success=True, findings=[])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        prompt = f"""You are a conversion rate optimization (CRO) specialist auditing a company's website conversion path.

RESEARCH GOAL: {state.get('research_goal', 'Improve conversion rates and lead generation')}

COMPANY DATA:
{context}

ANALYSIS FOCUS: Conversion Architecture & Lead Capture Optimization

Analyze conversion paths and generate 5-8 findings covering:

1. CTA QUANTITY & PLACEMENT: How many CTAs exist vs competitors? Where are they placed? Above the fold?
2. FORM FRICTION: How many form fields vs competitor average? What's the estimated conversion impact?
3. PRIMARY CONVERSION GOAL CLARITY: Is the #1 desired action obvious from the homepage?
4. TRUST-TO-CTA RATIO: Is there enough social proof before asking for conversion?
5. LEAD MAGNET GAPS: Do competitors offer free tools/resources that the target doesn't?
6. MICRO-CONVERSIONS: Are there enough low-friction options (newsletter, free resource) for cold visitors?
7. MOBILE CONVERSION: Any signals suggesting poor mobile conversion optimization?

Industry benchmarks to use in your analysis:
- Average CTA count per B2B site: 5-9
- Optimal lead form fields: 3-5 (each additional field reduces conversion ~11%)
- Sites with social proof above the fold convert 34% better
- Live chat increases conversions by 20-40%
- Free trials/tools increase qualified leads by 40-80%

For each finding, include specific numbers comparing target vs competitors and estimate the conversion rate or revenue impact."""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a CRO specialist. Provide specific, quantified conversion findings with revenue impact estimates."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[ConversionAuditAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence={**(f.evidence or {}), "revenue_impact": f.revenue_impact})
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)


# ── GTM Strategy Agent ─────────────────────────────────────────────────────────

class GTMStrategyAgent(BaseAgent[AnalysisOutput]):
    name = "gtm_strategy"
    version = "2.0.0"
    description = "LLM-powered GTM strategy, ICP, and revenue lever analysis"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[GTMStrategyAgent] Analyzing GTM for {state.get('company_name')}")

        context, target, competitors = await _build_company_context(self.db, state["job_id"])

        if not target:
            return AnalysisOutput(agent_name=self.name, success=True, findings=[])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        prompt = f"""You are a GTM strategy consultant and revenue optimization expert analyzing a company's go-to-market approach.

RESEARCH GOAL: {state.get('research_goal', 'Maximize revenue through better GTM strategy')}

COMPANY DATA:
{context}

ANALYSIS FOCUS: GTM Strategy, ICP Clarity & Revenue Optimization

Generate 6-8 findings covering:

1. ICP CLARITY SCORE: How clearly is the ideal customer defined on the website? Do competitors do it better?
2. REVENUE LEVERS: Which high-margin services are buried vs. prominently featured?
3. SERVICE PACKAGING: Are services packaged for easy buying decisions vs. requiring discovery calls?
4. CHANNEL MIX SIGNALS: What GTM channels does the website suggest (SEO, paid, content, partnerships)?
5. PRICING TRANSPARENCY: How does pricing visibility compare to competitors? What's the conversion impact?
6. SALES CYCLE OPTIMIZATION: Are there signals the sales cycle could be shortened?
7. UPSELL/CROSS-SELL: Is there infrastructure for expansion revenue on the website?
8. MARKET TIMING: Are there underserved segments or market shifts visible in the competitive landscape?

Revenue-focused frameworks to apply:
- ICP clarity → shorter sales cycles (30-50% faster close when ICP is explicit)
- Pricing visibility → 3x more qualified leads (HubSpot benchmark)
- Case studies in target industry → 70% higher close rate
- Competitor gaps = your revenue opportunity: size each gap

For each finding, estimate specific revenue impact (e.g., '+$200K ARR from adding pricing page', '+15% close rate from ICP-specific landing pages')."""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a GTM strategy and revenue optimization consultant. Provide specific, actionable findings with revenue impact estimates in dollars or percentages."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[GTMStrategyAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence={**(f.evidence or {}), "revenue_impact": f.revenue_impact})
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)


# ── ICP Definition Agent ───────────────────────────────────────────────────────

class ICPDefinitionAgent(BaseAgent[AnalysisOutput]):
    name = "icp_definition"
    version = "1.0.0"
    description = "Defines the Ideal Customer Profile from extracted company and competitor data"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[ICPDefinitionAgent] Defining ICP for {state.get('company_name')}")

        context, target, competitors = await _build_company_context(self.db, state["job_id"])

        if not target:
            return AnalysisOutput(agent_name=self.name, success=True, findings=[])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        prompt = f"""You are a B2B ICP (Ideal Customer Profile) strategist defining who the target company's best customers are.

RESEARCH GOAL: {state.get('research_goal', 'Define and refine the Ideal Customer Profile')}

COMPANY DATA:
{context}

ANALYSIS FOCUS: Define the Ideal Customer Profile with specificity

Generate 5-8 findings covering:

1. CURRENT ICP CLARITY: How clearly is the ICP defined on the website? Industry, company size, job title, pain point?
2. ICP VS COMPETITOR ICP: Are competitors targeting a more specific or more valuable ICP segment?
3. FIRMOGRAPHIC GAPS: What firmographic signals (revenue, headcount, tech stack, growth stage) are missing from the ICP?
4. PSYCHOGRAPHIC SIGNALS: What buyer motivations, fears, and goals does the current messaging address vs. miss?
5. ICP MISMATCH: Is there evidence the company is targeting too broad or the wrong segment?
6. HIGH-VALUE ICP OPPORTUNITY: Which underserved customer segment would be highest lifetime value?
7. ICP-MESSAGING ALIGNMENT: Does the website messaging speak directly to the ICP's top 3 pain points?

For each finding:
- Use exact data from website (e.g. "homepage addresses 'teams' but never specifies company size or industry")
- Compare ICP specificity vs competitors with a score or example
- Estimate revenue impact of better ICP targeting (e.g. "+30% close rate with explicit ICP", "2x LTV from enterprise segment")
- Give one specific, actionable ICP refinement"""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a B2B ICP strategist. Define ideal customer profiles with specificity and revenue-focused rationale."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[ICPDefinitionAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence={**(f.evidence or {}), "revenue_impact": f.revenue_impact})
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)


# ── Customer Pain Agent ─────────────────────────────────────────────────────────

class CustomerPainAgent(BaseAgent[AnalysisOutput]):
    name = "customer_pain"
    version = "1.0.0"
    description = "Analyzes customer pain points addressed and missed by the company vs competitors"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[CustomerPainAgent] Analyzing customer pain for {state.get('company_name')}")

        context, target, competitors = await _build_company_context(self.db, state["job_id"])

        if not target:
            return AnalysisOutput(agent_name=self.name, success=True, findings=[])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        prompt = f"""You are a customer research specialist analyzing pain points and how well a company addresses them.

RESEARCH GOAL: {state.get('research_goal', 'Understand and address customer pain points')}

COMPANY DATA:
{context}

ANALYSIS FOCUS: Customer Pain Points — Addressed vs. Missed

Generate 5-8 findings covering:

1. PAIN POINTS ADDRESSED: What specific customer pains does the company explicitly address on the website?
2. PAIN POINTS MISSED: What major pains does the ICP likely have that are NOT addressed?
3. PAIN HIERARCHY: Are the most acute pains (burning problems) featured prominently vs buried?
4. COMPETITOR PAIN COVERAGE: Which pains are competitors addressing that the target company ignores?
5. EMOTIONAL vs LOGICAL PAIN: Does messaging address emotional pain (fear of failure, embarrassment) or only logical pain (cost, time)?
6. PAIN LANGUAGE: Does the company use the exact words and phrases customers use to describe their pain?
7. URGENCY SIGNALS: Does the website create urgency around the pain ("every month you wait costs you...")?

Industry benchmarks:
- Companies that lead with customer pain convert 40% more than those that lead with features
- Using the customer's exact pain vocabulary increases engagement by 55%
- Addressing emotional pain alongside logical pain increases enterprise close rates by 25%

For each finding, estimate revenue impact and provide a specific, actionable recommendation."""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a customer research specialist. Identify pain point gaps and opportunities with revenue impact estimates."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[CustomerPainAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence={**(f.evidence or {}), "revenue_impact": f.revenue_impact})
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)


# ── Revenue Funnel Agent ────────────────────────────────────────────────────────

class RevenueFunnelAgent(BaseAgent[AnalysisOutput]):
    name = "revenue_funnel"
    version = "1.0.0"
    description = "Maps the full revenue funnel from awareness to close and identifies stage-by-stage gaps"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[RevenueFunnelAgent] Mapping revenue funnel for {state.get('company_name')}")

        context, target, competitors = await _build_company_context(self.db, state["job_id"])

        if not target:
            return AnalysisOutput(agent_name=self.name, success=True, findings=[])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        prompt = f"""You are a revenue operations specialist mapping the complete revenue funnel for a company.

RESEARCH GOAL: {state.get('research_goal', 'Map and optimize the revenue funnel')}

COMPANY DATA:
{context}

ANALYSIS FOCUS: Full Revenue Funnel Mapping — Awareness → Interest → Consideration → Decision → Close → Expand

Generate 6-8 findings covering each funnel stage:

1. AWARENESS STAGE: What content/channels create top-of-funnel awareness? SEO signals, blog, social proof?
2. INTEREST STAGE: Is there a clear value proposition that creates interest? Free resources, lead magnets?
3. CONSIDERATION STAGE: Does the site nurture prospects in comparison mode? Case studies, comparisons, ROI calculators?
4. DECISION STAGE: Are there risk-reducers for final decision? Free trials, demos, money-back guarantees, security/compliance info?
5. CONVERSION MECHANICS: How easy is it to take the next step? Friction count, CTA clarity, response time promises?
6. POST-SALE EXPANSION: Is there upsell/cross-sell infrastructure? Customer portal, feature tiers, success stories?
7. FUNNEL LEAKAGE: Where is the highest likely drop-off point based on available signals?
8. COMPETITOR FUNNEL COMPARISON: Which funnel stages do top competitors do better?

Revenue benchmarks:
- A/B tested landing pages: 30-50% higher conversion
- ROI calculators: 50% more qualified leads
- Free trial: 40-80% more trial-to-paid conversion vs demo-only
- Reference customers in same industry: 70% higher close rate

For each finding, identify which funnel stage it impacts and estimate the revenue improvement from fixing it."""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a revenue operations specialist. Map funnel stages with specific gap analysis and revenue impact."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[RevenueFunnelAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence={**(f.evidence or {}), "revenue_impact": f.revenue_impact})
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)


# ── Bottleneck Agent ────────────────────────────────────────────────────────────

class BottleneckAgent(BaseAgent[AnalysisOutput]):
    name = "bottleneck"
    version = "1.0.0"
    description = "Identifies the most critical revenue bottlenecks constraining growth"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[BottleneckAgent] Identifying bottlenecks for {state.get('company_name')}")

        # Load all insights already generated for synthesis
        result = await self.db.execute(
            select(ExtractedInsight).where(ExtractedInsight.job_id == state["job_id"])
        )
        all_insights = result.scalars().all()

        context, target, competitors = await _build_company_context(self.db, state["job_id"])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        insights_summary = "\n".join([
            f"[{i.severity.value.upper()}] ({i.category.value}) {i.title}: {i.summary[:200]}"
            for i in all_insights[:30]
        ]) if all_insights else "No prior findings yet."

        prompt = f"""You are a growth consultant identifying the single biggest bottlenecks constraining revenue growth.

RESEARCH GOAL: {state.get('research_goal', 'Find and remove revenue bottlenecks')}
COMPANY: {state.get('company_name', '')}

COMPANY DATA:
{context}

PRIOR FINDINGS SUMMARY:
{insights_summary}

ANALYSIS FOCUS: Revenue Bottleneck Identification & Prioritization

Apply the Theory of Constraints: find the ONE constraint that, if removed, unlocks the most revenue.

Generate 5-7 findings covering:

1. PRIMARY BOTTLENECK: What is the single biggest constraint limiting revenue right now? (Awareness? Lead quality? Conversion? Deal size? Retention?)
2. BOTTLENECK EVIDENCE: What specific signals from the website and competitive data confirm this bottleneck?
3. SECONDARY BOTTLENECKS: What are the next 2-3 constraints after the primary one?
4. CONSTRAINT INTERDEPENDENCIES: How do bottlenecks compound each other? (e.g., weak ICP → poor quality leads → low close rate)
5. QUICK WIN vs STRUCTURAL FIX: Which bottlenecks can be removed in < 2 weeks vs require 3+ month projects?
6. COMPETITIVE BOTTLENECK COMPARISON: Are competitors facing the same bottleneck, or have they solved it?
7. COST OF INACTION: What is the estimated monthly revenue loss from each unresolved bottleneck?

For each bottleneck:
- Be specific (not "improve marketing" but "homepage has no social proof above the fold, causing 60%+ bounce rate")
- Estimate monthly revenue leakage
- Provide a specific resolution path with timeline"""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a growth consultant applying Theory of Constraints to revenue optimization. Be specific and quantified."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[BottleneckAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence=f.evidence)
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)


# ── Critic Agent ───────────────────────────────────────────────────────────────

class CriticAgent(BaseAgent[AnalysisOutput]):
    name = "critic"
    version = "2.0.0"
    description = "LLM-powered review of all findings for quality, consistency, and prioritization"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> AnalysisOutput:
        logger.info(f"[CriticAgent] Reviewing findings for job {state.get('job_id')}")

        # Load all existing insights for this job
        result = await self.db.execute(
            select(ExtractedInsight).where(ExtractedInsight.job_id == state["job_id"])
        )
        all_insights = result.scalars().all()

        if not all_insights:
            return AnalysisOutput(agent_name=self.name, success=True, findings=[])

        # Build a summary of all insights
        insights_summary = "\n".join([
            f"[{i.severity.value.upper()}] {i.title}: {i.summary[:200]}"
            for i in all_insights
        ])

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(AnalysisFindingsLLM, method="function_calling")

        prompt = f"""You are a senior strategy consultant reviewing a competitive analysis for quality and completeness.

RESEARCH GOAL: {state.get('research_goal', 'Maximize revenue')}
COMPANY: {state.get('company_name', '')}

ALL FINDINGS GENERATED SO FAR ({len(all_insights)} total):
{insights_summary}

CRITIC REVIEW TASK:
1. Identify any CONTRADICTIONS between findings (flag them)
2. Identify MISSING PERSPECTIVES not covered (e.g., if all findings are about website but none about business model)
3. Generate 2-3 META-INSIGHTS that synthesize multiple findings into a bigger picture
4. Identify the SINGLE HIGHEST PRIORITY change that would have the most revenue impact
5. Flag any findings that seem UNSUPPORTED or overstated

Generate 3-5 meta-level findings that:
- Synthesize patterns across the individual findings
- Identify the root cause connecting multiple issues
- Prioritize the top 3 actions by revenue impact
- Highlight any strategic blindspots in the analysis

These should be higher-level strategic observations, not repeating what's already been said."""

        try:
            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a senior strategy consultant conducting a quality review. Provide meta-level strategic synthesis, not repeats of existing findings."),
                HumanMessage(content=prompt),
            ])
            findings_llm = result.findings
        except Exception as e:
            logger.error(f"[CriticAgent] LLM call failed: {e}")
            findings_llm = []

        await _persist_insights(self.db, state["job_id"], agent_run_id, findings_llm)

        findings = [
            Finding(title=f.title, summary=f.summary, category=f.category,
                    severity=f.severity, evidence=f.evidence)
            for f in findings_llm
        ]
        return AnalysisOutput(agent_name=self.name, success=True, findings=findings)
