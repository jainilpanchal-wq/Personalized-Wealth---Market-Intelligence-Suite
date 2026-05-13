"""
Trending topics extraction for sentiment analysis.
"""

from typing import List
import structlog

from app.core.llm_router import LLMRouter
from app.agents.sentiment.news_client import NewsItem
from app.agents.sentiment.reddit_client import RedditPost

logger = structlog.get_logger(__name__)


async def extract_trending_topics(
    headlines: List[NewsItem],
    posts: List[RedditPost],
    ticker: str,
    llm_router: LLMRouter,
) -> List[str]:
    """
    Extract top 5 trending topics from news headlines and Reddit posts.
    
    Args:
        headlines: List of news items
        posts: List of Reddit posts
        ticker: Stock ticker symbol
        llm_router: LLM router instance
        
    Returns:
        List of at most 5 trending topic strings
    """
    try:
        # Prepare data for LLM
        news_titles = [item.title for item in headlines[:20]]  # Limit to 20 most recent
        reddit_titles = [post.title for post in posts[:20]]  # Limit to 20 most recent
        
        # Build user message with structured data
        user_message = {
            "ticker": ticker,
            "news_headlines": news_titles,
            "reddit_posts": reddit_titles,
            "task": "Extract the top 5 trending topics or themes related to this company. Return only a JSON array of strings.",
        }
        
        system_prompt = """You are a financial analyst identifying trending topics.
Analyze the provided headlines and posts to identify the top 5 most frequently mentioned themes or topics.
Return ONLY a JSON array of strings, for example: ["earnings report", "product launch", "regulatory concerns", "market expansion", "leadership change"]
Each topic should be 2-5 words maximum."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": str(user_message)},
        ]
        
        # Call LLM with 10-second timeout
        response = await llm_router.complete(
            model_task="extraction",
            messages=messages,
        )
        
        # Parse JSON response
        import json
        topics = json.loads(response)
        
        # Validate and limit to 5 topics
        if not isinstance(topics, list):
            logger.warning("LLM returned non-list for topics", response=response)
            return []
        
        # Filter to strings only and limit to 5
        valid_topics = [str(t) for t in topics if isinstance(t, str)][:5]
        
        logger.info(
            "Extracted trending topics",
            ticker=ticker,
            topic_count=len(valid_topics),
            topics=valid_topics,
        )
        
        return valid_topics
        
    except json.JSONDecodeError as e:
        logger.warning("Failed to parse LLM topics response", error=str(e))
        return []
    except Exception as e:
        logger.error("Error extracting trending topics", error=str(e), ticker=ticker)
        return []
