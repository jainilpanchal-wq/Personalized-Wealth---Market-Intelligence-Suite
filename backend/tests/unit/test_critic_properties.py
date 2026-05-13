"""
Property-based tests for Critic Agent.

Tests Property 17 from the design document.
"""

import pytest
from hypothesis import given, settings, strategies as st
from datetime import datetime

from app.agents.schemas import SentimentOutput, TechnicalOutput, TechnicalSignal
from app.agents.critic.detector import detect_contradiction


class TestCriticProperties:
    """Property-based tests for Critic Agent contradiction detection."""

    @given(
        sentiment_class=st.sampled_from(["Bullish", "Bearish", "Neutral"]),
        signals=st.lists(
            st.sampled_from([
                "golden_cross",
                "death_cross",
                "macd_bullish_crossover",
                "macd_bearish_crossover",
                "bb_upper_breach",
                "bb_lower_breach",
            ]),
            max_size=4,
        ),
    )
    @settings(max_examples=100)
    def test_contradiction_detection_consistency(
        self,
        sentiment_class: str,
        signals: list,
    ):
        """
        Property 17: Contradiction Detection Consistency
        
        Validates: Requirements 7.2
        
        The contradiction detection function must be deterministic:
        calling it twice with the same inputs must return the same result.
        
        This ensures the Critic Agent's behavior is predictable and
        does not have hidden side effects or randomness.
        """
        # Create mock sentiment output
        sentiment = SentimentOutput(
            agent_id="Sentiment_Analyst",
            session_id="test-session",
            status="completed",
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            news_sentiment_score=0.5 if sentiment_class == "Bullish" else -0.5,
            reddit_sentiment_score=0.5 if sentiment_class == "Bullish" else -0.5,
            aggregated_sentiment_score=0.5 if sentiment_class == "Bullish" else -0.5,
            sentiment_classification=sentiment_class,
            confidence_score=0.8,
            trending_topics=["topic1", "topic2"],
            data_points_analyzed=50,
            citations=[],
            error=None,
        )
        
        # Create mock technical output with specified signals
        technical_signals = [
            TechnicalSignal(
                signal_type=signal_type,
                detected_date=datetime.utcnow().date(),
                description=f"Test {signal_type}",
            )
            for signal_type in signals
        ]
        
        technical = TechnicalOutput(
            agent_id="Technical_Analyst",
            session_id="test-session",
            status="completed",
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            dates=[],
            rsi_14=[],
            macd_line=[],
            macd_signal=[],
            macd_histogram=[],
            bb_upper=[],
            bb_middle=[],
            bb_lower=[],
            sma_50=[],
            sma_200=[],
            momentum_14=[],
            ohlcv_data=[],
            signals=technical_signals,
            rsi_classification="Neutral",
            citations=[],
            error=None,
        )
        
        # Call detect_contradiction twice with the same inputs
        result1 = detect_contradiction(sentiment, technical)
        result2 = detect_contradiction(sentiment, technical)
        
        # Assert both calls return the same result (deterministic)
        assert result1 == result2, (
            f"Contradiction detection must be deterministic. "
            f"First call: {result1}, Second call: {result2}"
        )
        
        # Verify the logic is correct based on the rules
        has_death_cross = "death_cross" in signals
        has_macd_bearish = "macd_bearish_crossover" in signals
        has_golden_cross = "golden_cross" in signals
        has_macd_bullish = "macd_bullish_crossover" in signals
        
        expected_contradiction = False
        
        if sentiment_class == "Bullish" and (has_death_cross or has_macd_bearish):
            expected_contradiction = True
        elif sentiment_class == "Bearish" and (has_golden_cross or has_macd_bullish):
            expected_contradiction = True
        
        assert result1 == expected_contradiction, (
            f"Contradiction detection logic incorrect. "
            f"Sentiment: {sentiment_class}, Signals: {signals}, "
            f"Expected: {expected_contradiction}, Got: {result1}"
        )
