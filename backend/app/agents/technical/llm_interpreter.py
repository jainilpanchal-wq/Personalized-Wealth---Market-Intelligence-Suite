"""
LLM-powered interpretation of technical signals.

Generates a plain-English narrative from the computed indicators and
detected signals. This is an optional enrichment layer — if the LLM
fails or times out, the agent returns the raw structured data without
a narrative (non-blocking).

Security: ticker and signal data are passed as structured JSON in the
user message. The ticker is NEVER string-interpolated into the system prompt.
"""
import asyncio
import json
from typing import List, Optional

import structlog

from app.agents.schemas import TechnicalIndicators, TechnicalSignal

logger = structlog.get_logger(__name__)

_SYSTEM_PROMPT = """You are a technical analysis assistant. 
Provide a concise 2-3 sentence plain-English interpretation of the provided 
technical indicators and signals. Focus on what the signals mean for the 
stock's near-term price direction. 
Only use the data provided — do not add external knowledge about the company.
Be factual and avoid making definitive investment recommendations."""


async def interpret_signals(
    indicators: TechnicalIndicators,
    signals: List[TechnicalSignal],
    rsi_classification: str,
    ticker: str,
) -> str:
    """
    Generate a plain-English interpretation of technical signals via OpenRouter LLM.
    Returns empty string if LLM fails (non-blocking).
    """
    try:
        from app.core.llm_router import LLMRouter  # noqa: PLC0415
        router = LLMRouter()
        # Force OpenRouter (skip slow local Ollama)
        router.circuit_breaker._opened_at = 1.0

        context = {
            "ticker": ticker,
            "rsi_classification": rsi_classification,
            "current_rsi": _get_last_value(indicators.rsi_14),
            "signals_detected": [
                {"type": s.signal_type, "date": str(s.detected_date)}
                for s in signals
            ],
            "macd_histogram_trend": _macd_trend(indicators.macd_histogram),
            "price_vs_sma50": _price_vs_sma(indicators),
        }

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Technical analysis data: {json.dumps(context)}"},
        ]

        interpretation = await asyncio.wait_for(
            router.complete("summarization", messages),
            timeout=30.0,
        )
        return interpretation.strip()

    except asyncio.TimeoutError:
        logger.warning("llm_interpretation_timeout", ticker=ticker)
        return ""
    except Exception as exc:
        logger.warning("llm_interpretation_failed", ticker=ticker, error=str(exc))
        return ""


def _get_last_value(series: List[Optional[float]]) -> Optional[float]:
    """Return the last non-None value from a series."""
    for v in reversed(series):
        if v is not None:
            return round(v, 2)
    return None


def _macd_trend(histogram: List[Optional[float]]) -> str:
    """Determine if MACD histogram is trending up, down, or flat."""
    recent = [v for v in histogram[-5:] if v is not None]
    if len(recent) < 2:
        return "unknown"
    if recent[-1] > recent[0]:
        return "increasing"
    elif recent[-1] < recent[0]:
        return "decreasing"
    return "flat"


def _price_vs_sma(indicators: TechnicalIndicators) -> str:
    """Describe price position relative to SMA50."""
    # Get last valid values from the end of the series
    last_sma50 = _get_last_value(indicators.sma_50)
    last_bb_middle = _get_last_value(indicators.bb_middle)

    if last_sma50 is None or last_bb_middle is None:
        return "unknown"

    if last_bb_middle > last_sma50 * 1.02:
        return "above_sma50"
    elif last_bb_middle < last_sma50 * 0.98:
        return "below_sma50"
    return "near_sma50"
