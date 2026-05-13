"""
Property-based tests for AI summary generation.

Tests Property 18 from the design document.
"""

import pytest
from hypothesis import given, settings, strategies as st
from datetime import datetime

from app.agents.schemas import (
    SECFilingOutput,
    SentimentOutput,
    TechnicalOutput,
    CriticOutput,
    AISummary,
    FilingMetadata,
)
from app.agents.orchestrator_summary import _build_structured_fallback


class TestSummaryProperties:
    """Property-based tests for summary generation."""

    @given(
        sec_failed=st.booleans(),
        sentiment_failed=st.booleans(),
        technical_failed=st.booleans(),
    )
    @settings(max_examples=50)
    def test_summary_section_completeness(
        self,
        sec_failed: bool,
        sentiment_failed: bool,
        technical_failed: bool,
    ):
        """
        Property 18: Summary Section Completeness
        
        Validates: Requirements 8.3
        
        The AI-generated summary must always contain all 6 required fields
        as non-null values, regardless of which agents failed:
        - overall_signal
        - investment_signal_label
        - key_risk_factors
        - sentiment_overview
        - technical_trend_summary
        - contradiction_notes (can be None, but field must exist)
        
        This ensures the frontend always receives a complete summary structure.
        """
        # Create mock outputs based on failure flags
        sec = None if sec_failed else SECFilingOutput(
            agent_id="SEC_Filer",
            session_id="test-session",
            status="completed",
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            risk_factors=[
                {"title": "Market Risk", "description": "Test", "severity": "high"},
                {"title": "Regulatory Risk", "description": "Test", "severity": "medium"},
            ],
            financial_warnings=["Warning 1"],
            regulatory_concerns=["Concern 1"],
            filing_metadata=FilingMetadata(
                form_type="10-K",
                filing_date=datetime.utcnow().date(),
                accession_number="0001234567-24-000001",
                cik="0001234567",
            ),
            citations=[],
            error=None,
        )
        
        sentiment = None if sentiment_failed else SentimentOutput(
            agent_id="Sentiment_Analyst",
            session_id="test-session",
            status="completed",
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            news_sentiment_score=0.5,
            reddit_sentiment_score=0.4,
            aggregated_sentiment_score=0.45,
            sentiment_classification="Bullish",
            confidence_score=0.75,
            trending_topics=["earnings", "growth"],
            data_points_analyzed=50,
            citations=[],
            error=None,
        )
        
        technical = None if technical_failed else TechnicalOutput(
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
            signals=[],
            rsi_classification="Neutral",
            citations=[],
            error=None,
        )
        
        critic = None  # Critic only runs if both sentiment and technical succeed
        
        # Generate summary using the fallback (which is always used if any agent fails)
        summary = _build_structured_fallback(sec, sentiment, technical, critic)
        
        # Assert all 6 required fields are present
        assert hasattr(summary, "overall_signal"), "overall_signal field must exist"
        assert hasattr(summary, "investment_signal_label"), "investment_signal_label field must exist"
        assert hasattr(summary, "key_risk_factors"), "key_risk_factors field must exist"
        assert hasattr(summary, "sentiment_overview"), "sentiment_overview field must exist"
        assert hasattr(summary, "technical_trend_summary"), "technical_trend_summary field must exist"
        assert hasattr(summary, "contradiction_notes"), "contradiction_notes field must exist"
        
        # Assert non-null values for required fields
        assert summary.overall_signal is not None, "overall_signal must not be None"
        assert summary.overall_signal != "", "overall_signal must not be empty"
        
        assert summary.investment_signal_label is not None, "investment_signal_label must not be None"
        assert summary.investment_signal_label in ["BUY", "SELL", "HOLD", "INSUFFICIENT_DATA"], (
            f"investment_signal_label must be valid, got: {summary.investment_signal_label}"
        )
        
        assert summary.key_risk_factors is not None, "key_risk_factors must not be None"
        assert isinstance(summary.key_risk_factors, list), "key_risk_factors must be a list"
        
        assert summary.sentiment_overview is not None, "sentiment_overview must not be None"
        assert summary.sentiment_overview != "", "sentiment_overview must not be empty"
        
        assert summary.technical_trend_summary is not None, "technical_trend_summary must not be None"
        assert summary.technical_trend_summary != "", "technical_trend_summary must not be empty"
        
        # contradiction_notes can be None, but the field must exist
        # (it's None when there's no contradiction)
        
        # Verify the summary adapts to missing data
        if sec_failed:
            assert len(summary.key_risk_factors) == 0, "Should have no risk factors when SEC agent failed"
        else:
            assert len(summary.key_risk_factors) > 0, "Should have risk factors when SEC agent succeeded"
        
        if sentiment_failed:
            assert "unavailable" in summary.sentiment_overview.lower(), (
                "Should indicate sentiment unavailable when agent failed"
            )
        else:
            assert "Bullish" in summary.sentiment_overview, (
                "Should include sentiment classification when agent succeeded"
            )
        
        if technical_failed:
            assert "unavailable" in summary.technical_trend_summary.lower(), (
                "Should indicate technical unavailable when agent failed"
            )
        else:
            assert "Neutral" in summary.technical_trend_summary, (
                "Should include RSI classification when agent succeeded"
            )
