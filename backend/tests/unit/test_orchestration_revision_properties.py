"""
Property-based tests for orchestrator revision loop.

Tests Property 8 from the design document.
"""

import pytest
from hypothesis import given, settings, strategies as st
from datetime import datetime
from typing import Optional

from app.agents.schemas import (
    SentimentOutput,
    TechnicalOutput,
    CriticOutput,
    ContradictionDetails,
    TechnicalSignal,
)
from app.agents.orchestrator import revision_loop, OrchestratorState


class TestRevisionLoopProperties:
    """Property-based tests for revision loop bound."""

    @given(
        initial_revision_count=st.integers(min_value=0, max_value=2),
    )
    @settings(max_examples=50)
    @pytest.mark.asyncio
    async def test_revision_loop_bound(self, initial_revision_count: int):
        """
        Property 8: Revision Loop Bound
        
        Validates: Requirements 7.5
        
        The revision loop must terminate after at most 3 iterations,
        even if the Critic Agent continues to detect contradictions.
        
        This prevents infinite loops and ensures the system always
        produces a final report within the SLA.
        """
        # Create a mock state with persistent contradiction
        state: OrchestratorState = {
            "session_id": "test-session",
            "ticker": "AAPL",
            "company_name": "Apple Inc.",
            "sec_output": None,
            "sentiment_output": SentimentOutput(
                agent_id="Sentiment_Analyst",
                session_id="test-session",
                status="completed",
                started_at=datetime.utcnow(),
                completed_at=datetime.utcnow(),
                news_sentiment_score=0.5,
                reddit_sentiment_score=0.5,
                aggregated_sentiment_score=0.5,
                sentiment_classification="Bullish",
                confidence_score=0.8,
                trending_topics=[],
                data_points_analyzed=50,
                citations=[],
                error=None,
            ),
            "technical_output": TechnicalOutput(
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
                signals=[
                    TechnicalSignal(
                        signal_type="death_cross",
                        detected_date=datetime.utcnow().date(),
                        description="Death cross detected",
                    )
                ],
                rsi_classification="Neutral",
                citations=[],
                error=None,
            ),
            "critic_output": None,
            "agent_statuses": {},
            "revision_count": initial_revision_count,
            "deep_dive_report": None,
            "error_sections": [],
            "contradiction_detected": True,  # Always true to test loop bound
            "revision_target": "both",
            "started_at": 0.0,
        }
        
        # Create mock agent functions that always return contradiction
        async def mock_run_b(s: OrchestratorState) -> OrchestratorState:
            """Mock Sentiment Analyst that doesn't change output."""
            return s
        
        async def mock_run_c(s: OrchestratorState) -> OrchestratorState:
            """Mock Technical Analyst that doesn't change output."""
            return s
        
        async def mock_run_d(s: OrchestratorState) -> OrchestratorState:
            """Mock Critic that always detects contradiction."""
            s["contradiction_detected"] = True
            s["revision_target"] = "both"
            s["critic_output"] = CriticOutput(
                agent_id="Critic",
                session_id="test-session",
                status="completed",
                started_at=datetime.utcnow(),
                completed_at=datetime.utcnow(),
                contradiction_detected=True,
                contradiction_details=ContradictionDetails(
                    sentiment_classification="Bullish",
                    technical_signals=["death_cross"],
                    explanation="Persistent contradiction",
                    llm_interpretation="Test interpretation",
                    revision_target="both",
                ),
                revision_iterations=s.get("revision_count", 0),
                final_interpretation="Test",
                validation_status="contradiction_detected",
                citations=[],
                error=None,
            )
            return s
        
        # Run the revision loop with mock functions
        final_state = await revision_loop(
            state,
            run_b_fn=mock_run_b,
            run_c_fn=mock_run_c,
            run_d_fn=mock_run_d,
        )
        
        # Assert the revision count never exceeds 3
        assert final_state["revision_count"] <= 3, (
            f"Revision count must not exceed 3, got: {final_state['revision_count']}"
        )
        
        # Assert the loop terminated (didn't run forever)
        # If it terminated, we successfully got a final_state
        assert final_state is not None, "Revision loop must terminate"
        
        # Verify the exact bound: should be exactly 3 if we started at 0
        if initial_revision_count == 0:
            assert final_state["revision_count"] == 3, (
                f"With persistent contradiction, should reach exactly 3 iterations, "
                f"got: {final_state['revision_count']}"
            )
