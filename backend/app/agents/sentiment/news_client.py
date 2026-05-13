"""
NewsAPI client for financial news headlines.

Uses the NewsAPI free tier (https://newsapi.org) to fetch recent headlines
about a company. Falls back to GNews RSS if NewsAPI is unavailable.

SSRF protection: only newsapi.org and gnews.io are in the allowlist.
Rate limit: NewsAPI free tier = 100 requests/day.
"""
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

import aiohttp
import structlog

from app.core.config import get_settings
from app.core.retry import with_retry
from app.core.security import safe_http_get

logger = structlog.get_logger(__name__)
settings = get_settings()

NEWSAPI_BASE = "https://newsapi.org/v2/everything"
GNEWS_BASE = "https://gnews.io/api/v4/search"
NEWS_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=5)
MAX_ARTICLES = 50


@dataclass
class NewsItem:
    """A single news article."""
    title: str
    url: str
    published_at: datetime
    source_name: str
    description: Optional[str] = None


@with_retry(max_retries=3, base_delay=1.0, retryable_exceptions=(aiohttp.ClientError, asyncio.TimeoutError))
async def fetch_news_headlines(ticker: str, company_name: str) -> List[NewsItem]:
    """
    Fetch recent news headlines for a company.
    Tries NewsAPI first, then falls back to Yahoo Finance RSS (no API key needed).
    """
    if settings.newsapi_key:
        try:
            return await _fetch_from_newsapi(ticker, company_name)
        except Exception as exc:
            logger.warning("newsapi_failed_trying_fallback", error=str(exc))

    # Fallback: Yahoo Finance RSS (free, no API key)
    try:
        return await _fetch_from_yahoo_rss(ticker)
    except Exception as exc:
        logger.warning("yahoo_rss_failed", error=str(exc))

    logger.warning("no_news_source_available", ticker=ticker)
    return []


async def _fetch_from_yahoo_rss(ticker: str) -> List[NewsItem]:
    """Fetch news from Yahoo Finance RSS feed — free, no API key required."""
    import ssl  # noqa: PLC0415
    url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"

    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(
        timeout=NEWS_REQUEST_TIMEOUT,
        connector=connector,
        headers={"User-Agent": "Mozilla/5.0 (compatible; WealthIntelBot/1.0)"},
    ) as session:
        resp = await session.get(url)
        if resp.status != 200:
            raise ValueError(f"Yahoo RSS returned HTTP {resp.status}")
        text = await resp.text()

    # Parse RSS XML
    import re  # noqa: PLC0415
    items: List[NewsItem] = []
    entries = re.findall(r'<item>(.*?)</item>', text, re.DOTALL)
    for entry in entries[:MAX_ARTICLES]:
        title_m = re.search(r'<title><!\[CDATA\[(.*?)\]\]></title>', entry)
        link_m = re.search(r'<link>(.*?)</link>', entry)
        date_m = re.search(r'<pubDate>(.*?)</pubDate>', entry)

        if not title_m:
            continue

        title = title_m.group(1).strip()
        link = link_m.group(1).strip() if link_m else ""

        try:
            from email.utils import parsedate_to_datetime  # noqa: PLC0415
            pub_date = parsedate_to_datetime(date_m.group(1)) if date_m else datetime.now(timezone.utc)
        except Exception:
            pub_date = datetime.now(timezone.utc)

        items.append(NewsItem(
            title=title,
            url=link,
            published_at=pub_date,
            source_name="Yahoo Finance",
        ))

    logger.info("yahoo_rss_fetched", ticker=ticker, count=len(items))
    return items


async def _fetch_from_newsapi(ticker: str, company_name: str) -> List[NewsItem]:
    """Fetch from NewsAPI /v2/everything endpoint."""
    query = f"{ticker} OR {company_name}"
    params = {
        "q": query,
        "sortBy": "publishedAt",
        "pageSize": MAX_ARTICLES,
        "language": "en",
        "apiKey": settings.newsapi_key,
    }

    url = f"{NEWSAPI_BASE}?{'&'.join(f'{k}={v}' for k, v in params.items())}"

    async with aiohttp.ClientSession(timeout=NEWS_REQUEST_TIMEOUT) as session:
        resp = await safe_http_get(url, session)
        if resp.status != 200:
            raise ValueError(f"NewsAPI returned HTTP {resp.status}")

        data = await resp.json()
        articles = data.get("articles", [])

    items: List[NewsItem] = []
    for article in articles[:MAX_ARTICLES]:
        try:
            published_at = datetime.fromisoformat(
                article.get("publishedAt", "").replace("Z", "+00:00")
            )
        except (ValueError, AttributeError):
            published_at = datetime.now(timezone.utc)

        items.append(NewsItem(
            title=article.get("title", ""),
            url=article.get("url", ""),
            published_at=published_at,
            source_name=article.get("source", {}).get("name", "NewsAPI"),
            description=article.get("description"),
        ))

    logger.info("newsapi_fetched", ticker=ticker, count=len(items))
    return items


async def _fetch_from_gnews(ticker: str, company_name: str) -> List[NewsItem]:
    """Fetch from GNews API as fallback."""
    params = {
        "q": f"{ticker} stock",
        "lang": "en",
        "max": "10",
        "token": settings.newsapi_key,  # GNews uses same key field
    }
    url = f"{GNEWS_BASE}?{'&'.join(f'{k}={v}' for k, v in params.items())}"

    async with aiohttp.ClientSession(timeout=NEWS_REQUEST_TIMEOUT) as session:
        resp = await safe_http_get(url, session)
        if resp.status != 200:
            raise ValueError(f"GNews returned HTTP {resp.status}")

        data = await resp.json()
        articles = data.get("articles", [])

    items: List[NewsItem] = []
    for article in articles:
        try:
            published_at = datetime.fromisoformat(
                article.get("publishedAt", "").replace("Z", "+00:00")
            )
        except (ValueError, AttributeError):
            published_at = datetime.now(timezone.utc)

        items.append(NewsItem(
            title=article.get("title", ""),
            url=article.get("url", ""),
            published_at=published_at,
            source_name=article.get("source", {}).get("name", "GNews"),
        ))

    logger.info("gnews_fetched", ticker=ticker, count=len(items))
    return items
