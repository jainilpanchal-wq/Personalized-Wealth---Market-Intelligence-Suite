"""
LangGraph Orchestrator — central coordination agent.

Implements the execution state machine described in design Section 3:
  START
    → validate_query
    → dispatch_parallel  (fan-out: A, B, C simultaneously)
    → [run_agent_A, run_agent_B, run_agent_C]  (parallel)
    → run_agent_D  (fan-in: after all three reach terminal state)
    → [request_revision | aggregate_outputs]  (conditional on contradiction)
    → generate_summary
    → store_and_emit
    → END

The revision loop is capped at MAX_REVISION_ITERATIONS = 3.
"""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

import structlog
from typing_extensions import TypedDict

from app.agents.schemas import (
    AGENT_PROGRESS_MAP,
    AISummary,
    AgentError,
    CriticOutput,
    DeepDiveReport,
    SECFilingOutput,
    SentimentOutput,
    StreamingEvent,
    TechnicalOutput,
)
from app.core.cache import (
    decrement_active_sessions,
    get_redis,
    increment_active_sessions,
    set_cached_report,
)
from app.core.config import get_settings
from app.core.sse_publisher import publish_event

logger = structlog.get_logger(__name__)
settings = get_settings()

MAX_REVISION_ITERATIONS = 3

# ------------------------------------------------------------------ #
# Orchestrator state (LangGraph TypedDict)
# ------------------------------------------------------------------ #

AgentStatus = Literal["pending", "running", "completed", "failed"]


class OrchestratorState(TypedDict, total=False):
    # Identity
    session_id: str
    ticker: str
    company_name: str

    # Agent outputs (None = not yet run or failed)  
    sec_output: Optional[SECFilingOutput]
    sentiment_output: Optional[SentimentOutput]
    technical_output: Optional[TechnicalOutput]
    critic_output: Optional[CriticOutput]

    # Execution tracking
    agent_statuses: Dict[str, AgentStatus]
    revision_count: int

    # Final output
    deep_dive_report: Optional[DeepDiveReport]
    error_sections: List[str]

    # Control flow
    contradiction_detected: bool
    revision_target: Optional[Literal["B", "C", "both"]]

    # Timing
    started_at: float   # time.monotonic()


# ------------------------------------------------------------------ #
# State graph nodes
# ------------------------------------------------------------------ #

async def validate_query_node(state: OrchestratorState) -> OrchestratorState:
    """Validate the ticker and company name before dispatching agents."""
    from app.core.validation import validate_ticker, ValidationError  # noqa: PLC0415
    try:
        state["ticker"] = validate_ticker(state["ticker"])
    except ValidationError as exc:
        logger.error("query_validation_failed", error=str(exc))
        state["error_sections"] = ["validation"]
    return state


async def dispatch_parallel_node(state: OrchestratorState) -> OrchestratorState:
    """Initialise agent statuses and mark all three parallel agents as pending."""
    state["agent_statuses"] = {
        "SEC_Filer": "pending",
        "Sentiment_Analyst": "pending",
        "Technical_Analyst": "pending",
        "Critic": "pending",
    }
    state["revision_count"] = 0
    state["error_sections"] = state.get("error_sections", [])
    state["contradiction_detected"] = False
    state["revision_target"] = None
    state["started_at"] = time.monotonic()
    return state


async def run_agent_a_node(state: OrchestratorState) -> OrchestratorState:
    """Execute SEC Filer Agent (Agent A) with timeout enforcement."""
    session_id = state["session_id"]
    ticker = state["ticker"]

    await _emit_agent_started(session_id, "SEC_Filer")
    state["agent_statuses"]["SEC_Filer"] = "running"

    try:
        from app.agents.sec_filer.agent import run_sec_filer  # noqa: PLC0415
        from app.agents.schemas import AgentInput  # noqa: PLC0415

        agent_input = AgentInput(
            session_id=session_id,
            ticker=ticker,
            company_name=state["company_name"],
        )
        result = await asyncio.wait_for(
            run_sec_filer(agent_input),
            timeout=settings.agent_a_timeout,
        )
        state["sec_output"] = result
        state["agent_statuses"]["SEC_Filer"] = "completed"
        await _emit_agent_completed(session_id, "SEC_Filer")

    except asyncio.TimeoutError:
        logger.warning("agent_timeout", agent="SEC_Filer", timeout=settings.agent_a_timeout)
        state["sec_output"] = None
        state["agent_statuses"]["SEC_Filer"] = "failed"
        state["error_sections"].append("sec_analysis")
        await _emit_agent_failed(session_id, "SEC_Filer", "Timeout")

    except Exception as exc:
        logger.error("agent_error", agent="SEC_Filer", error=str(exc), exc_info=True)
        state["sec_output"] = None
        state["agent_statuses"]["SEC_Filer"] = "failed"
        state["error_sections"].append("sec_analysis")
        await _emit_agent_failed(session_id, "SEC_Filer", str(exc))

    return state


async def run_agent_b_node(state: OrchestratorState) -> OrchestratorState:
    """Execute Sentiment Analyst Agent (Agent B) with timeout enforcement."""
    session_id = state["session_id"]
    ticker = state["ticker"]

    await _emit_agent_started(session_id, "Sentiment_Analyst")
    state["agent_statuses"]["Sentiment_Analyst"] = "running"

    try:
        from app.agents.sentiment.agent import run_sentiment_analyst  # noqa: PLC0415
        from app.agents.schemas import AgentInput  # noqa: PLC0415

        agent_input = AgentInput(
            session_id=session_id,
            ticker=ticker,
            company_name=state["company_name"],
            revision_context=state.get("revision_target") and state.get("critic_output") and
                             state["critic_output"].contradiction_details
                             if state.get("revision_target") in ("B", "both") else None,
        )
        result = await asyncio.wait_for(
            run_sentiment_analyst(agent_input),
            timeout=settings.agent_b_timeout,
        )
        state["sentiment_output"] = result
        state["agent_statuses"]["Sentiment_Analyst"] = "completed"
        await _emit_agent_completed(session_id, "Sentiment_Analyst")

    except asyncio.TimeoutError:
        logger.warning("agent_timeout", agent="Sentiment_Analyst", timeout=settings.agent_b_timeout)
        state["sentiment_output"] = None
        state["agent_statuses"]["Sentiment_Analyst"] = "failed"
        state["error_sections"].append("sentiment_analysis")
        await _emit_agent_failed(session_id, "Sentiment_Analyst", "Timeout")

    except Exception as exc:
        logger.error("agent_error", agent="Sentiment_Analyst", error=str(exc), exc_info=True)
        state["sentiment_output"] = None
        state["agent_statuses"]["Sentiment_Analyst"] = "failed"
        state["error_sections"].append("sentiment_analysis")
        await _emit_agent_failed(session_id, "Sentiment_Analyst", str(exc))

    return state


async def run_agent_c_node(state: OrchestratorState) -> OrchestratorState:
    """Execute Technical Analyst Agent (Agent C) with timeout enforcement."""
    session_id = state["session_id"]
    ticker = state["ticker"]

    await _emit_agent_started(session_id, "Technical_Analyst")
    state["agent_statuses"]["Technical_Analyst"] = "running"

    try:
        from app.agents.technical.agent import run_technical_analyst  # noqa: PLC0415
        from app.agents.schemas import AgentInput  # noqa: PLC0415

        agent_input = AgentInput(
            session_id=session_id,
            ticker=ticker,
            company_name=state["company_name"],
            revision_context=state.get("critic_output") and
                             state["critic_output"].contradiction_details
                             if state.get("revision_target") in ("C", "both") else None,
        )
        result = await asyncio.wait_for(
            run_technical_analyst(agent_input),
            timeout=settings.agent_c_timeout,
        )
        state["technical_output"] = result
        state["agent_statuses"]["Technical_Analyst"] = "completed"
        await _emit_agent_completed(session_id, "Technical_Analyst")

    except asyncio.TimeoutError:
        logger.warning("agent_timeout", agent="Technical_Analyst", timeout=settings.agent_c_timeout)
        state["technical_output"] = None
        state["agent_statuses"]["Technical_Analyst"] = "failed"
        state["error_sections"].append("technical_analysis")
        await _emit_agent_failed(session_id, "Technical_Analyst", "Timeout")

    except Exception as exc:
        logger.error("agent_error", agent="Technical_Analyst", error=str(exc), exc_info=True)
        state["technical_output"] = None
        state["agent_statuses"]["Technical_Analyst"] = "failed"
        state["error_sections"].append("technical_analysis")
        await _emit_agent_failed(session_id, "Technical_Analyst", str(exc))

    return state


async def run_agent_d_node(state: OrchestratorState) -> OrchestratorState:
    """Execute Critic Agent (Agent D) with timeout enforcement."""
    session_id = state["session_id"]

    # Skip Critic if both B and C failed (nothing to compare)
    if state.get("sentiment_output") is None and state.get("technical_output") is None:
        logger.info("critic_skipped_no_inputs", session_id=session_id)
        state["agent_statuses"]["Critic"] = "failed"
        state["error_sections"].append("critic_analysis")
        return state

    await _emit_agent_started(session_id, "Critic")
    state["agent_statuses"]["Critic"] = "running"

    try:
        from app.agents.critic.agent import run_critic  # noqa: PLC0415
        from app.core.llm_router import LLMRouter  # noqa: PLC0415

        llm_router = LLMRouter()
        result = await asyncio.wait_for(
            run_critic(
                sentiment=state.get("sentiment_output"),
                technical=state.get("technical_output"),
                session_id=session_id,
                llm_router=llm_router,
            ),
            timeout=settings.agent_d_timeout,
        )
        state["critic_output"] = result
        state["contradiction_detected"] = result.contradiction_detected
        state["revision_target"] = (
            result.contradiction_details.revision_target
            if result.contradiction_details else None
        )
        state["agent_statuses"]["Critic"] = "completed"
        await _emit_agent_completed(session_id, "Critic")

    except asyncio.TimeoutError:
        logger.warning("agent_timeout", agent="Critic", timeout=settings.agent_d_timeout)
        state["critic_output"] = None
        state["agent_statuses"]["Critic"] = "failed"
        state["error_sections"].append("critic_analysis")
        state["contradiction_detected"] = False
        await _emit_agent_failed(session_id, "Critic", "Timeout")

    except Exception as exc:
        logger.error("agent_error", agent="Critic", error=str(exc), exc_info=True)
        state["critic_output"] = None
        state["agent_statuses"]["Critic"] = "failed"
        state["error_sections"].append("critic_analysis")
        state["contradiction_detected"] = False
        await _emit_agent_failed(session_id, "Critic", str(exc))

    return state


async def request_revision_node(state: OrchestratorState) -> OrchestratorState:
    """
    Increment revision counter and re-run the relevant agent(s).
    Called when Critic detects a contradiction and revision_count < 3.
    """
    state["revision_count"] = state.get("revision_count", 0) + 1
    revision_target = state.get("revision_target", "both")

    logger.info(
        "revision_requested",
        session_id=state["session_id"],
        revision_count=state["revision_count"],
        target=revision_target,
    )

    # Re-run the targeted agent(s) with contradiction context
    if revision_target in ("B", "both"):
        state = await run_agent_b_node(state)
    if revision_target in ("C", "both"):
        state = await run_agent_c_node(state)

    # Re-run Critic with updated outputs
    state = await run_agent_d_node(state)
    return state


async def aggregate_outputs_node(state: OrchestratorState) -> OrchestratorState:
    """Collect all agent outputs into the DeepDiveReport structure."""
    logger.info(
        "aggregating_outputs",
        session_id=state["session_id"],
        error_sections=state.get("error_sections", []),
    )
    # Report assembly happens in store_and_emit after summary generation
    return state


async def generate_summary_node(state: OrchestratorState) -> OrchestratorState:
    """Generate the AI-powered summary card using the LLM."""
    session_id = state["session_id"]

    try:
        from app.agents.orchestrator_summary import generate_summary  # noqa: PLC0415

        summary = await asyncio.wait_for(
            generate_summary(
                sec=state.get("sec_output"),
                sentiment=state.get("sentiment_output"),
                technical=state.get("technical_output"),
                critic=state.get("critic_output"),
            ),
            timeout=settings.summary_timeout,
        )
        state["_summary"] = summary  # Temporary key, consumed by store_and_emit

    except Exception as exc:
        logger.warning("summary_generation_failed", error=str(exc))
        state["_summary"] = _build_fallback_summary(state)

    return state


async def store_and_emit_node(state: OrchestratorState) -> OrchestratorState:
    """Persist the report to Redis + PostgreSQL and emit the report_ready SSE event."""
    session_id = state["session_id"]
    ticker = state["ticker"]

    summary = state.pop("_summary", None) or _build_fallback_summary(state)

    report = DeepDiveReport(
        session_id=session_id,
        ticker=ticker,
        company_name=state["company_name"],
        summary=summary,
        sec_analysis=state.get("sec_output"),
        sentiment_analysis=state.get("sentiment_output"),
        technical_analysis=state.get("technical_output"),
        critic_report=state.get("critic_output"),
        error_sections=state.get("error_sections", []),
    )
    state["deep_dive_report"] = report

    # Persist to Redis cache
    report_dict = report.model_dump(mode="json")
    await set_cached_report(ticker, report_dict)

    # Persist to PostgreSQL
    try:
        await _persist_report_to_db(session_id, report_dict)
    except Exception as exc:
        logger.error("report_db_persist_failed", session_id=session_id, error=str(exc))

    # Emit report_ready SSE event
    elapsed_ms = int((time.monotonic() - state.get("started_at", time.monotonic())) * 1000)
    logger.info("report_ready", session_id=session_id, elapsed_ms=elapsed_ms)

    await publish_event(
        session_id,
        StreamingEvent(
            event_type="report_ready",
            session_id=session_id,
            status="completed",
            sequence_number=await _next_seq(session_id),
            progress_pct=100,
            message=f"Deep Dive Analysis complete in {elapsed_ms}ms",
        ),
    )

    await decrement_active_sessions()
    return state


# ------------------------------------------------------------------ #
# LangGraph StateGraph construction
# ------------------------------------------------------------------ #

def build_orchestrator_graph():
    """
    Build and compile the LangGraph StateGraph for the orchestration workflow.

    Graph topology (design Section 3.2):
      validate_query → dispatch_parallel
      dispatch_parallel → [run_agent_A, run_agent_B, run_agent_C]  (parallel)
      [A, B, C] → run_agent_D
      run_agent_D → request_revision  (if contradiction and revision_count < 3)
      run_agent_D → aggregate_outputs (otherwise)
      request_revision → run_agent_D  (loop back)
      aggregate_outputs → generate_summary → store_and_emit → END
    """
    try:
        from langgraph.graph import StateGraph, END  # noqa: PLC0415
    except ImportError:
        logger.warning("langgraph_not_installed_using_sequential_fallback")
        return None

    graph = StateGraph(OrchestratorState)

    # Add nodes
    graph.add_node("validate_query", validate_query_node)
    graph.add_node("dispatch_parallel", dispatch_parallel_node)
    graph.add_node("run_agent_A", run_agent_a_node)
    graph.add_node("run_agent_B", run_agent_b_node)
    graph.add_node("run_agent_C", run_agent_c_node)
    graph.add_node("run_agent_D", run_agent_d_node)
    graph.add_node("request_revision", request_revision_node)
    graph.add_node("aggregate_outputs", aggregate_outputs_node)
    graph.add_node("generate_summary", generate_summary_node)
    graph.add_node("store_and_emit", store_and_emit_node)

    # Entry point
    graph.set_entry_point("validate_query")

    # Linear edges
    graph.add_edge("validate_query", "dispatch_parallel")
    graph.add_edge("dispatch_parallel", "run_agent_A")
    graph.add_edge("dispatch_parallel", "run_agent_B")
    graph.add_edge("dispatch_parallel", "run_agent_C")
    graph.add_edge("run_agent_A", "run_agent_D")
    graph.add_edge("run_agent_B", "run_agent_D")
    graph.add_edge("run_agent_C", "run_agent_D")

    # Conditional edge after Critic: revision loop or aggregate
    def should_revise(state: OrchestratorState) -> str:
        if (
            state.get("contradiction_detected")
            and state.get("revision_count", 0) < MAX_REVISION_ITERATIONS
        ):
            return "request_revision"
        return "aggregate_outputs"

    graph.add_conditional_edges(
        "run_agent_D",
        should_revise,
        {
            "request_revision": "request_revision",
            "aggregate_outputs": "aggregate_outputs",
        },
    )

    # Revision loops back to Critic (already handled inside request_revision_node)
    graph.add_edge("request_revision", "aggregate_outputs")
    graph.add_edge("aggregate_outputs", "generate_summary")
    graph.add_edge("generate_summary", "store_and_emit")
    graph.add_edge("store_and_emit", END)

    return graph.compile()


# ------------------------------------------------------------------ #
# Main orchestration entry point
# ------------------------------------------------------------------ #

async def run_orchestration(session_id: str, ticker: str, company_name: str) -> DeepDiveReport:
    """
    Execute the full orchestration workflow for a given ticker.

    This is the async function called by the Celery run_orchestrator task.
    Runs agents A, B, C in parallel (via asyncio.gather), then D, then summary.
    """
    await increment_active_sessions()

    initial_state: OrchestratorState = {
        "session_id": session_id,
        "ticker": ticker,
        "company_name": company_name,
        "sec_output": None,
        "sentiment_output": None,
        "technical_output": None,
        "critic_output": None,
        "agent_statuses": {},
        "revision_count": 0,
        "deep_dive_report": None,
        "error_sections": [],
        "contradiction_detected": False,
        "revision_target": None,
        "started_at": time.monotonic(),
    }

    # Use the sequential fallback which runs A, B, C in parallel via asyncio.gather
    # (LangGraph StateGraph does not support multiple edges from one node)
    final_state = await _run_sequential_fallback(initial_state)

    return final_state.get("deep_dive_report")


async def _run_sequential_fallback(state: OrchestratorState) -> OrchestratorState:
    """
    Sequential fallback when LangGraph is not installed.
    Runs A, B, C in parallel via asyncio.gather, then D, then summary.
    """
    state = await validate_query_node(state)
    state = await dispatch_parallel_node(state)

    # Fan-out: run A, B, C in parallel
    results = await asyncio.gather(
        run_agent_a_node(dict(state)),
        run_agent_b_node(dict(state)),
        run_agent_c_node(dict(state)),
        return_exceptions=True,
    )

    # Merge parallel results back into state
    for result in results:
        if isinstance(result, dict):
            state.update({
                k: v for k, v in result.items()
                if k in ("sec_output", "sentiment_output", "technical_output",
                         "agent_statuses", "error_sections")
                and v is not None
            })

    # Fan-in: run Critic
    state = await run_agent_d_node(state)

    # Revision loop (capped at MAX_REVISION_ITERATIONS)
    while (
        state.get("contradiction_detected")
        and state.get("revision_count", 0) < MAX_REVISION_ITERATIONS
    ):
        state = await request_revision_node(state)

    state = await aggregate_outputs_node(state)
    state = await generate_summary_node(state)
    state = await store_and_emit_node(state)
    return state


# ------------------------------------------------------------------ #
# Revision loop (used by orchestrator_summary and critic)
# ------------------------------------------------------------------ #

async def revision_loop(
    state: OrchestratorState,
    run_b_fn=None,
    run_c_fn=None,
    run_d_fn=None,
) -> OrchestratorState:
    """
    Standalone revision loop for testing (Property 8).
    Accepts injectable agent functions for unit testing.
    """
    run_b = run_b_fn or run_agent_b_node
    run_c = run_c_fn or run_agent_c_node
    run_d = run_d_fn or run_agent_d_node

    while (
        state.get("contradiction_detected")
        and state.get("revision_count", 0) < MAX_REVISION_ITERATIONS
    ):
        state["revision_count"] = state.get("revision_count", 0) + 1
        target = state.get("revision_target", "both")

        if target in ("B", "both"):
            state = await run_b(state)
        if target in ("C", "both"):
            state = await run_c(state)

        state = await run_d(state)

    return state


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

async def _emit_agent_started(session_id: str, agent_id: str) -> None:
    progress = AGENT_PROGRESS_MAP.get(agent_id, {}).get("started", 10)
    await publish_event(
        session_id,
        StreamingEvent(
            event_type="agent_started",
            agent_id=agent_id,
            session_id=session_id,
            status="running",
            sequence_number=await _next_seq(session_id),
            progress_pct=progress,
            message=f"{agent_id} started",
        ),
    )


async def _emit_agent_completed(session_id: str, agent_id: str) -> None:
    progress = AGENT_PROGRESS_MAP.get(agent_id, {}).get("completed", 50)
    await publish_event(
        session_id,
        StreamingEvent(
            event_type="agent_completed",
            agent_id=agent_id,
            session_id=session_id,
            status="completed",
            sequence_number=await _next_seq(session_id),
            progress_pct=progress,
            message=f"{agent_id} completed",
        ),
    )


async def _emit_agent_failed(session_id: str, agent_id: str, error: str) -> None:
    await publish_event(
        session_id,
        StreamingEvent(
            event_type="agent_failed",
            agent_id=agent_id,
            session_id=session_id,
            status="failed",
            sequence_number=await _next_seq(session_id),
            progress_pct=AGENT_PROGRESS_MAP.get(agent_id, {}).get("started", 10),
            message=f"{agent_id} failed: {error}",
        ),
    )


async def _next_seq(session_id: str) -> int:
    """Atomically increment and return the SSE sequence number for a session."""
    try:
        redis = get_redis()
        return await redis.incr(f"session:{session_id}:seq")
    except Exception:
        return 0


def _build_fallback_summary(state: OrchestratorState) -> AISummary:
    """Build a minimal summary from raw agent outputs when LLM fails."""
    sec = state.get("sec_output")
    sentiment = state.get("sentiment_output")
    technical = state.get("technical_output")

    risk_factors = []
    if sec and sec.risk_factors:
        risk_factors = [rf.title for rf in sec.risk_factors[:3]]

    sentiment_overview = ""
    if sentiment:
        sentiment_overview = (
            f"Market sentiment is {sentiment.sentiment_classification} "
            f"(score: {sentiment.aggregated_sentiment_score:.2f}, "
            f"confidence: {sentiment.confidence_score:.0%})"
        )

    technical_summary = ""
    if technical:
        technical_summary = (
            f"RSI: {technical.current_rsi:.1f} ({technical.rsi_classification}). "
            f"Signals detected: {len(technical.signals)}."
        ) if technical.current_rsi else f"RSI classification: {technical.rsi_classification}"

    return AISummary(
        overall_signal="Analysis complete — see individual sections for details.",
        investment_signal_label="INSUFFICIENT_DATA",
        key_risk_factors=risk_factors,
        sentiment_overview=sentiment_overview,
        technical_trend_summary=technical_summary,
        contradiction_notes=None,
    )


async def _persist_report_to_db(session_id: str, report_dict: dict) -> None:
    """Persist the completed report to PostgreSQL using async connection."""
    import uuid  # noqa: PLC0415
    from datetime import datetime, timezone  # noqa: PLC0415
    import json  # noqa: PLC0415

    try:
        from app.core.database import AsyncSessionLocal  # noqa: PLC0415
        from sqlalchemy import text  # noqa: PLC0415

        now = datetime.now(timezone.utc)  # Keep as datetime object for asyncpg
        report_id = str(uuid.uuid4())
        payload_str = json.dumps(report_dict, default=str)

        async with AsyncSessionLocal() as db:
            # Update session status
            await db.execute(
                text(
                    "UPDATE analysis_sessions SET status='completed', completed_at=:now "
                    "WHERE id=:session_id"
                ),
                {"now": now, "session_id": session_id},
            )
            # Check if report already exists
            existing = (await db.execute(
                text("SELECT id FROM deep_dive_reports WHERE session_id=:session_id"),
                {"session_id": session_id},
            )).fetchone()

            if existing:
                await db.execute(
                    text(
                        "UPDATE deep_dive_reports SET payload_json=:payload "
                        "WHERE session_id=:session_id"
                    ),
                    {"payload": payload_str, "session_id": session_id},
                )
            else:
                await db.execute(
                    text(
                        "INSERT INTO deep_dive_reports (id, session_id, payload_json) "
                        "VALUES (:id, :session_id, :payload)"
                    ),
                    {"id": report_id, "session_id": session_id, "payload": payload_str},
                )
            await db.commit()

        logger.info("report_persisted_to_db", session_id=session_id)

    except Exception as exc:
        logger.error("report_db_persist_failed", session_id=session_id, error=str(exc))
