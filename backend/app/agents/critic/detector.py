"""
Contradiction detection logic for the Critic Agent.
"""

from typing import List, Optional
import structlog

from app.agents.schemas import SentimentOutput, TechnicalOutput, TechnicalSignal

logger = structlog.get_logger(__name__)


def detect_contradiction(
    sentiment: SentimentOutput,
    technical: TechnicalOutput,
) -> bool:
    """
    Detect contradictions between sentiment and technical analysis.
    
    A contradiction exists when:
    - Bullish sentiment + (Death Cross OR MACD bearish crossover)
    - Bearish sentiment + (Golden Cross OR MACD bullish crossover)
    
    Args:
        sentiment: Sentiment analysis output
        technical: Technical analysis output
        
    Returns:
        True if contradiction detected, False otherwise
    """
    sentiment_class = sentiment.sentiment_classification
    signals = technical.signals
    
    # Extract signal types from the signals list
    signal_types = {signal.signal_type for signal in signals}
    
    # Check for Bullish sentiment with bearish technical signals
    if sentiment_class == "Bullish":
        has_death_cross = "death_cross" in signal_types
        has_macd_bearish = "macd_bearish_crossover" in signal_types
        
        if has_death_cross or has_macd_bearish:
            logger.info(
                "Contradiction detected: Bullish sentiment with bearish technical signals",
                sentiment=sentiment_class,
                death_cross=has_death_cross,
                macd_bearish=has_macd_bearish,
            )
            return True
    
    # Check for Bearish sentiment with bullish technical signals
    if sentiment_class == "Bearish":
        has_golden_cross = "golden_cross" in signal_types
        has_macd_bullish = "macd_bullish_crossover" in signal_types
        
        if has_golden_cross or has_macd_bullish:
            logger.info(
                "Contradiction detected: Bearish sentiment with bullish technical signals",
                sentiment=sentiment_class,
                golden_cross=has_golden_cross,
                macd_bullish=has_macd_bullish,
            )
            return True
    
    # No contradiction detected
    logger.debug(
        "No contradiction detected",
        sentiment=sentiment_class,
        signal_count=len(signals),
    )
    return False


def identify_revision_target(
    sentiment: SentimentOutput,
    technical: TechnicalOutput,
) -> Optional[str]:
    """
    Identify which agent(s) should be asked to revise their analysis.
    
    Args:
        sentiment: Sentiment analysis output
        technical: Technical analysis output
        
    Returns:
        "B" (Sentiment), "C" (Technical), "both", or None
    """
    if not detect_contradiction(sentiment, technical):
        return None
    
    # Check confidence scores to determine which agent to revise
    sentiment_confidence = sentiment.confidence_score
    
    # If sentiment has low confidence, ask it to revise
    if sentiment_confidence < 0.5:
        logger.info(
            "Low sentiment confidence, targeting Sentiment Analyst for revision",
            confidence=sentiment_confidence,
        )
        return "B"
    
    # If both have reasonable confidence, ask both to reconsider
    logger.info(
        "Both agents have reasonable confidence, targeting both for revision",
        sentiment_confidence=sentiment_confidence,
    )
    return "both"


def build_contradiction_explanation(
    sentiment: SentimentOutput,
    technical: TechnicalOutput,
) -> str:
    """
    Build a human-readable explanation of the detected contradiction.
    
    Args:
        sentiment: Sentiment analysis output
        technical: Technical analysis output
        
    Returns:
        Explanation string
    """
    sentiment_class = sentiment.sentiment_classification
    signals = technical.signals
    signal_types = {signal.signal_type for signal in signals}
    
    explanation_parts = [
        f"Contradiction detected between sentiment and technical analysis:",
        f"- Sentiment: {sentiment_class} (confidence: {sentiment.confidence_score:.2f})",
        f"- Technical signals: {', '.join(signal_types) if signal_types else 'none'}",
    ]
    
    # Add specific contradiction details
    if sentiment_class == "Bullish":
        if "death_cross" in signal_types:
            explanation_parts.append(
                "  → Bullish sentiment conflicts with Death Cross (bearish signal)"
            )
        if "macd_bearish_crossover" in signal_types:
            explanation_parts.append(
                "  → Bullish sentiment conflicts with MACD bearish crossover"
            )
    elif sentiment_class == "Bearish":
        if "golden_cross" in signal_types:
            explanation_parts.append(
                "  → Bearish sentiment conflicts with Golden Cross (bullish signal)"
            )
        if "macd_bullish_crossover" in signal_types:
            explanation_parts.append(
                "  → Bearish sentiment conflicts with MACD bullish crossover"
            )
    
    # Add RSI context
    rsi_class = technical.rsi_classification
    explanation_parts.append(f"- RSI classification: {rsi_class}")
    
    return "\n".join(explanation_parts)
