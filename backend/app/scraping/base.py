"""
Abstract scraper interface.

All scraper implementations must subclass BaseScraper and implement `scrape()`.
This allows swapping between httpx+BeautifulSoup, Playwright, Firecrawl, etc.
without changing any agent or service code.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ScrapeResult:
    """
    Normalized output from any scraper implementation.
    All fields are optional — a scraper should populate what it can.
    """
    url: str
    title: Optional[str] = None
    raw_html: Optional[str] = None
    text_content: Optional[str] = None
    word_count: Optional[int] = None
    links: list[str] = field(default_factory=list)
    # Structured data extracted from the page (e.g., JSON-LD, og: tags)
    metadata: dict = field(default_factory=dict)
    # HTTP status code, None if the request failed
    status_code: Optional[int] = None
    error: Optional[str] = None

    @property
    def success(self) -> bool:
        return self.error is None and self.status_code is not None and self.status_code < 400


class BaseScraper(ABC):
    """
    Abstract interface for web scrapers.

    Concrete implementations:
      - SimpleHTTPScraper   (httpx + BeautifulSoup, synchronous, no JS)
      - PlaywrightScraper   (TODO: full browser, handles JS-heavy sites)
      - FirecrawlScraper    (TODO: managed crawling service)
    """

    @abstractmethod
    async def scrape(self, url: str) -> ScrapeResult:
        """Scrape a single URL and return a normalized ScrapeResult."""
        ...

    async def scrape_many(self, urls: list[str]) -> list[ScrapeResult]:
        """
        Scrape multiple URLs sequentially.
        Override in subclasses for concurrent scraping.
        """
        results = []
        for url in urls:
            result = await self.scrape(url)
            results.append(result)
        return results

    async def discover_pages(self, base_url: str, max_pages: int = 20) -> list[str]:
        """
        Discover internal page URLs from a base URL.
        Default implementation: scrape homepage and extract internal links.
        Override for deeper crawling strategies.
        """
        result = await self.scrape(base_url)
        if not result.success:
            return [base_url]

        from urllib.parse import urlparse
        base_domain = urlparse(base_url).netloc
        internal_links = [
            link for link in result.links
            if urlparse(link).netloc == base_domain or not urlparse(link).netloc
        ]
        return [base_url] + internal_links[:max_pages - 1]
