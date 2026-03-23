"""
SimpleHTTPScraper — lightweight scraper using httpx + BeautifulSoup.

Capabilities:
  ✓ Static HTML pages
  ✓ Meta tags, title, links
  ✓ Clean text extraction
  ✗ JavaScript-rendered content (use PlaywrightScraper for that)
  ✗ Login-gated pages

Good enough for: public marketing sites, landing pages, pricing pages.
"""
import asyncio
import logging
import random
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.scraping.base import BaseScraper, ScrapeResult

logger = logging.getLogger(__name__)

# Rotate through a few realistic user-agent strings
USER_AGENTS = [
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.3.1 Safari/605.1.15"
    ),
]

BASE_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Cache-Control": "max-age=0",
}

SKIP_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico",
    ".css", ".js", ".woff", ".woff2", ".ttf", ".mp4", ".zip",
}


class SimpleHTTPScraper(BaseScraper):
    """
    Fast scraper for static sites with browser-like headers and retry logic.
    Uses async httpx for HTTP and BeautifulSoup for parsing.
    """

    def __init__(self, timeout: int = 30, max_content_length: int = 5_000_000):
        self.timeout = timeout
        self.max_content_length = max_content_length

    def _build_headers(self) -> dict:
        return {**BASE_HEADERS, "User-Agent": random.choice(USER_AGENTS)}

    async def scrape(self, url: str) -> ScrapeResult:
        last_error: str | None = None
        for attempt in range(3):
            try:
                if attempt > 0:
                    await asyncio.sleep(1.5 * attempt)  # brief backoff on retry

                async with httpx.AsyncClient(
                    headers=self._build_headers(),
                    follow_redirects=True,
                    timeout=self.timeout,
                ) as client:
                    response = await client.get(url)
                    response.raise_for_status()
                    return self._parse(url, response.text, response.status_code)

            except httpx.HTTPStatusError as e:
                code = e.response.status_code
                logger.warning(f"HTTP {code} scraping {url} (attempt {attempt+1})")
                last_error = str(e)
                if code in (403, 404, 410, 451):
                    break  # no point retrying blocked/missing pages
            except httpx.RequestError as e:
                logger.warning(f"Request error scraping {url} (attempt {attempt+1}): {e}")
                last_error = str(e)
            except Exception as e:
                logger.error(f"Unexpected error scraping {url}: {e}")
                last_error = str(e)
                break

        return ScrapeResult(url=url, error=last_error)

    def _parse(self, url: str, html: str, status_code: int) -> ScrapeResult:
        """Parse raw HTML into a ScrapeResult."""
        soup = BeautifulSoup(html, "lxml")

        # ── Title ──────────────────────────────────────────────────────────────
        title = None
        if soup.title:
            title = soup.title.get_text(strip=True)

        # ── Clean text ─────────────────────────────────────────────────────────
        for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
            tag.decompose()

        text_content = soup.get_text(separator="\n", strip=True)
        lines = [line for line in text_content.splitlines() if line.strip()]
        text_content = "\n".join(lines)
        word_count = len(text_content.split())

        # ── Links ──────────────────────────────────────────────────────────────
        links = []
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            absolute = urljoin(url, href)
            parsed = urlparse(absolute)
            if parsed.scheme not in ("http", "https"):
                continue
            if any(parsed.path.lower().endswith(ext) for ext in SKIP_EXTENSIONS):
                continue
            links.append(absolute)

        seen: set[str] = set()
        unique_links = []
        for link in links:
            if link not in seen:
                seen.add(link)
                unique_links.append(link)

        # ── Metadata ───────────────────────────────────────────────────────────
        metadata: dict = {}
        og_tags = {}
        for tag in soup.find_all("meta", property=lambda p: p and p.startswith("og:")):
            og_tags[tag.get("property", "")] = tag.get("content", "")
        if og_tags:
            metadata["og"] = og_tags

        desc_tag = soup.find("meta", attrs={"name": "description"})
        if desc_tag:
            metadata["description"] = desc_tag.get("content", "")

        json_ld_tags = soup.find_all("script", type="application/ld+json")
        if json_ld_tags:
            import json
            ld_data = []
            for tag in json_ld_tags:
                try:
                    ld_data.append(json.loads(tag.string or "{}"))
                except json.JSONDecodeError:
                    pass
            if ld_data:
                metadata["json_ld"] = ld_data

        return ScrapeResult(
            url=url,
            title=title,
            raw_html=html[:self.max_content_length],
            text_content=text_content,
            word_count=word_count,
            links=unique_links,
            metadata=metadata,
            status_code=status_code,
        )

    async def scrape_many(self, urls: list[str]) -> list[ScrapeResult]:
        """Concurrent scraping with asyncio."""
        tasks = [self.scrape(url) for url in urls]
        return await asyncio.gather(*tasks)
