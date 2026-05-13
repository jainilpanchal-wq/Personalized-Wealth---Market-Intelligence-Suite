"""
AI summary generation for the Deep Dive Report.

Calls the LLM Router to produce a plain-English summary card after all
agents have completed. Falls back to a structured template if the LLM
fails or times out within the 15-second SLA.

Full implementation wired in Phase 5 (task 5.19).
"""
from typing import Optional

import structlog

from app.agents.schemas import AISummary, CriticOutput, SECFilingOutput, SentimentOutput, TechnicalOutput

logger = structlog.get_logger(__name__)


async def generate_summary(
    sec: Optional[SECFilingOutput],
    sentiment: Optional[SentimentOutput],
    technical: Optional[TechnicalOutput],
    critic: Optional[CriticOutput],
) -> AISummary:
    """
    Generate an AI-powered summary card using OpenRouter LLM.
    Falls back to structured template if LLM fails.
    """
    try:
        from app.core.llm_router import LLMRouter  # noqa: PLC0415
        router = LLMRouter()
        # Force OpenRouter by opening the circuit breaker on Ollama
        router.circuit_breaker._opened_at = 1.0  # Force fallback to OpenRouter
        return await _llm_summary(router, sec, sentiment, technical, critic)
    except Exception as exc:
        logger.warning("llm_summary_failed_using_fallback", error=str(exc))
        return _build_structured_fallback(sec, sentiment, technical, critic)


async def _llm_summary(
    router,
    sec: Optional[SECFilingOutput],
    sentiment: Optional[SentimentOutput],
    technical: Optional[TechnicalOutput],
    critic: Optional[CriticOutput],
) -> AISummary:
    """Generate summary using the LLM Router (Phase 5 implementation)."""
    # Build structured context for the LLM
    context = {
        "sec_available": sec is not None and sec.status == "completed",
        "sentiment_available": sentiment is not None and sentiment.status == "completed",
        "technical_available": technical is not None and technical.status == "completed",
        "risk_factors": [rf.get("title", "") for rf in (sec.risk_factors[:5] if sec and sec.risk_factors else [])],
        "sentiment_classification": sentiment.sentiment_classification if sentiment else "Unknown",
        "sentiment_score": sentiment.aggregated_sentiment_score if sentiment else 0.0,
        "rsi_classification": technical.rsi_classification if technical else "Unknown",
        "signals": [s.signal_type for s in technical.signals] if technical and technical.signals else [],
        "contradiction_detected": critic.contradiction_detected if critic else False,
        "contradiction_notes": (
            critic.final_interpretation
            if critic and critic.contradiction_detected else None
        ),
    }

    system_prompt = (
        "You are a financial analyst assistant. Generate a concise, plain-English "
        "investment summary based on the provided analysis data. "
        "Write at a level accessible to a non-expert investor. "
        "Only use information from the provided data — do not add external knowledge. "
        "Return a JSON object with these exact keys: "
        "overall_signal, investment_signal_label (BUY/SELL/HOLD/INSUFFICIENT_DATA), "
        "key_risk_factors (list of strings), sentiment_overview, "
        "technical_trend_summary, contradiction_notes (null if none)."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Analysis data: {context}"},
    ]

    import asyncio, json  # noqa: PLC0415
    response_text = await asyncio.wait_for(
        router.complete("summarization", messages),
        timeout=90.0,
    )

    # Parse LLM JSON response
    try:
        # Strip markdown code fences if present
        clean = response_text.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        data = json.loads(clean)
        return AISummary(
            overall_signal=data.get("overall_signal", ""),
            investment_signal_label=data.get("investment_signal_label", "INSUFFICIENT_DATA"),
            key_risk_factors=data.get("key_risk_factors", []),
            sentiment_overview=data.get("sentiment_overview", ""),
            technical_trend_summary=data.get("technical_trend_summary", ""),
            contradiction_notes=data.get("contradiction_notes"),
        )
    except Exception:
        return _build_structured_fallback(sec, sentiment, technical, critic)


def _build_structured_fallback(
    sec: Optional[SECFilingOutput],
    sentiment: Optional[SentimentOutput],
    technical: Optional[TechnicalOutput],
    critic: Optional[CriticOutput],
) -> AISummary:
    """Build a structured summary from raw agent outputs without LLM."""
    risk_factors = []
    if sec and sec.risk_factors:
        risk_factors = [rf.get("title", "Unknown Risk") for rf in sec.risk_factors[:5]]

    sentiment_overview = "Sentiment data unavailable."
    if sentiment and sentiment.status == "completed":
        sentiment_overview = (
            f"Market sentiment is {sentiment.sentiment_classification} "
            f"(score: {sentiment.aggregated_sentiment_score:.2f}, "
            f"confidence: {sentiment.confidence_score:.0%}). "
            f"Top topics: {', '.join(sentiment.trending_topics[:3]) if sentiment.trending_topics else 'N/A'}."
        )

    technical_summary = "Technical data unavailable."
    if technical and technical.status == "completed":
        signal_names = [s.signal_type.replace("_", " ").title() for s in technical.signals]
        technical_summary = (
            f"RSI classification: {technical.rsi_classification}. "
            f"Signals: {', '.join(signal_names) if signal_names else 'None detected'}."
        )

    contradiction_notes = None
    if critic and critic.contradiction_detected:
        contradiction_notes = critic.final_interpretation

    # Determine investment signal from available data
    signal_label = "INSUFFICIENT_DATA"
    if sentiment and technical:
        if (sentiment.sentiment_classification == "Bullish"
                and technical.rsi_classification != "Overbought"
                and not any(s.signal_type in ("death_cross", "macd_bearish_crossover") for s in technical.signals)):
            signal_label = "BUY"
        elif (sentiment.sentiment_classification == "Bearish"
              and technical.rsi_classification != "Oversold"
              and not any(s.signal_type in ("golden_cross", "macd_bullish_crossover") for s in technical.signals)):
            signal_label = "SELL"
        else:
            signal_label = "HOLD"

    return AISummary(
        overall_signal="Analysis complete. Review individual sections for details.",
        investment_signal_label=signal_label,
        key_risk_factors=risk_factors,
        sentiment_overview=sentiment_overview,
        technical_trend_summary=technical_summary,
        contradiction_notes=contradiction_notes,
    )
