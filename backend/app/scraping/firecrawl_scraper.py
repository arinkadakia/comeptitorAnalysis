"""
FirecrawlScraper — uses Firecrawl v4 API for JS-aware, bot-bypass web scraping.

Advantages over SimpleHTTPScraper:
  ✓ Renders JavaScript (React, Next.js, Vue SPAs)
  ✓ Bypasses Cloudflare and bot protection
  ✓ Returns clean Markdown — far better LLM input than raw HTML
  ✓ Bulk crawl in one API call via crawl_url()
  ✓ URL discovery via map_url()

Uses V1FirecrawlApp (firecrawl-py v4+).
"""
import asyncio
import logging
from typing import Optional

from app.scraping.base import BaseScraper, ScrapeResult

logger = logging.getLogger(__name__)


class FirecrawlScraper(BaseScraper):
    """
    Scraper backed by the Firecrawl v4 API (V1FirecrawlApp).

    Use crawl_site() for multi-page jobs (one API call per site).
    Use scrape() for single-page requests.
    """

    def __init__(self, api_key: str):
        from firecrawl import V1FirecrawlApp
        self._app = V1FirecrawlApp(api_key=api_key)
        logger.info("[FirecrawlScraper] Initialized with V1FirecrawlApp")

    # ── Single page ────────────────────────────────────────────────────────────

    async def scrape(self, url: str) -> ScrapeResult:
        """Scrape a single URL — returns clean Markdown + metadata."""
        try:
            response = await asyncio.to_thread(
                self._app.scrape_url,
                url,
                formats=["markdown", "links"],
                only_main_content=False,
            )
            return self._map_scrape_response(url, response)
        except Exception as e:
            logger.warning(f"[FirecrawlScraper] scrape failed for {url}: {e}")
            return ScrapeResult(url=url, error=str(e))

    def _map_scrape_response(self, url: str, response) -> ScrapeResult:
        """Convert a V1ScrapeResponse into our ScrapeResult."""
        markdown = response.markdown or ""
        metadata = response.metadata or {}
        links_raw = response.links or []

        # links is a list of strings in v4
        links = [lnk for lnk in links_raw if isinstance(lnk, str)]

        title = response.title or (metadata.get("title") if isinstance(metadata, dict) else None) or None
        word_count = len(markdown.split()) if markdown else 0

        return ScrapeResult(
            url=getattr(response, "url", None) or url,
            title=title,
            text_content=markdown,
            raw_html=response.html or None,
            word_count=word_count,
            links=links,
            metadata=metadata if isinstance(metadata, dict) else {},
            status_code=200,
        )

    # ── Multi-page crawl (most efficient — 1 API call for whole site) ──────────

    async def crawl_site(self, base_url: str, max_pages: int = 15) -> list[ScrapeResult]:
        """
        Crawl an entire site using Firecrawl's crawl endpoint.
        One API call returns all pages — much more efficient than page-by-page.
        Falls back to single homepage scrape if crawl fails.
        """
        try:
            results = await asyncio.to_thread(
                self._crawl_sync, base_url, max_pages
            )
            logger.info(f"[FirecrawlScraper] Crawled {len(results)} pages from {base_url}")
            return results
        except Exception as e:
            logger.warning(
                f"[FirecrawlScraper] Crawl failed for {base_url}: {e}. "
                "Falling back to single-page scrape."
            )
            result = await self.scrape(base_url)
            return [result] if result.success else []

    def _crawl_sync(self, base_url: str, max_pages: int) -> list[ScrapeResult]:
        from firecrawl.v1.client import V1ScrapeOptions

        response = self._app.crawl_url(
            base_url,
            limit=max_pages,
            scrape_options=V1ScrapeOptions(
                formats=["markdown", "links"],
                onlyMainContent=False,
            ),
            poll_interval=3,
        )

        results = []
        pages = response.data or []
        for page in pages:
            # page is a V1ScrapeResponse
            url = getattr(page, "url", None) or base_url
            sr = self._map_scrape_response(url, page)
            if sr.text_content:
                results.append(sr)

        return results

    async def scrape_many(self, urls: list[str]) -> list[ScrapeResult]:
        """Scrape multiple URLs concurrently."""
        tasks = [self.scrape(url) for url in urls]
        return await asyncio.gather(*tasks)

    # ── Page discovery ─────────────────────────────────────────────────────────

    async def discover_pages(self, base_url: str, max_pages: int = 15) -> list[str]:
        """
        Use Firecrawl's map endpoint to discover all URLs on a site.
        Falls back to [base_url] if map fails.
        """
        try:
            urls = await asyncio.to_thread(self._map_sync, base_url, max_pages)
            logger.info(f"[FirecrawlScraper] Mapped {len(urls)} URLs from {base_url}")
            return urls[:max_pages]
        except Exception as e:
            logger.warning(f"[FirecrawlScraper] Map failed for {base_url}: {e}")
            return [base_url]

    def _map_sync(self, base_url: str, max_pages: int) -> list[str]:
        response = self._app.map_url(base_url, limit=max_pages)
        return response.links or []
