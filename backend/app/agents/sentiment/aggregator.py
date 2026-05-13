"""
Sentiment aggregation — combines news and Reddit scores into a single
classification with a confidence score.

Classification thresholds (Requirement 5.4):
  Bullish:  aggregated_score > 0.2
  Bearish:  aggregated_score < -0.2
  Neutral:  -0.2 ≤ aggregated_score ≤ 0.2

Confidence formula (design Section 4.4):
  confidence = min(1.0, data_points / 50) * recency_weight
  recency_weight:
    1.0  if oldest item < 24h old
    0.7  if oldest item < 72h old
    0.4  otherwise

Score range invariant (Property 3):
  aggregated_score ∈ [-1.0, 1.0]
  confidence_score ∈ [0.0, 1.0]
"""
from dataclasses import dataclass
from typing import Literal


@dataclass
class SentimentAggregation:
    """Result of aggregating news and Reddit sentiment scores."""
    aggregated_score: float                                    # [-1.0, 1.0]
    classification: Literal["Bullish", "Bearish", "Neutral"]
    confidence_score: float                                    # [0.0, 1.0]


def aggregate_sentiment(
    news_score: float,
    reddit_score: float,
    data_points: int,
    oldest_item_age_hours: float,
) -> SentimentAggregation:
    """
    Aggregate news and Reddit sentiment scores into a single classification.

    Args:
        news_score:             Sentiment score from news [-1.0, 1.0].
        reddit_score:           Sentiment score from Reddit [-1.0, 1.0].
        data_points:            Total number of data points analyzed.
        oldest_item_age_hours:  Age of the oldest data point in hours.

    Returns a SentimentAggregation with score, classification, and confidence.
    All output values satisfy the score range invariant (Property 3).
    """
    # Clamp inputs to valid range
    news_score = max(-1.0, min(1.0, news_score))
    reddit_score = max(-1.0, min(1.0, reddit_score))

    # Weighted average: news gets slightly more weight (0.6) than Reddit (0.4)
    # because news is typically more factual and less speculative
    if data_points > 0:
        aggregated = (news_score * 0.6) + (reddit_score * 0.4)
    else:
        aggregated = 0.0

    # Clamp aggregated score to [-1.0, 1.0]
    aggregated = max(-1.0, min(1.0, aggregated))

    # Classification
    if aggregated > 0.2:
        classification: Literal["Bullish", "Bearish", "Neutral"] = "Bullish"
    elif aggregated < -0.2:
        classification = "Bearish"
    else:
        classification = "Neutral"

    # Confidence score
    volume_factor = min(1.0, data_points / 50.0)

    if oldest_item_age_hours < 24.0:
        recency_weight = 1.0
    elif oldest_item_age_hours < 72.0:
        recency_weight = 0.7
    else:
        recency_weight = 0.4

    confidence = volume_factor * recency_weight
    # Clamp to [0.0, 1.0]
    confidence = max(0.0, min(1.0, confidence))

    return SentimentAggregation(
        aggregated_score=round(aggregated, 6),
        classification=classification,
        confidence_score=round(confidence, 6),
    )


def classify_sentiment(score: float) -> Literal["Bullish", "Bearish", "Neutral"]:
    """
    Classify a sentiment score into Bullish, Bearish, or Neutral.

    This function is deterministic and covers all possible float inputs
    with no overlap or gap (Property 4).
    """
    if score > 0.2:
        return "Bullish"
    elif score < -0.2:
        return "Bearish"
    return "Neutral"
