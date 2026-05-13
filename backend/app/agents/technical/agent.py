"""
Technical Analyst Agent (Agent C) — full implementation.

Pipeline:
  1. Fetch 200+ days OHLCV via yfinance
  2. Compute all technical indicators (vectorized pandas/numpy)
  3. Classify current RSI
  4. Detect signals in last 5 trading days
  5. Generate LLM interpretation (optional, non-blocking)
  6. Assemble and return TechnicalOutput

Requirement 6.1–6.8 fully implemented here.
"""
from datetime import datetime, timezone

import structlog

from app.agents.schemas import AgentError, AgentInput, TechnicalOutput
from app.agents.technical.data_fetcher import fetch_ohlcv
from app.agents.technical.indicators import (
    classify_rsi,
    compute_indicators,
    get_current_rsi,
)
from app.agents.technical.llm_interpreter import interpret_signals
from app.agents.technical.signals import detect_signals

logger = structlog.get_logger(__name__)


async def run_technical_analyst(agent_input: AgentInput) -> TechnicalOutput:
    """
    Execute the full Technical Analyst pipeline for the given ticker.

    Returns a TechnicalOutput with all indicator time-series, detected signals,
    RSI classification, and an optional LLM interpretation narrative.
    On any failure, returns a TechnicalOutput with status="failed".
    """
    session_id = agent_input.session_id
    ticker = agent_input.ticker
    started_at = datetime.now(timezone.utc)

    logger.info("technical_analyst_started", session_id=session_id, ticker=ticker)

    # ---- Step 1: Fetch OHLCV data ----
    ohlcv_result = await fetch_ohlcv(ticker)

    if ohlcv_result.error:
        logger.warning(
            "technical_analyst_fetch_failed",
            session_id=session_id,
            ticker=ticker,
            error=ohlcv_result.error.error_message,
        )
        return TechnicalOutput(
            session_id=session_id,
            status="failed",
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            error=ohlcv_result.error,
        )

    df = ohlcv_result.df
    close = df["Close"]

    # ---- Step 2: Compute indicators ----
    try:
        indicators = compute_indicators(close)
    except Exception as exc:
        logger.error("indicator_computation_failed", ticker=ticker, error=str(exc))
        return TechnicalOutput(
            session_id=session_id,
            status="failed",
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            error=AgentError(
                error_code="INDICATOR_ERROR",
                error_message=str(exc),
            ),
        )

    # ---- Step 3: Classify RSI ----
    current_rsi = get_current_rsi(indicators)
    rsi_class = classify_rsi(current_rsi) if current_rsi is not None else "Neutral"

    # ---- Step 4: Detect signals ----
    signals = detect_signals(indicators, close)

    # ---- Step 5: LLM interpretation (non-blocking) ----
    interpretation = await interpret_signals(
        indicators=indicators,
        signals=signals,
        rsi_classification=rsi_class,
        ticker=ticker,
    )

    completed_at = datetime.now(timezone.utc)
    duration_ms = int((completed_at - started_at).total_seconds() * 1000)

    logger.info(
        "technical_analyst_completed",
        session_id=session_id,
        ticker=ticker,
        trading_days=ohlcv_result.trading_days,
        signals_detected=len(signals),
        rsi_classification=rsi_class,
        current_rsi=current_rsi,
        duration_ms=duration_ms,
    )

    return TechnicalOutput(
        session_id=session_id,
        status="completed",
        started_at=started_at,
        completed_at=completed_at,
        ohlcv_data=ohlcv_result.bars,
        indicators=indicators,
        signals=signals,
        rsi_classification=rsi_class,
        current_rsi=current_rsi,
        interpretation=interpretation,
    )
