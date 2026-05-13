"""
Sentiment Analyst Agent (Agent B) implementation.
"""

from typing import List
from datetime import datetime
import hashlib
import structlog

from app.agents.schemas import (
    AgentInput,
    SentimentOutput,
    AgentError,
    Citation,
)
from app.agents.sentiment.news_client import fetch_news_headlines, NewsItem
from app.agents.sentiment.reddit_client import fetch_reddit_posts, RedditPost
from app.agents.sentiment.scorer import score_news_sentiment, score_reddit_sentiment
from app.agents.sentiment.aggregator import aggregate_sentiment
from app.agents.sentiment.topics import extract_trending_topics
from app.core.llm_router import LLMRouter

logger = structlog.get_logger(__name__)


def build_sentiment_citations(
    news_items: List[NewsItem],
    reddit_posts: List[RedditPost],
    session_id: str,
) -> List[Citation]:
    """
    Build citations for all sentiment data sources.
    
    Args:
        news_items: List of news items
        reddit_posts: List of Reddit posts
        session_id: Analysis session ID
        
    Returns:
        List of Citation objects
    """
    citations = []
    retrieval_timestamp = datetime.utcnow()
    
    # Create citations for news items
    for item in news_items:
        content_hash = hashlib.sha256(item.title.encode()).hexdigest()
        citation = Citation(
            session_id=session_id,
            agent_name="Sentiment_Analyst",
            source_type="news_article",
            source_identifier=item.url,
            url=item.url,
            claim_text=item.title,
            content_hash=content_hash,
            retrieval_timestamp=retrieval_timestamp,
        )
        citations.append(citation)
    
    # Create citations for Reddit posts
    for post in reddit_posts:
        content_hash = hashlib.sha256(post.title.encode()).hexdigest()
        citation = Citation(
            session_id=session_id,
            agent_name="Sentiment_Analyst",
            source_type="reddit_post",
            source_identifier=post.url,
            url=post.url,
            claim_text=post.title,
            content_hash=content_hash,
            retrieval_timestamp=retrieval_timestamp,
        )
        citations.append(citation)
    
    return citations


async def run_sentiment_analyst(input_data: AgentInput) -> SentimentOutput:
    """
    Run the Sentiment Analyst Agent.
    
    Fetches news and Reddit data, scores sentiment, aggregates results,
    and returns structured sentiment analysis output.
    
    Args:
        input_data: Agent input with session_id, ticker, company_name
        
    Returns:
        SentimentOutput with scores, classification, confidence, and citations
    """
    started_at = datetime.utcnow()
    logger.info(
        "Starting Sentiment Analyst",
        session_id=input_data.session_id,
        ticker=input_data.ticker,
    )
    
    try:
        # Fetch data from both sources in parallel
        import asyncio
        news_items, reddit_posts = await asyncio.gather(
            fetch_news_headlines(input_data.ticker, input_data.company_name),
            fetch_reddit_posts(input_data.ticker),
            return_exceptions=True,
        )
        
        # Handle fetch failures
        if isinstance(news_items, Exception):
            logger.warning("News fetch failed", error=str(news_items))
            news_items = []
        if isinstance(reddit_posts, Exception):
            logger.warning("Reddit fetch failed", error=str(reddit_posts))
            reddit_posts = []
        
        # Check if we have any data
        total_data_points = len(news_items) + len(reddit_posts)
        if total_data_points == 0:
            logger.warning("No sentiment data available", ticker=input_data.ticker)
            return SentimentOutput(
                agent_id="Sentiment_Analyst",
                session_id=input_data.session_id,
                status="completed",
                started_at=started_at,
                completed_at=datetime.utcnow(),
                news_sentiment_score=0.0,
                reddit_sentiment_score=0.0,
                aggregated_sentiment_score=0.0,
                sentiment_classification="Neutral",
                confidence_score=0.0,
                trending_topics=[],
                data_points_analyzed=0,
                citations=[],
                error=AgentError(
                    error_code="NO_DATA",
                    error_message="No sentiment data available for this ticker",
                    retry_count=0,
                    last_attempt_at=datetime.utcnow(),
                ),
            )
        
        # Score sentiment for each source
        news_score = await score_news_sentiment(news_items, input_data.ticker)
        reddit_score = await score_reddit_sentiment(reddit_posts, input_data.ticker)
        
        # Calculate oldest item age
        oldest_age_hours = 24.0  # Default
        if news_items or reddit_posts:
            all_timestamps = []
            if news_items:
                all_timestamps.extend([item.published_at for item in news_items])
            if reddit_posts:
                all_timestamps.extend([post.created_at for post in reddit_posts])
            
            oldest_timestamp = min(all_timestamps)
            age_delta = datetime.utcnow() - oldest_timestamp
            oldest_age_hours = age_delta.total_seconds() / 3600.0
        
        # Aggregate sentiment
        aggregation = aggregate_sentiment(
            news_score=news_score,
            reddit_score=reddit_score,
            data_points=total_data_points,
            oldest_item_age_hours=oldest_age_hours,
        )
        
        # Extract trending topics
        trending_topics = await extract_trending_topics(
            headlines=news_items,
            posts=reddit_posts,
            ticker=input_data.ticker,
            llm_router=llm_router,
        )
        
        # Build citations
        citations = build_sentiment_citations(
            news_items=news_items,
            reddit_posts=reddit_posts,
            session_id=input_data.session_id,
        )
        
        completed_at = datetime.utcnow()
        
        logger.info(
            "Sentiment Analyst completed",
            session_id=input_data.session_id,
            ticker=input_data.ticker,
            classification=aggregation.classification,
            confidence=aggregation.confidence_score,
            duration_seconds=(completed_at - started_at).total_seconds(),
        )
        
        return SentimentOutput(
            agent_id="Sentiment_Analyst",
            session_id=input_data.session_id,
            status="completed",
            started_at=started_at,
            completed_at=completed_at,
            news_sentiment_score=news_score,
            reddit_sentiment_score=reddit_score,
            aggregated_sentiment_score=aggregation.aggregated_score,
            sentiment_classification=aggregation.classification,
            confidence_score=aggregation.confidence_score,
            trending_topics=trending_topics,
            data_points_analyzed=total_data_points,
            citations=citations,
            error=None,
        )
        
    except Exception as e:
        logger.error(
            "Sentiment Analyst failed",
            session_id=input_data.session_id,
            ticker=input_data.ticker,
            error=str(e),
        )
        return SentimentOutput(
            agent_id="Sentiment_Analyst",
            session_id=input_data.session_id,
            status="failed",
            started_at=started_at,
            completed_at=datetime.utcnow(),
            news_sentiment_score=0.0,
            reddit_sentiment_score=0.0,
            aggregated_sentiment_score=0.0,
            sentiment_classification="Neutral",
            confidence_score=0.0,
            trending_topics=[],
            data_points_analyzed=0,
            citations=[],
            error=AgentError(
                error_code="AGENT_ERROR",
                error_message=str(e),
                retry_count=0,
                last_attempt_at=datetime.utcnow(),
            ),
        )
