"""
Scraper factory — returns the best available scraper.

Priority:
  1. Firecrawl  — if FIRECRAWL_API_KEY is set (JS-aware, bot-bypass, clean markdown)
  2. Simple     — httpx + BeautifulSoup fallback (static HTML only)
"""
import logging

from app.config import settings
from app.scraping.base import BaseScraper

logger = logging.getLogger(__name__)


def get_scraper(scraper_type: str | None = None) -> BaseScraper:
    """
    Return the appropriate scraper.

    If scraper_type is None, auto-selects based on config:
      - "firecrawl" if FIRECRAWL_API_KEY is set
      - "simple"    otherwise

    Explicit override via scraper_type:
      "firecrawl"  — Firecrawl managed scraping (JS, bot-bypass)
      "simple"     — httpx + BeautifulSoup (static HTML only)
    """
    resolved = scraper_type or _auto_detect()

    if resolved == "firecrawl":
        if not settings.firecrawl_api_key:
            logger.warning("Firecrawl selected but FIRECRAWL_API_KEY is not set — falling back to simple scraper")
            return _simple()
        try:
            from app.scraping.firecrawl_scraper import FirecrawlScraper
            logger.info("Using FirecrawlScraper (JS-aware, bot-bypass)")
            return FirecrawlScraper(api_key=settings.firecrawl_api_key)
        except ImportError as e:
            logger.warning(f"Firecrawl not importable ({e}) — falling back to simple scraper")
            return _simple()

    return _simple()


def _auto_detect() -> str:
    """Pick the best scraper based on available config."""
    if settings.firecrawl_api_key:
        return "firecrawl"
    return "simple"


def _simple() -> BaseScraper:
    from app.scraping.simple_scraper import SimpleHTTPScraper
    logger.info("Using SimpleHTTPScraper (static HTML only)")
    return SimpleHTTPScraper()
