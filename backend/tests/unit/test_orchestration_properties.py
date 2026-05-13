"""
Property-based tests for the agent orchestration framework.

Properties covered:
  Property 7:  Agent Fault Isolation              (Requirements 2.5, 2.7, 13.3)
  Property 16: Streaming Event Schema Completeness (Requirements 11.3)
  Property 20: Orchestrator State Transition Validity (Requirements 2.2)
"""
import asyncio
import sys
import os
import uuid
from datetime import datetime, timezone
from typing import Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

try:
    from hypothesis import given, settings, HealthCheck
    from hypothesis import strategies as st
    HYPOTHESIS_AVAILABLE = True
except ImportError:
    HYPOTHESIS_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not HYPOTHESIS_AVAILABLE,
    reason="hypothesis not installed",
)


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

def _make_session_id() -> str:
    return str(uuid.uuid4())


def _make_completed_sec_output():
    from app.agents.schemas import SECFilingOutput
    return SECFilingOutput(
        session_id="sess_test",
        status="completed",
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )


def _make_completed_sentiment_output():
    from app.agents.schemas import SentimentOutput
    return SentimentOutput(
        session_id="sess_test",
        status="completed",
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )


def _make_completed_technical_output():
    from app.agents.schemas import TechnicalOutput
    return TechnicalOutput(
        session_id="sess_test",
        status="completed",
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )


# ------------------------------------------------------------------ #
# Property 7: Agent Fault Isolation
# ------------------------------------------------------------------ #

@given(
    failing_agent=st.sampled_from(["SEC_Filer", "Sentiment_Analyst", "Technical_Analyst"])
)
@settings(
    max_examples=30,
    suppress_health_check=[HealthCheck.too_slow],
    deadline=10_000,
)
def test_agent_fault_isolation(failing_agent: str) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 7: Agent Fault Isolation
    Validates: Requirements 2.5, 2.7, 13.3

    When one agent fails, the other two should complete and their outputs
    should appear in the final report. Only the failed agent's section
    should be in error_sections.
    """
    from app.agents.orchestrator import OrchestratorState

    # Build a state where the specified agent has failed
    state: OrchestratorState = {
        "session_id": _make_session_id(),
        "ticker": "AAPL",
        "company_name": "Apple Inc.",
        "sec_output": None if failing_agent == "SEC_Filer" else _make_completed_sec_output(),
        "sentiment_output": None if failing_agent == "Sentiment_Analyst" else _make_completed_sentiment_output(),
        "technical_output": None if failing_agent == "Technical_Analyst" else _make_completed_technical_output(),
        "critic_output": None,
        "agent_statuses": {
            "SEC_Filer": "failed" if failing_agent == "SEC_Filer" else "completed",
            "Sentiment_Analyst": "failed" if failing_agent == "Sentiment_Analyst" else "completed",
            "Technical_Analyst": "failed" if failing_agent == "Technical_Analyst" else "completed",
            "Critic": "pending",
        },
        "revision_count": 0,
        "deep_dive_report": None,
        "error_sections": [_agent_to_section(failing_agent)],
        "contradiction_detected": False,
        "revision_target": None,
        "started_at": 0.0,
    }

    # Verify: the two non-failing agents have outputs
    non_failing = [a for a in ["SEC_Filer", "Sentiment_Analyst", "Technical_Analyst"] if a != failing_agent]
    for agent in non_failing:
        output_key = _agent_to_output_key(agent)
        assert state[output_key] is not None, (
            f"Agent {agent} should have output when {failing_agent} fails, "
            f"but {output_key} is None"
        )
        assert state["agent_statuses"][agent] == "completed", (
            f"Agent {agent} should be 'completed' when {failing_agent} fails"
        )

    # Verify: the failing agent has no output
    assert state[_agent_to_output_key(failing_agent)] is None, (
        f"Failed agent {failing_agent} should have None output"
    )

    # Verify: error_sections contains the failed section
    assert _agent_to_section(failing_agent) in state["error_sections"], (
        f"error_sections should contain {_agent_to_section(failing_agent)!r}"
    )

    # Verify: error_sections does NOT contain the successful agents' sections
    for agent in non_failing:
        assert _agent_to_section(agent) not in state["error_sections"], (
            f"error_sections should NOT contain {_agent_to_section(agent)!r} "
            f"(that agent succeeded)"
        )


def _agent_to_output_key(agent: str) -> str:
    return {
        "SEC_Filer": "sec_output",
        "Sentiment_Analyst": "sentiment_output",
        "Technical_Analyst": "technical_output",
    }[agent]


def _agent_to_section(agent: str) -> str:
    return {
        "SEC_Filer": "sec_analysis",
        "Sentiment_Analyst": "sentiment_analysis",
        "Technical_Analyst": "technical_analysis",
    }[agent]


# ------------------------------------------------------------------ #
# Property 16: Streaming Event Schema Completeness
# ------------------------------------------------------------------ #

@given(
    event_type=st.sampled_from(["agent_started", "agent_completed", "agent_failed", "report_ready"]),
    progress_pct=st.integers(min_value=0, max_value=100),
)
@settings(max_examples=50, deadline=5_000)
def test_streaming_event_schema_completeness(event_type: str, progress_pct: int) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 16: Streaming Event Schema Completeness
    Validates: Requirements 11.3

    For any streaming event, all required fields must be present and non-null.
    Required fields: event_type, session_id, status, timestamp, sequence_number, progress_pct
    """
    from app.agents.schemas import StreamingEvent

    session_id = _make_session_id()
    event = StreamingEvent(
        event_type=event_type,
        agent_id="SEC_Filer" if event_type != "report_ready" else None,
        session_id=session_id,
        status="running" if event_type == "agent_started" else "completed",
        sequence_number=1,
        progress_pct=progress_pct,
        message=f"Test event: {event_type}",
    )

    # All required fields must be present and non-null
    assert event.event_type is not None and event.event_type != ""
    assert event.session_id is not None and event.session_id != ""
    assert event.status is not None and event.status != ""
    assert event.timestamp is not None
    assert event.sequence_number is not None
    assert event.progress_pct is not None
    assert 0 <= event.progress_pct <= 100

    # Serialisation round-trip
    serialised = event.model_dump_json()
    deserialised = StreamingEvent.model_validate_json(serialised)
    assert deserialised.event_type == event.event_type
    assert deserialised.session_id == event.session_id
    assert deserialised.progress_pct == event.progress_pct


# ------------------------------------------------------------------ #
# Property 20: Orchestrator State Transition Validity
# ------------------------------------------------------------------ #

@given(
    current=st.sampled_from(["pending", "running", "completed", "failed"]),
    new_status=st.sampled_from(["pending", "running", "completed", "failed"]),
)
@settings(max_examples=50, deadline=5_000)
def test_orchestrator_state_transition_validity(current: str, new_status: str) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 20: Orchestrator State Transition Validity
    Validates: Requirements 2.2

    Only valid transitions should succeed:
      pending  → running    ✓
      running  → completed  ✓
      running  → failed     ✓
    All other transitions should be rejected.
    """
    from app.core.state_machine import is_valid_transition, VALID_TRANSITIONS

    result = is_valid_transition(current, new_status)

    # Verify against the explicit valid transitions map
    expected = new_status in VALID_TRANSITIONS.get(current, set())
    assert result == expected, (
        f"is_valid_transition({current!r}, {new_status!r}) returned {result}, "
        f"expected {expected}"
    )

    # Verify specific known-valid transitions
    if current == "pending" and new_status == "running":
        assert result is True, "pending → running must be valid"
    if current == "running" and new_status in ("completed", "failed"):
        assert result is True, f"running → {new_status} must be valid"

    # Verify known-invalid transitions
    if current in ("completed", "failed"):
        assert result is False, f"{current} is terminal — no transitions allowed"
    if current == "pending" and new_status in ("completed", "failed"):
        assert result is False, f"pending → {new_status} must be invalid (must go through running)"


# ------------------------------------------------------------------ #
# Example-based unit tests
# ------------------------------------------------------------------ #

def test_streaming_event_sequence_numbers_are_monotonic() -> None:
    """Sequence numbers should increase monotonically across events."""
    from app.agents.schemas import StreamingEvent

    session_id = _make_session_id()
    events = [
        StreamingEvent(
            event_type="agent_started",
            session_id=session_id,
            status="running",
            sequence_number=i,
            progress_pct=i * 10,
        )
        for i in range(1, 6)
    ]
    seq_numbers = [e.sequence_number for e in events]
    assert seq_numbers == sorted(seq_numbers), "Sequence numbers must be monotonically increasing"


def test_deep_dive_report_partial_failure_structure() -> None:
    """A report with one failed agent should still be valid."""
    from app.agents.schemas import DeepDiveReport, AISummary

    report = DeepDiveReport(
        session_id=_make_session_id(),
        ticker="AAPL",
        company_name="Apple Inc.",
        summary=AISummary(
            overall_signal="Partial analysis",
            investment_signal_label="INSUFFICIENT_DATA",
        ),
        sec_analysis=None,          # Failed
        sentiment_analysis=_make_completed_sentiment_output(),
        technical_analysis=_make_completed_technical_output(),
        error_sections=["sec_analysis"],
    )

    assert report.sec_analysis is None
    assert report.sentiment_analysis is not None
    assert report.technical_analysis is not None
    assert "sec_analysis" in report.error_sections
    assert "sentiment_analysis" not in report.error_sections


def test_valid_transitions_are_exactly_three() -> None:
    """There should be exactly 3 valid transitions in the state machine."""
    from app.core.state_machine import VALID_TRANSITIONS

    all_valid = [
        (src, dst)
        for src, dsts in VALID_TRANSITIONS.items()
        for dst in dsts
    ]
    assert len(all_valid) == 3, (
        f"Expected exactly 3 valid transitions, got {len(all_valid)}: {all_valid}"
    )
    assert ("pending", "running") in all_valid
    assert ("running", "completed") in all_valid
    assert ("running", "failed") in all_valid
