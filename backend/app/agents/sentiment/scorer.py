"""
LLM-powered sentiment scoring for news and Reddit data.

Security: ticker is passed as a structured JSON field in the user message.
It is NEVER string-interpolated into the system prompt template.

Scores are clamped to [-1.0, 1.0] regardless of LLM output to satisfy
the score range invariant (Property 3, Requirement 5.3).
"""
import asyncio
import json
from typing import List

import structlog

from app.agents.sentiment.news_client import NewsItem
from app.agents.sentiment.reddit_client import RedditPost

logger = structlog.get_logger(__name__)

_NEWS_SYSTEM_PROMPT = """You are a financial sentiment analyst.
Analyze the provided news headlines about a stock and return a JSON object with:
  "sentiment_score": float between -1.0 (very bearish) and 1.0 (very bullish)
  "key_themes": list of up to 5 key themes or topics mentioned

Only use the provided headlines. Return valid JSON only, no explanation."""

_REDDIT_SYSTEM_PROMPT = """You are a financial sentiment analyst.
Analyze the provided Reddit post titles about a stock and return a JSON object with:
  "sentiment_score": float between -1.0 (very bearish) and 1.0 (very bullish)
  "key_themes": list of up to 5 key themes or topics mentioned

Only use the provided post titles. Return valid JSON only, no explanation."""


async def score_news_sentiment(headlines: List[NewsItem], ticker: str) -> float:
    """
    Score the sentiment of news headlines using the LLM.

    Args:
        headlines: List of NewsItem objects.
        ticker:    Stock ticker (passed as structured data, not interpolated).

    Returns a sentiment score in [-1.0, 1.0].
    Returns 0.0 if no headlines or LLM fails.
    """
    if not headlines:
        return 0.0

    try:
        from app.core.llm_router import LLMRouter  # noqa: PLC0415
        router = LLMRouter()

        # Build structured context — ticker is a data field, not in the prompt template
        headline_list = [
            {"title": h.title, "source": h.source_name}
            for h in headlines[:30]  # Cap at 30 to stay within context window
        ]
        context = {"ticker": ticker, "headlines": headline_list}

        messages = [
            {"role": "system", "content": _NEWS_SYSTEM_PROMPT},
            {"role": "user", "content": f"Analyze sentiment for: {json.dumps(context)}"},
        ]

        response = await asyncio.wait_for(
            router.complete("sentiment", messages, max_tokens=256),
            timeout=10.0,
        )

        score = _parse_sentiment_score(response)
        logger.debug("news_sentiment_scored", ticker=ticker, score=score, headlines=len(headlines))
        return score

    except Exception as exc:
        logger.warning("news_sentiment_scoring_failed", ticker=ticker, error=str(exc))
        return 0.0


async def score_reddit_sentiment(posts: List[RedditPost], ticker: str) -> float:
    """
    Score the sentiment of Reddit posts using the LLM.

    Args:
        posts:  List of RedditPost objects.
        ticker: Stock ticker (passed as structured data, not interpolated).

    Returns a sentiment score in [-1.0, 1.0].
    Returns 0.0 if no posts or LLM fails.
    """
    if not posts:
        return 0.0

    try:
        from app.core.llm_router import LLMRouter  # noqa: PLC0415
        router = LLMRouter()

        post_list = [
            {"title": p.title, "subreddit": p.subreddit, "score": p.score}
            for p in posts[:30]
        ]
        context = {"ticker": ticker, "posts": post_list}

        messages = [
            {"role": "system", "content": _REDDIT_SYSTEM_PROMPT},
            {"role": "user", "content": f"Analyze sentiment for: {json.dumps(context)}"},
        ]

        response = await asyncio.wait_for(
            router.complete("sentiment", messages, max_tokens=256),
            timeout=10.0,
        )

        score = _parse_sentiment_score(response)
        logger.debug("reddit_sentiment_scored", ticker=ticker, score=score, posts=len(posts))
        return score

    except Exception as exc:
        logger.warning("reddit_sentiment_scoring_failed", ticker=ticker, error=str(exc))
        return 0.0


def _parse_sentiment_score(response: str) -> float:
    """
    Parse the LLM JSON response and extract the sentiment_score.
    Clamps the result to [-1.0, 1.0] regardless of LLM output.
    """
    try:
        # Strip markdown code fences if present
        clean = response.strip()
        if clean.startswith("```"):
            parts = clean.split("```")
            clean = parts[1] if len(parts) > 1 else clean
            if clean.startswith("json"):
                clean = clean[4:]

        data = json.loads(clean)
        score = float(data.get("sentiment_score", 0.0))
        # Clamp to [-1.0, 1.0] — satisfies Property 3
        return max(-1.0, min(1.0, score))

    except (json.JSONDecodeError, ValueError, TypeError):
        logger.warning("sentiment_score_parse_failed", response_preview=response[:100])
        return 0.0
