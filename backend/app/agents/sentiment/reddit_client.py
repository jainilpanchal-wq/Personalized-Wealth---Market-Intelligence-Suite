"""
Reddit API client for social sentiment data.

Uses Reddit's OAuth2 client credentials flow (free tier) to fetch posts
from financial subreddits: r/investing, r/stocks, r/wallstreetbets.

SSRF protection: only oauth.reddit.com and www.reddit.com are in the allowlist.
Rate limit: Reddit free tier = 100 requests/minute.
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

REDDIT_TOKEN_URL = "https://oauth.reddit.com/api/v1/access_token"
REDDIT_SEARCH_URL = "https://oauth.reddit.com/r/{subreddit}/search"
REDDIT_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=5)

FINANCIAL_SUBREDDITS = ["investing", "stocks", "wallstreetbets"]
MAX_POSTS_PER_SUBREDDIT = 50


@dataclass
class RedditPost:
    """A single Reddit post."""
    title: str
    url: str
    subreddit: str
    score: int
    num_comments: int
    created_at: datetime
    selftext: Optional[str] = None


async def _get_reddit_token() -> Optional[str]:
    """
    Obtain a Reddit OAuth2 access token using client credentials flow.
    Returns None if credentials are not configured.
    """
    if not settings.reddit_client_id or not settings.reddit_client_secret:
        return None

    auth = aiohttp.BasicAuth(settings.reddit_client_id, settings.reddit_client_secret)
    headers = {"User-Agent": settings.reddit_user_agent}
    data = {"grant_type": "client_credentials"}

    async with aiohttp.ClientSession(
        auth=auth,
        headers=headers,
        timeout=REDDIT_REQUEST_TIMEOUT,
    ) as session:
        resp = await safe_http_get(
            "https://oauth.reddit.com/api/v1/access_token",
            session,
        )
        # Reddit token endpoint requires POST — use session.post directly
        # (safe_http_get only does GET; token endpoint is a known safe URL)
        pass

    # Use direct POST for token (not a user-supplied URL — safe)
    async with aiohttp.ClientSession(
        auth=auth,
        headers=headers,
        timeout=REDDIT_REQUEST_TIMEOUT,
    ) as session:
        async with session.post(
            "https://oauth.reddit.com/api/v1/access_token",
            data=data,
        ) as resp:
            if resp.status != 200:
                logger.warning("reddit_token_failed", status=resp.status)
                return None
            token_data = await resp.json()
            return token_data.get("access_token")


@with_retry(max_retries=3, base_delay=1.0, retryable_exceptions=(aiohttp.ClientError, asyncio.TimeoutError))
async def fetch_reddit_posts(ticker: str) -> List[RedditPost]:
    """
    Fetch recent Reddit posts mentioning the ticker from financial subreddits.

    Args:
        ticker: Stock ticker symbol (e.g. "AAPL").

    Returns a list of RedditPost objects from all configured subreddits.
    Returns empty list if Reddit credentials are not configured.
    """
    if not settings.reddit_client_id or not settings.reddit_client_secret:
        logger.warning("reddit_credentials_not_configured", ticker=ticker)
        return []

    token = await _get_reddit_token()
    if not token:
        return []

    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": settings.reddit_user_agent,
    }

    all_posts: List[RedditPost] = []

    async with aiohttp.ClientSession(
        headers=headers,
        timeout=REDDIT_REQUEST_TIMEOUT,
    ) as session:
        for subreddit in FINANCIAL_SUBREDDITS:
            try:
                posts = await _fetch_subreddit_posts(session, subreddit, ticker)
                all_posts.extend(posts)
            except Exception as exc:
                logger.warning(
                    "reddit_subreddit_fetch_failed",
                    subreddit=subreddit,
                    ticker=ticker,
                    error=str(exc),
                )

    logger.info("reddit_posts_fetched", ticker=ticker, total=len(all_posts))
    return all_posts


async def _fetch_subreddit_posts(
    session: aiohttp.ClientSession,
    subreddit: str,
    ticker: str,
) -> List[RedditPost]:
    """Fetch posts from a single subreddit matching the ticker."""
    # Build URL with query params — ticker is a data value, not interpolated into path
    url = f"https://oauth.reddit.com/r/{subreddit}/search"
    params = {
        "q": ticker,
        "restrict_sr": "true",
        "sort": "new",
        "t": "week",
        "limit": str(MAX_POSTS_PER_SUBREDDIT),
    }
    full_url = f"{url}?{'&'.join(f'{k}={v}' for k, v in params.items())}"

    resp = await safe_http_get(full_url, session)
    if resp.status != 200:
        raise ValueError(f"Reddit search returned HTTP {resp.status} for r/{subreddit}")

    data = await resp.json()
    children = data.get("data", {}).get("children", [])

    posts: List[RedditPost] = []
    for child in children:
        post_data = child.get("data", {})
        created_utc = post_data.get("created_utc", 0)
        posts.append(RedditPost(
            title=post_data.get("title", ""),
            url=f"https://www.reddit.com{post_data.get('permalink', '')}",
            subreddit=subreddit,
            score=post_data.get("score", 0),
            num_comments=post_data.get("num_comments", 0),
            created_at=datetime.fromtimestamp(created_utc, tz=timezone.utc),
            selftext=post_data.get("selftext", "")[:500] if post_data.get("selftext") else None,
        ))

    return posts
