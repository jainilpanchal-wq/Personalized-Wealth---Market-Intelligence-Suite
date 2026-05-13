"""
Property-based tests for sentiment analysis components.

Tests Properties 3 and 4 from the design document.
"""

import pytest
from hypothesis import given, settings, strategies as st

from app.agents.sentiment.aggregator import aggregate_sentiment


class TestSentimentProperties:
    """Property-based tests for sentiment analysis."""

    @given(
        news_score=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
        reddit_score=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
        data_points=st.integers(min_value=0, max_value=200),
        oldest_item_age_hours=st.floats(min_value=0.0, max_value=200.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    def test_score_range_invariant(
        self,
        news_score: float,
        reddit_score: float,
        data_points: int,
        oldest_item_age_hours: float,
    ):
        """
        Property 3: Score Range Invariant
        
        Validates: Requirements 5.3, 5.6
        
        The aggregated sentiment score must always be in [-1.0, 1.0]
        and the confidence score must always be in [0.0, 1.0],
        regardless of input values.
        """
        result = aggregate_sentiment(
            news_score=news_score,
            reddit_score=reddit_score,
            data_points=data_points,
            oldest_item_age_hours=oldest_item_age_hours,
        )

        # Assert aggregated score is in valid range
        assert -1.0 <= result.aggregated_score <= 1.0, (
            f"Aggregated score {result.aggregated_score} is outside [-1.0, 1.0] range"
        )

        # Assert confidence score is in valid range
        assert 0.0 <= result.confidence_score <= 1.0, (
            f"Confidence score {result.confidence_score} is outside [0.0, 1.0] range"
        )

    @given(
        score=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=100)
    def test_sentiment_classification_completeness(self, score: float):
        """
        Property 4: Sentiment Classification Completeness
        
        Validates: Requirements 5.4
        
        Every sentiment score in [-1.0, 1.0] must map to exactly one
        classification: Bullish, Bearish, or Neutral.
        """
        # Use aggregate_sentiment with fixed parameters to test classification logic
        result = aggregate_sentiment(
            news_score=score,
            reddit_score=score,
            data_points=50,
            oldest_item_age_hours=12.0,
        )

        # Assert classification is one of the three valid values
        valid_classifications = {"Bullish", "Bearish", "Neutral"}
        assert result.sentiment_classification in valid_classifications, (
            f"Classification '{result.sentiment_classification}' is not in {valid_classifications}"
        )

        # Verify classification logic boundaries
        if score > 0.2:
            assert result.sentiment_classification == "Bullish", (
                f"Score {score} > 0.2 should be Bullish, got {result.sentiment_classification}"
            )
        elif score < -0.2:
            assert result.sentiment_classification == "Bearish", (
                f"Score {score} < -0.2 should be Bearish, got {result.sentiment_classification}"
            )
        else:
            assert result.sentiment_classification == "Neutral", (
                f"Score {score} in [-0.2, 0.2] should be Neutral, got {result.sentiment_classification}"
            )
