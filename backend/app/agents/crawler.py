"""
WebResearchAgent — crawls and scrapes target + competitor websites.

Responsibilities:
  - Scrape the target company's website
  - Scrape each discovered competitor's website
  - Store raw content as SourceDocuments in the DB
  - Update TargetCompany and Competitor records with raw_text_content
  - If scraping yields < 500 words, fall back to search-augmented intelligence
"""
import asyncio
import logging

from pydantic import BaseModel
from sqlalchemy import select

from app.agents.base import BaseAgent, AgentOutput
from app.models.company import TargetCompany, Competitor
from app.models.document import SourceDocument, DocumentType
from app.orchestration.state import WorkflowState
from app.scraping.factory import get_scraper

logger = logging.getLogger(__name__)

# Minimum words before we consider scraping "good enough"
MIN_USEFUL_WORDS = 500


class CrawlSummary(BaseModel):
    url: str
    pages_scraped: int
    total_words: int
    success: bool
    error: str | None = None


class CrawlerOutput(AgentOutput):
    target_crawl: CrawlSummary | None = None
    competitor_crawls: list[CrawlSummary] = []


class WebResearchAgent(BaseAgent[CrawlerOutput]):
    """
    Crawls the target company and all discovered competitors.
    Falls back to search-augmented intelligence when direct scraping fails.
    """
    name = "web_research"
    version = "1.1.0"
    description = "Scrapes and stores content from target + competitor websites"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> CrawlerOutput:
        scraper = get_scraper()
        plan = state.get("plan", {})
        max_pages = plan.get("max_pages_per_site", 10) if plan else 10

        # ── Scrape target company ──────────────────────────────────────────────
        target_crawl = await self._crawl_site(
            job_id=state["job_id"],
            url=state["website"],
            company_name=state["company_name"],
            max_pages=max_pages,
            scraper=scraper,
            entity_type="target",
            entity_id=None,
        )

        result = await self.db.execute(
            select(TargetCompany).where(TargetCompany.job_id == state["job_id"])
        )
        target = result.scalar_one_or_none()
        if target and target_crawl["text"]:
            target.raw_text_content = target_crawl["text"]
            await self.db.commit()

        # ── Scrape competitors ─────────────────────────────────────────────────
        result = await self.db.execute(
            select(Competitor).where(Competitor.job_id == state["job_id"])
        )
        competitors = result.scalars().all()

        competitor_crawls = []
        for competitor in competitors:
            crawl = await self._crawl_site(
                job_id=state["job_id"],
                url=competitor.website,
                company_name=competitor.name,
                max_pages=max_pages,
                scraper=scraper,
                entity_type="competitor",
                entity_id=competitor.id,
            )
            if crawl["text"]:
                competitor.raw_text_content = crawl["text"]
            await self.db.commit()
            competitor_crawls.append(
                CrawlSummary(
                    url=competitor.website,
                    pages_scraped=crawl["pages"],
                    total_words=crawl["words"],
                    success=crawl["success"],
                    error=crawl.get("error"),
                )
            )

        return CrawlerOutput(
            agent_name=self.name,
            success=True,
            target_crawl=CrawlSummary(
                url=state["website"],
                pages_scraped=target_crawl["pages"],
                total_words=target_crawl["words"],
                success=target_crawl["success"],
                error=target_crawl.get("error"),
            ),
            competitor_crawls=competitor_crawls,
        )

    async def _crawl_site(
        self,
        job_id: str,
        url: str,
        company_name: str,
        max_pages: int,
        scraper,
        entity_type: str,
        entity_id: str | None,
    ) -> dict:
        """
        Crawl a site and store pages as SourceDocuments.
        If the site is JS-heavy or blocked, falls back to search-augmented
        intelligence gathering via DuckDuckGo.
        """
        logger.info(f"[CrawlerAgent] Crawling {url} (max {max_pages} pages)")

        scraped_text = ""
        scraped_words = 0
        pages_scraped = 0

        try:
            from app.scraping.firecrawl_scraper import FirecrawlScraper
            if isinstance(scraper, FirecrawlScraper):
                results = await scraper.crawl_site(url, max_pages=max_pages)
            else:
                pages = await scraper.discover_pages(url, max_pages=max_pages)
                results = await scraper.scrape_many(pages)

            all_text_parts = []
            for result in results:
                if not result.success:
                    continue
                doc_type = self._classify_page(result.url)
                doc = SourceDocument(
                    job_id=job_id,
                    competitor_id=entity_id if entity_type == "competitor" else None,
                    url=result.url,
                    doc_type=doc_type,
                    title=result.title,
                    raw_html=result.raw_html,
                    text_content=result.text_content,
                    word_count=result.word_count or 0,
                )
                self.db.add(doc)
                if result.text_content:
                    all_text_parts.append(result.text_content)
                    scraped_words += result.word_count or 0

            # Don't commit here — let the caller commit after setting raw_text_content
            # so both happen in one transaction and the competitor object isn't expired.
            scraped_text = "\n\n---\n\n".join(all_text_parts)
            pages_scraped = len(results)

        except Exception as e:
            logger.warning(f"[CrawlerAgent] Direct scrape failed for {url}: {e}", exc_info=True)

        logger.info(f"[CrawlerAgent] Direct scrape result for {url}: {scraped_words} words from {pages_scraped} pages")

        # ── Search-augmented fallback ──────────────────────────────────────────
        # If we got less than MIN_USEFUL_WORDS from direct scraping (JS SPA,
        # bot protection, etc.), pull intelligence via targeted searches instead.
        if scraped_words < MIN_USEFUL_WORDS:
            logger.info(
                f"[CrawlerAgent] {url} returned {scraped_words} words — "
                f"falling back to search-augmented intelligence for '{company_name}'"
            )
            search_text = await self._search_augmented_intelligence(company_name, url)
            if search_text:
                # Store as a synthetic document so the extraction agent can use it
                doc = SourceDocument(
                    job_id=job_id,
                    competitor_id=entity_id if entity_type == "competitor" else None,
                    url=url,
                    doc_type=DocumentType.HOMEPAGE,
                    title=f"{company_name} — search-augmented intelligence",
                    raw_html=None,
                    text_content=search_text,
                    word_count=len(search_text.split()),
                )
                self.db.add(doc)
                # Don't commit here — let the caller commit after setting raw_text_content

                # Combine with anything we did scrape
                combined = (scraped_text + "\n\n---\n\n" + search_text).strip("---\n ")
                return {
                    "text": combined,
                    "pages": pages_scraped,
                    "words": len(combined.split()),
                    "success": True,
                }

        return {
            "text": scraped_text,
            "pages": pages_scraped,
            "words": scraped_words,
            "success": scraped_words > 0,
        }

    async def _search_augmented_intelligence(self, company_name: str, url: str) -> str:
        """
        When direct scraping fails, use the LLM to generate competitive intelligence
        about the company from its training knowledge. More reliable than web search
        for well-known companies with bot protection (Ariba, Coupa, Basware, etc.).
        """
        logger.info(f"[CrawlerAgent] Using LLM fallback for '{company_name}' ({url})")
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            llm = self.get_llm()

            prompt = f"""You are a competitive intelligence researcher. The website {url} could not be scraped directly.

Using your knowledge, provide a detailed competitive intelligence profile for {company_name}. Cover:

1. **Products & Services**: What do they sell? Key features and capabilities.
2. **Target Customers**: Who buys from them? Company size, industry, job titles (ICP).
3. **Value Proposition**: What problem do they solve? How do they position themselves?
4. **Pricing**: Pricing model and approximate tiers if known.
5. **Key Differentiators**: What makes them stand out vs competitors?
6. **Go-to-Market**: How do they sell? Direct, channel, PLG, enterprise sales?
7. **Competitive Positioning**: Who do they compete with and how do they win/lose?

Be specific and factual. If you don't have confident knowledge about something, skip it rather than guessing."""

            response = await llm.ainvoke([
                SystemMessage(content="You are a competitive intelligence researcher with deep knowledge of B2B software companies."),
                HumanMessage(content=prompt),
            ])

            text = response.content if hasattr(response, "content") else str(response)
            if not text or len(text.split()) < 50:
                logger.warning(f"[CrawlerAgent] LLM fallback returned insufficient content for '{company_name}'")
                return ""

            header = (
                f"=== LLM-GENERATED INTELLIGENCE FOR: {company_name} ({url}) ===\n"
                "Note: Direct website scraping was unavailable. "
                "The following intelligence was generated from LLM training knowledge.\n\n"
            )
            logger.info(f"[CrawlerAgent] LLM fallback generated {len(text.split())} words for '{company_name}'")
            return header + text

        except Exception as e:
            logger.warning(f"[CrawlerAgent] LLM fallback failed for '{company_name}': {e}", exc_info=True)
            return ""

    @staticmethod
    def _classify_page(url: str) -> DocumentType:
        """Heuristic page type classification from URL path."""
        path = url.lower()
        if any(kw in path for kw in ["/services", "/solutions", "/products", "/offerings"]):
            return DocumentType.SERVICE_PAGE
        if any(kw in path for kw in ["/about", "/team", "/company", "/mission"]):
            return DocumentType.ABOUT_PAGE
        if any(kw in path for kw in ["/pricing", "/plans", "/packages"]):
            return DocumentType.PRICING_PAGE
        if any(kw in path for kw in ["/blog", "/articles", "/insights", "/news"]):
            return DocumentType.BLOG_POST
        if any(kw in path for kw in ["/case-study", "/case_study", "/customers", "/success"]):
            return DocumentType.CASE_STUDY
        if any(kw in path for kw in ["/contact", "/get-started", "/demo", "/quote"]):
            return DocumentType.CONTACT_PAGE
        return DocumentType.HOMEPAGE
