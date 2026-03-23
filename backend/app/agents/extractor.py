"""
ExtractionAgent — extracts structured business intelligence from scraped content using an LLM.

Uses LangChain's with_structured_output() to extract all 10 BI dimensions
from each company's scraped website text in a single LLM call.
"""
import json
import logging
import re
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select

from app.agents.base import BaseAgent, AgentOutput
from app.models.company import TargetCompany, Competitor
from app.orchestration.state import WorkflowState

logger = logging.getLogger(__name__)

MAX_TEXT_CHARS = 12000  # ~3000 tokens — enough to cover homepage + key pages


# ── Structured extraction schema ──────────────────────────────────────────────

class MessagingExtraction(BaseModel):
    headline: str = Field(description="Primary headline or value proposition on the homepage")
    subheadline: str = Field(description="Supporting message below the main headline")
    tone: str = Field(description="Communication tone: professional / conversational / technical / bold")
    key_themes: list[str] = Field(description="3-5 main messaging themes or pillars")
    value_proposition: str = Field(description="Core value prop in one clear sentence")
    pain_points_addressed: list[str] = Field(description="2-4 specific customer pain points the company addresses")


class ServicesExtraction(BaseModel):
    primary_services: list[str] = Field(description="Main services or products offered (3-8 items)")
    service_count: int = Field(description="Total number of distinct services/products")
    has_pricing_page: bool = Field(description="Whether they have a visible pricing page")
    pricing_model: str = Field(description="Pricing model: subscription / project-based / retainer / quote-based / freemium / unknown")
    service_tiers: list[str] = Field(description="Service tiers if mentioned (e.g. Starter, Pro, Enterprise), empty list if not")


class ICPExtraction(BaseModel):
    company_size: str = Field(description="Target company size: SMB / mid-market / enterprise / all")
    industries: list[str] = Field(description="2-5 specific target industries mentioned or implied")
    buyer_roles: list[str] = Field(description="2-4 buyer personas or job titles targeted (e.g. CMO, VP Sales)")
    geography: str = Field(description="Primary geography: global / North America / Europe / specific country")
    annual_revenue_range: str = Field(description="Target customer revenue range if mentioned, else 'not specified'")


class CTAExtraction(BaseModel):
    primary_cta: str = Field(description="Primary call-to-action button text (e.g. 'Get a Demo', 'Start Free Trial')")
    secondary_cta: str = Field(description="Secondary CTA if present, else empty string")
    cta_placements: list[str] = Field(description="Where CTAs appear: hero / nav / footer / inline / popup")
    cta_total_count: int = Field(description="Estimated total number of CTA buttons/links across the site")
    conversion_goal: str = Field(description="Primary conversion goal: demo / free_trial / contact / purchase / download")


class TrustSignalsExtraction(BaseModel):
    has_testimonials: bool
    has_case_studies: bool
    has_client_logos: bool
    has_certifications: bool
    has_awards: bool
    client_count_mentioned: str = Field(description="Number of clients if mentioned (e.g. '500+ clients'), else 'not mentioned'")
    notable_clients: list[str] = Field(description="Well-known clients named, empty list if none")
    years_in_business: str = Field(description="Years in business if mentioned, else 'not mentioned'")


class PositioningExtraction(BaseModel):
    category: str = Field(description="How they categorize themselves (e.g. 'B2B marketing agency', 'SaaS platform')")
    differentiators: list[str] = Field(description="3-5 specific claimed differentiators vs. competition")
    positioning_against: str = Field(description="What they position against (e.g. 'traditional agencies', 'manual processes')")
    target_outcome: str = Field(description="Primary outcome they promise customers")
    market_position: str = Field(description="Market position: leader / challenger / niche / unknown")


class LeadCaptureExtraction(BaseModel):
    primary_form_type: str = Field(description="Main lead form: contact_form / demo_request / trial_signup / quote_request / newsletter")
    form_field_count: int = Field(description="Number of fields in the primary lead form")
    has_live_chat: bool
    has_newsletter: bool
    has_free_resource: bool = Field(description="Whether they offer free downloads, whitepapers, etc.")
    lead_magnets: list[str] = Field(description="Specific lead magnets offered (e.g. 'Free audit', 'Ebook'), empty if none")


class MetricsExtraction(BaseModel):
    word_count: int = Field(description="Approximate total word count of scraped content")
    cta_count: int = Field(description="Estimated number of CTA buttons/links")
    trust_signal_count: int = Field(description="Number of distinct trust signals found")
    form_field_count: int = Field(description="Fields in primary lead capture form")
    estimated_page_count: int = Field(description="Estimated number of pages on the site")
    social_proof_score: int = Field(description="Social proof strength 1-10: 1=none, 5=testimonials, 10=major brands+numbers")


class CompanyIntelligenceExtraction(BaseModel):
    messaging: MessagingExtraction
    services: ServicesExtraction
    icp_signals: ICPExtraction
    cta_strategy: CTAExtraction
    trust_signals: TrustSignalsExtraction
    positioning: PositioningExtraction
    lead_capture_patterns: LeadCaptureExtraction
    metrics: MetricsExtraction
    partnerships: list[str] = Field(description="Technology partners, integrations, or channel partners mentioned")
    site_hierarchy: list[str] = Field(description="Main navigation items found on the site")


# ── Agent ─────────────────────────────────────────────────────────────────────

class ExtractionOutput(AgentOutput):
    target_extracted: bool = False
    competitors_extracted: int = 0


class ExtractionAgent(BaseAgent[ExtractionOutput]):
    name = "extraction"
    version = "2.0.0"
    description = "Extracts structured BI dimensions from scraped content using LLM"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> ExtractionOutput:
        plan = state.get("plan", {}) or {}
        priority_dims = plan.get("priority_dimensions", [])

        # ── Extract target company ─────────────────────────────────────────
        result = await self.db.execute(
            select(TargetCompany).where(TargetCompany.job_id == state["job_id"])
        )
        target = result.scalar_one_or_none()
        target_extracted = False

        if target and target.raw_text_content:
            try:
                extracted = await self._extract_dimensions(
                    name=target.name,
                    website=target.website,
                    text=target.raw_text_content,
                )
                self._apply_extraction(target, extracted)
                target_extracted = True
                logger.info(f"[ExtractionAgent] Extracted target: {target.name}")
            except Exception as e:
                logger.error(f"[ExtractionAgent] Failed to extract target {target.name}: {e}")
        else:
            logger.warning(f"[ExtractionAgent] Target company has no scraped content")

        # ── Extract competitors ────────────────────────────────────────────
        result = await self.db.execute(
            select(Competitor).where(Competitor.job_id == state["job_id"])
        )
        competitors = result.scalars().all()
        extracted_count = 0

        for competitor in competitors:
            if competitor.raw_text_content:
                try:
                    extracted = await self._extract_dimensions(
                        name=competitor.name,
                        website=competitor.website,
                        text=competitor.raw_text_content,
                    )
                    self._apply_extraction(competitor, extracted)
                    extracted_count += 1
                    logger.info(f"[ExtractionAgent] Extracted competitor: {competitor.name}")
                except Exception as e:
                    logger.error(f"[ExtractionAgent] Failed competitor {competitor.name}: {e}")
            else:
                # No scraped content — fill in minimal data from what we know
                logger.warning(f"[ExtractionAgent] No content for competitor: {competitor.name}")
                competitor.messaging = {"headline": "Not available", "note": "Site could not be scraped"}
                competitor.metrics = {"word_count": 0, "scraped": False}

        await self.db.commit()

        return ExtractionOutput(
            agent_name=self.name,
            success=True,
            target_extracted=target_extracted,
            competitors_extracted=extracted_count,
        )

    async def _extract_dimensions(self, name: str, website: str, text: str) -> CompanyIntelligenceExtraction:
        """Run a single LLM call to extract all BI dimensions from scraped text."""
        truncated = text[:MAX_TEXT_CHARS]
        word_count = len(text.split())

        llm = self.get_llm()
        structured_llm = llm.with_structured_output(CompanyIntelligenceExtraction, method="function_calling")

        prompt = f"""You are a business intelligence analyst extracting structured data from a company's website.

COMPANY: {name}
WEBSITE: {website}
APPROXIMATE WORD COUNT OF CONTENT: {word_count}

SCRAPED WEBSITE CONTENT:
{truncated}

Extract all business intelligence dimensions from this website content.
Be specific — quote actual text from the website where possible.
If something is not mentioned, make your best inference from context, or use "not mentioned".
Focus on extracting data that would be useful for competitive analysis and revenue optimization."""

        return await structured_llm.ainvoke([
            SystemMessage(content="You are a business intelligence analyst. Extract structured competitive intelligence from website content. Be precise and evidence-based."),
            HumanMessage(content=prompt),
        ])

    def _apply_extraction(self, company, extracted: CompanyIntelligenceExtraction):
        """Apply extracted dimensions to a company DB model."""
        company.messaging = extracted.messaging.model_dump()
        company.services = extracted.services.model_dump()
        company.icp_signals = extracted.icp_signals.model_dump()
        company.cta_strategy = extracted.cta_strategy.model_dump()
        company.trust_signals = extracted.trust_signals.model_dump()
        company.lead_capture_patterns = extracted.lead_capture_patterns.model_dump()
        company.positioning = extracted.positioning.model_dump()
        company.partnerships = {"partners": extracted.partnerships}
        company.site_hierarchy = {"nav_items": extracted.site_hierarchy}
        company.metrics = extracted.metrics.model_dump()
