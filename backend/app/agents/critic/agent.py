"""
Critic Agent (Agent D) implementation.
"""

from typing import Optional
from datetime import datetime
import json
import structlog

from app.agents.schemas import (
    AgentInput,
    CriticOutput,
    SentimentOutput,
    TechnicalOutput,
    ContradictionDetails,
    AgentError,
)
from app.agents.critic.detector import (
    detect_contradiction,
    identify_revision_target,
    build_contradiction_explanation,
)
from app.core.llm_router import LLMRouter

logger = structlog.get_logger(__name__)


async def generate_llm_explanation(
    sentiment: SentimentOutput,
    technical: TechnicalOutput,
    contradiction_text: str,
    llm_router: LLMRouter,
) -> str:
    """
    Generate LLM-based explanation of the contradiction.
    
    Args:
        sentiment: Sentiment analysis output
        technical: Technical analysis output
        contradiction_text: Human-readable contradiction description
        llm_router: LLM router instance
        
    Returns:
        LLM-generated explanation and interpretation
    """
    system_prompt = """You are a financial analyst reviewing contradictions between sentiment and technical analysis.

Your task is to:
1. Explain why the contradiction exists
2. Provide possible reasons for the divergence
3. Suggest which signal might be more reliable in this context
4. Recommend how an investor should interpret this mixed signal

Be concise and practical. Focus on actionable insights."""

    user_message = {
        "contradiction": contradiction_text,
        "sentiment_details": {
            "classification": sentiment.sentiment_classification,
            "confidence": sentiment.confidence_score,
            "data_points": sentiment.data_points_analyzed,
            "trending_topics": sentiment.trending_topics,
        },
        "technical_details": {
            "rsi_classification": technical.rsi_classification,
            "signals": [s.signal_type for s in technical.signals],
        },
    }
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_message)},
    ]
    
    try:
        response = await llm_router.complete(
            model_task="contradiction",
            messages=messages,
            timeout=10.0,
        )
        return response
    except Exception as e:
        logger.warning("LLM explanation generation failed", error=str(e))
        return contradiction_text  # Fallback to basic explanation


async def run_critic(
    sentiment: Optional[SentimentOutput],
    technical: Optional[TechnicalOutput],
    session_id: str,
    llm_router: LLMRouter,
) -> CriticOutput:
    """
    Run the Critic Agent.
    
    Analyzes outputs from Sentiment and Technical agents to detect
    contradictions and generate explanations.
    
    Args:
        sentiment: Sentiment analysis output (or None if failed)
        technical: Technical analysis output (or None if failed)
        session_id: Analysis session ID
        llm_router: LLM router instance
        
    Returns:
        CriticOutput with contradiction analysis
    """
    started_at = datetime.utcnow()
    logger.info("Starting Critic Agent", session_id=session_id)
    
    try:
        # Check if we have both inputs
        if sentiment is None or technical is None:
            logger.warning(
                "Cannot run critic without both sentiment and technical outputs",
                has_sentiment=sentiment is not None,
                has_technical=technical is not None,
            )
            return CriticOutput(
                agent_id="Critic",
                session_id=session_id,
                status="completed",
                started_at=started_at,
                completed_at=datetime.utcnow(),
                contradiction_detected=False,
                contradiction_details=None,
                revision_iterations=0,
                final_interpretation="Insufficient data for contradiction analysis",
                validation_status="consistent",
                citations=[],
                error=None,
            )
        
        # Detect contradiction
        has_contradiction = detect_contradiction(sentiment, technical)
        
        if not has_contradiction:
            logger.info("No contradiction detected", session_id=session_id)
            return CriticOutput(
                agent_id="Critic",
                session_id=session_id,
                status="completed",
                started_at=started_at,
                completed_at=datetime.utcnow(),
                contradiction_detected=False,
                contradiction_details=None,
                revision_iterations=0,
                final_interpretation="Sentiment and technical analysis are consistent",
                validation_status="consistent",
                citations=[],
                error=None,
            )
        
        # Build contradiction explanation
        contradiction_text = build_contradiction_explanation(sentiment, technical)
        
        # Identify revision target
        revision_target = identify_revision_target(sentiment, technical)
        
        # Generate LLM explanation
        llm_explanation = await generate_llm_explanation(
            sentiment=sentiment,
            technical=technical,
            contradiction_text=contradiction_text,
            llm_router=llm_router,
        )
        
        # Build contradiction details
        contradiction_details = ContradictionDetails(
            sentiment_signal=f"{sentiment.sentiment_classification} (score: {sentiment.aggregated_sentiment_score:.2f})",
            technical_signal=f"RSI {sentiment.sentiment_classification}, signals: {[s.signal_type for s in technical.signals]}",
            divergence_description=contradiction_text,
            conflicting_data_points=[
                f"Sentiment: {sentiment.sentiment_classification}",
                f"RSI: {technical.rsi_classification}",
            ],
            interpretive_note=llm_explanation,
            revision_target=revision_target,
        )
        
        completed_at = datetime.utcnow()
        
        logger.info(
            "Critic Agent completed",
            session_id=session_id,
            contradiction_detected=True,
            revision_target=revision_target,
            duration_seconds=(completed_at - started_at).total_seconds(),
        )
        
        return CriticOutput(
            agent_id="Critic",
            session_id=session_id,
            status="completed",
            started_at=started_at,
            completed_at=completed_at,
            contradiction_detected=True,
            contradiction_details=contradiction_details,
            revision_iterations=0,  # Will be incremented by orchestrator
            final_interpretation=llm_explanation,
            validation_status="contradictory_resolved",
            citations=[],
            error=None,
        )
        
    except Exception as e:
        logger.error(
            "Critic Agent failed",
            session_id=session_id,
            error=str(e),
        )
        return CriticOutput(
            agent_id="Critic",
            session_id=session_id,
            status="failed",
            started_at=started_at,
            completed_at=datetime.utcnow(),
            contradiction_detected=False,
            contradiction_details=None,
            revision_iterations=0,
            final_interpretation="",
            validation_status="contradictory_unresolved",
            citations=[],
            error=AgentError(
                error_code="AGENT_ERROR",
                error_message=str(e),
                retry_count=0,
                last_attempt_at=datetime.utcnow(),
            ),
        )
