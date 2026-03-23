"""
CompetitorDiscoveryAgent — discovers real competitors using DuckDuckGo search + LLM scoring.
"""
import asyncio
import logging
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select

from app.agents.base import BaseAgent, AgentOutput
from app.models.company import Competitor
from app.orchestration.state import WorkflowState

logger = logging.getLogger(__name__)


class DiscoveredCompetitor(BaseModel):
    name: str
    website: str
    description: str | None = None
    relevance_score: float = 0.8
    discovery_source: str = "llm"


class DiscoveryOutput(AgentOutput):
    competitors: list[DiscoveredCompetitor] = []


class CompetitorItemLLM(BaseModel):
    name: str = Field(description="Company name")
    website: str = Field(description="Full URL, e.g. https://competitor.com")
    description: str = Field(default="", description="1-2 sentences on what they offer and why they compete")
    relevance_score: float = Field(default=0.8, description="How directly they compete: 1.0=identical, 0.7=similar niche, 0.5=partial")


class CompetitorListLLM(BaseModel):
    competitors: list[CompetitorItemLLM] = Field(
        default_factory=list,
        description="List of discovered direct competitors"
    )


class CompetitorDiscoveryAgent(BaseAgent[DiscoveryOutput]):
    name = "competitor_discovery"
    version = "2.0.0"
    description = "Discovers real competitors using web search and LLM analysis"

    async def _run(self, state: WorkflowState, agent_run_id: str) -> DiscoveryOutput:
        company_name = state.get("company_name", "")
        website = state.get("website", "")
        research_goal = state.get("research_goal", "")
        plan = state.get("plan", {})
        max_competitors = plan.get("competitor_count", 5) if plan else 5

        logger.info(f"[DiscoveryAgent] Finding competitors for: {company_name}")

        # Step 1: Search DuckDuckGo for competitors
        search_results = await self._search_competitors(company_name, website)

        # Step 2: Use LLM to filter and score the results
        competitors = await self._score_with_llm(
            company_name=company_name,
            website=website,
            research_goal=research_goal,
            search_results=search_results,
            max_competitors=max_competitors,
        )

        # Step 3: Persist to DB
        for comp in competitors:
            # Skip if website is same as target
            if comp.website.rstrip("/") == website.rstrip("/"):
                continue
            db_competitor = Competitor(
                job_id=state["job_id"],
                name=comp.name,
                website=comp.website,
                description=comp.description,
                relevance_score=comp.relevance_score,
                discovery_source=comp.discovery_source,
            )
            self.db.add(db_competitor)

        await self.db.commit()
        logger.info(f"[DiscoveryAgent] Saved {len(competitors)} competitors to DB")

        return DiscoveryOutput(agent_name=self.name, success=True, competitors=competitors)

    async def _search_competitors(self, company_name: str, website: str) -> list[dict]:
        """Search DuckDuckGo for competitor information."""
        try:
            from duckduckgo_search import DDGS

            # Extract domain to anchor searches to the actual business, not just the name
            domain = website.replace("https://", "").replace("http://", "").split("/")[0]

            queries = [
                f'"{company_name}" {domain} software competitors alternatives',
                f'companies similar to "{company_name}" {domain}',
            ]

            all_results = []
            loop = asyncio.get_running_loop()

            for query in queries[:2]:  # Limit to 2 queries to avoid rate limiting
                try:
                    def _search(q):
                        with DDGS() as ddgs:
                            return list(ddgs.text(q, max_results=10))

                    results = await loop.run_in_executor(None, lambda q=query: _search(q))
                    all_results.extend(results)
                    await asyncio.sleep(0.5)  # Brief pause between searches
                except Exception as e:
                    logger.warning(f"[DiscoveryAgent] Search query '{query}' failed: {e}")

            # Deduplicate by href
            seen = set()
            unique = []
            for r in all_results:
                href = r.get("href", "")
                if href and href not in seen and website not in href:
                    seen.add(href)
                    unique.append(r)

            logger.info(f"[DiscoveryAgent] Found {len(unique)} search results")
            return unique[:20]

        except ImportError:
            logger.warning("[DiscoveryAgent] duckduckgo_search not installed, using LLM-only discovery")
            return []
        except Exception as e:
            logger.warning(f"[DiscoveryAgent] DuckDuckGo search failed: {e}")
            return []

    async def _score_with_llm(
        self,
        company_name: str,
        website: str,
        research_goal: str,
        search_results: list[dict],
        max_competitors: int,
    ) -> list[DiscoveredCompetitor]:
        """Use LLM to identify and score real competitors from search results."""
        try:
            llm = self.get_llm()
            structured_llm = llm.with_structured_output(CompetitorListLLM, method="function_calling")

            # Format search results for the LLM
            if search_results:
                results_text = "\n".join([
                    f"- {r.get('title', 'Unknown')}: {r.get('href', '')} — {r.get('body', '')[:200]}"
                    for r in search_results[:15]
                ])
                search_context = f"\nSEARCH RESULTS TO ANALYZE:\n{results_text}"
            else:
                search_context = "\nNo search results available — use your knowledge to identify competitors."

            prompt = f"""You are a competitive intelligence researcher identifying real competitors for a business.

TARGET COMPANY: {company_name}
WEBSITE: {website}
RESEARCH GOAL: {research_goal}
{search_context}

STEP 1 — Identify what this company actually does:
Look at the website domain ({website}) carefully. Do NOT infer the business from the company name alone — names can be misleading (e.g. "Zip HQ" is a procurement SaaS, not a zip-file tool; "Apple" is consumer electronics, not fruit). Use the domain, any search results, and your knowledge of the company to determine:
- What product or service do they sell?
- Who is their target customer (SMB, enterprise, consumer, etc.)?
- What category/industry are they in?

STEP 2 — Identify the {max_competitors} most relevant DIRECT competitors in that same category.

Rules:
- Only include real companies with real websites (must be a valid URL starting with https://)
- Competitors must be in the SAME product/service category as determined in Step 1
- Exclude the target company itself
- Exclude general directories, review sites (G2, Capterra, etc.), or news articles
- If search results are provided, use them as hints — but discard any that are clearly in the wrong category
- If insufficient from search, use your knowledge of the competitive landscape
- Score relevance CAREFULLY — most competitors should score 0.7-0.9, NOT 1.0:
  * 1.0 = nearly identical product, same ICP, direct head-to-head substitute
  * 0.9 = same category, slightly different segment or feature set
  * 0.7 = similar space but meaningfully different approach or customer
  * 0.5 = adjacent market, partial overlap only
  * Do NOT give all competitors the same score. Differentiate based on actual fit.

For each competitor, provide:
- name: Company name
- website: Full URL (e.g., https://competitor.com)
- description: 1-2 sentences on what they offer and why they compete with {company_name}
- relevance_score: 0.5-1.0"""

            result = await structured_llm.ainvoke([
                SystemMessage(content="You are a competitive intelligence researcher. Identify real competitors with valid website URLs."),
                HumanMessage(content=prompt),
            ])

            competitors = []
            for c in result.competitors[:max_competitors]:
                # Validate it looks like a real URL
                website_url = c.website
                if not website_url.startswith("http"):
                    website_url = f"https://{website_url}"

                competitors.append(DiscoveredCompetitor(
                    name=c.name,
                    website=website_url,
                    description=c.description,
                    relevance_score=float(c.relevance_score),
                    discovery_source="duckduckgo+llm" if search_results else "llm",
                ))

            return competitors

        except Exception as e:
            logger.error(f"[DiscoveryAgent] LLM scoring failed: {e}")
            # Minimal fallback — return empty list rather than fake data
            return []
