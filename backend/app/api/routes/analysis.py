"""
Analysis API routes.

Endpoints:
  POST   /api/v1/analysis                          — initiate analysis
  GET    /api/v1/analysis/{session_id}/stream      — SSE progress stream
  GET    /api/v1/analysis/{session_id}/report      — fetch completed report
  GET    /api/v1/analysis/{session_id}/citations   — fetch citations
  POST   /api/v1/analysis/{session_id}/refresh     — invalidate cache and re-run
"""
import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import (
    AnalysisCachedResponse,
    AnalysisInitiatedResponse,
    AnalysisRequest,
    ErrorResponse,
)
from app.core.cache import (
    delete_cached_report,
    get_cached_report,
    is_session_limit_reached,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.core.validation import ValidationError
from app.core.rate_limit import limiter

logger = structlog.get_logger(__name__)
settings = get_settings()
router = APIRouter()


# ------------------------------------------------------------------ #
# POST /api/v1/analysis — initiate analysis
# ------------------------------------------------------------------ #

@router.post(
    "/analysis",
    summary="Initiate a Deep Dive Analysis",
    status_code=202,
    responses={
        200: {"description": "Cached report returned"},
        202: {"description": "New analysis session started"},
        400: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
@limiter.limit("10/minute")
async def create_analysis(
    request: Request,
    body: AnalysisRequest,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    """
    Initiate a Deep Dive Analysis for the given ticker.

    - Returns 200 with cached report if one exists within the last 15 minutes.
    - Returns 202 with session_id and stream_url for a new analysis.
    """
    ticker = body.ticker  # Already normalised by Pydantic validator
    company_name = body.company_name or ticker

    # ---- Cache check ----
    cached = await get_cached_report(ticker)
    if cached:
        session_id = cached.get("session_id", str(uuid.uuid4()))
        generated_at = cached.get("generated_at", datetime.now(timezone.utc).isoformat())
        logger.info("cache_hit", ticker=ticker, session_id=session_id)
        return JSONResponse(
            status_code=200,
            content={
                "session_id": session_id,
                "status": "completed",
                "cached": True,
                "cached_at": generated_at,
                "report_url": f"/api/v1/analysis/{session_id}/report",
            },
        )

    # ---- Concurrency cap ----
    if await is_session_limit_reached():
        return JSONResponse(
            status_code=503,
            content={
                "error": "SESSION_LIMIT_REACHED",
                "message": f"Maximum {settings.max_concurrent_sessions} concurrent analyses are running. Please try again shortly.",
            },
        )

    # ---- Create session record ----
    session_id = str(uuid.uuid4())
    try:
        await _create_session_record(db, session_id, ticker, company_name)
    except Exception as exc:
        logger.error("session_create_failed", ticker=ticker, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"error": "SESSION_CREATE_FAILED", "message": "Failed to create analysis session."},
        )

    # ---- Enqueue orchestrator Celery task ----
    try:
        from app.tasks.agent_tasks import run_orchestrator  # noqa: PLC0415
        run_orchestrator.apply_async(
            args=[session_id, ticker, company_name],
            task_id=f"orch_{session_id}",
        )
    except Exception as exc:
        logger.error("task_enqueue_failed", session_id=session_id, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"error": "TASK_ENQUEUE_FAILED", "message": "Failed to start analysis."},
        )

    logger.info("analysis_initiated", session_id=session_id, ticker=ticker)
    return JSONResponse(
        status_code=202,
        content={
            "session_id": session_id,
            "status": "pending",
            "cached": False,
            "stream_url": f"/api/v1/analysis/{session_id}/stream",
            "report_url": f"/api/v1/analysis/{session_id}/report",
        },
    )


# ------------------------------------------------------------------ #
# GET /api/v1/analysis/{session_id}/stream — SSE progress stream
# ------------------------------------------------------------------ #

@router.get(
    "/analysis/{session_id}/stream",
    summary="Stream real-time analysis progress via SSE",
    response_class=StreamingResponse,
)
async def stream_analysis(session_id: str, request: Request) -> StreamingResponse:
    """
    Server-Sent Events stream for real-time agent progress updates.

    Handles the race condition where the client connects after events have
    already been published by replaying buffered events from Redis first,
    then subscribing for new ones.
    """
    async def event_generator() -> AsyncGenerator[str, None]:
        from app.core.cache import get_redis  # noqa: PLC0415

        redis = get_redis()
        channel = f"session:{session_id}:events"
        buffer_key = f"session:{session_id}:event_buffer"

        logger.info("sse_client_connected", session_id=session_id)

        try:
            # ---- Step 1: Replay any buffered events (handles reconnect race) ----
            buffered = await redis.lrange(buffer_key, 0, -1)
            report_ready_in_buffer = False

            for data in buffered:
                if await request.is_disconnected():
                    return
                yield f"data: {data}\n\n"
                try:
                    event = json.loads(data)
                    if event.get("event_type") == "report_ready":
                        report_ready_in_buffer = True
                        break
                except (json.JSONDecodeError, AttributeError):
                    pass

            # If report_ready was already in the buffer, we're done
            if report_ready_in_buffer:
                logger.info("sse_served_from_buffer", session_id=session_id)
                return

            # ---- Step 2: Subscribe for live events ----
            pubsub = redis.pubsub()
            try:
                await pubsub.subscribe(channel)

                async def get_messages():
                    async for message in pubsub.listen():
                        yield message

                messages = get_messages()

                while True:
                    if await request.is_disconnected():
                        logger.info("sse_client_disconnected", session_id=session_id)
                        break

                    try:
                        # Wait for a message with a timeout for heartbeat
                        message = await asyncio.wait_for(anext(messages), timeout=15.0)
                        
                        if message["type"] == "message":
                            data = message["data"]
                            if isinstance(data, bytes):
                                data = data.decode("utf-8")
                            yield f"data: {data}\n\n"

                            try:
                                event = json.loads(data)
                                if event.get("event_type") == "report_ready":
                                    break
                            except (json.JSONDecodeError, AttributeError):
                                pass
                    except asyncio.TimeoutError:
                        # Heartbeat to keep connection alive
                        yield ": ping\n\n"
                    except StopAsyncIteration:
                        break

            finally:
                try:
                    await pubsub.unsubscribe(channel)
                    await pubsub.close()
                except Exception:
                    pass

        except asyncio.CancelledError:
            logger.info("sse_stream_cancelled", session_id=session_id)
        except Exception as exc:
            logger.error("sse_stream_error", session_id=session_id, error=str(exc))
            yield f"data: {json.dumps({'event_type': 'error', 'session_id': session_id, 'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ------------------------------------------------------------------ #
# GET /api/v1/analysis/{session_id}/report
# ------------------------------------------------------------------ #

@router.get(
    "/analysis/{session_id}/report",
    summary="Fetch the completed Deep Dive Report",
)
async def get_report(session_id: str, db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """Return the completed Deep Dive Report for a session, normalized for the frontend."""
    from app.models.db import DeepDiveReport  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415

    result = await db.execute(
        select(DeepDiveReport).where(DeepDiveReport.session_id == session_id)
    )
    report = result.scalar_one_or_none()

    payload = None

    if report:
        payload = report.payload_json
    else:
        # Fallback: try Redis cache (report may not be in DB yet due to async timing)
        from app.core.cache import get_redis  # noqa: PLC0415
        import json  # noqa: PLC0415
        try:
            redis = get_redis()
            # Try to find the report by scanning session event buffer for ticker
            # First check all cached reports
            keys = await redis.keys("report:*")
            for key in keys:
                raw = await redis.get(key)
                if raw:
                    try:
                        data = json.loads(raw)
                        if data.get("session_id") == session_id:
                            payload = data
                            break
                    except Exception:
                        continue
        except Exception:
            pass

    if not payload:
        raise HTTPException(
            status_code=404,
            detail={"error": "REPORT_NOT_FOUND", "message": f"No report found for session {session_id}"},
        )

    # Normalize field names: backend schema → frontend expected names
    normalized = {
        "session_id": payload.get("session_id"),
        "ticker": payload.get("ticker"),
        "company_name": payload.get("company_name"),
        "generated_at": payload.get("generated_at"),
        "cached": payload.get("cached", False),
        "error_sections": payload.get("error_sections", []),
        # Map backend field names to frontend expected names
        "ai_summary": _normalize_summary(payload.get("summary") or payload.get("ai_summary")),
        "sec_output": _normalize_sec(payload.get("sec_analysis") or payload.get("sec_output")),
        "sentiment_output": _normalize_sentiment(payload.get("sentiment_analysis") or payload.get("sentiment_output")),
        "technical_output": _normalize_technical(payload.get("technical_analysis") or payload.get("technical_output")),
        "critic_output": _normalize_critic(payload.get("critic_report") or payload.get("critic_output")),
    }

    return JSONResponse(content=normalized)


def _normalize_summary(summary: dict | None) -> dict:
    """Normalize AI summary to frontend format."""
    if not summary:
        return {
            "overall_signal": "Analysis complete.",
            "investment_signal_label": "INSUFFICIENT_DATA",
            "key_risk_factors": [],
            "sentiment_overview": "",
            "technical_trend_summary": "",
            "contradiction_notes": None,
        }
    return {
        "overall_signal": summary.get("overall_signal", ""),
        "investment_signal_label": summary.get("investment_signal_label", "INSUFFICIENT_DATA"),
        "key_risk_factors": summary.get("key_risk_factors", []),
        "sentiment_overview": summary.get("sentiment_overview", ""),
        "technical_trend_summary": summary.get("technical_trend_summary", ""),
        "contradiction_notes": summary.get("contradiction_notes"),
    }


def _normalize_sec(sec: dict | None) -> dict | None:
    """Normalize SEC output to frontend format."""
    if not sec or sec.get("status") == "failed":
        return None
    # Convert risk_factors list to dict keyed by index if needed
    risk_factors = sec.get("risk_factors", [])
    if isinstance(risk_factors, list):
        risk_factors_dict = {str(i): rf for i, rf in enumerate(risk_factors)}
    else:
        risk_factors_dict = risk_factors

    filing_meta = sec.get("filing_metadata") or {}
    return {
        "risk_factors": risk_factors_dict,
        "financial_warnings": sec.get("financial_warnings", []),
        "regulatory_concerns": sec.get("regulatory_concerns", []),
        "filing_metadata": {
            "accession_number": filing_meta.get("accession_number", ""),
            "filing_date": str(filing_meta.get("filing_date", "")),
            "form_type": filing_meta.get("form_type", ""),
        },
        "citations": _normalize_citations(sec.get("citations", [])),
    }


def _normalize_sentiment(sentiment: dict | None) -> dict | None:
    """Normalize sentiment output to frontend format."""
    if not sentiment or sentiment.get("status") == "failed":
        return None
    return {
        "news_sentiment_score": sentiment.get("news_sentiment_score", 0.0),
        "reddit_sentiment_score": sentiment.get("reddit_sentiment_score", 0.0),
        "aggregated_sentiment_score": sentiment.get("aggregated_sentiment_score", 0.0),
        "sentiment_classification": sentiment.get("sentiment_classification", "Neutral"),
        "confidence_score": sentiment.get("confidence_score", 0.0),
        "trending_topics": sentiment.get("trending_topics", []),
        "data_points_analyzed": sentiment.get("data_points_analyzed", 0),
        "citations": _normalize_citations(sentiment.get("citations", [])),
    }


def _normalize_technical(technical: dict | None) -> dict | None:
    """Normalize technical output to frontend format."""
    if not technical or technical.get("status") == "failed":
        return None

    indicators = technical.get("indicators") or {}
    ohlcv_raw = technical.get("ohlcv_data", [])

    # Normalize OHLCV bars — may be dicts or serialized strings
    ohlcv_bars = []
    for bar in ohlcv_raw:
        if isinstance(bar, dict):
            ohlcv_bars.append({
                "date": str(bar.get("date", "")),
                "open": float(bar.get("open", 0)),
                "high": float(bar.get("high", 0)),
                "low": float(bar.get("low", 0)),
                "close": float(bar.get("close", 0)),
                "volume": int(bar.get("volume", 0)),
            })

    # Normalize signals
    signals = []
    for sig in technical.get("signals", []):
        if isinstance(sig, dict):
            signals.append({
                "signal_type": sig.get("signal_type", ""),
                "detected_date": str(sig.get("detected_date", "")),
                "description": sig.get("description", ""),
            })

    return {
        "dates": indicators.get("dates", [d.get("date", "") for d in ohlcv_bars]),
        "rsi_14": [v if v is not None else None for v in indicators.get("rsi_14", [])],
        "macd_line": [v if v is not None else None for v in indicators.get("macd_line", [])],
        "macd_signal": [v if v is not None else None for v in indicators.get("macd_signal", [])],
        "macd_histogram": [v if v is not None else None for v in indicators.get("macd_histogram", [])],
        "bb_upper": [v if v is not None else None for v in indicators.get("bb_upper", [])],
        "bb_middle": [v if v is not None else None for v in indicators.get("bb_middle", [])],
        "bb_lower": [v if v is not None else None for v in indicators.get("bb_lower", [])],
        "sma_50": [v if v is not None else None for v in indicators.get("sma_50", [])],
        "sma_200": [v if v is not None else None for v in indicators.get("sma_200", [])],
        "momentum_14": [v if v is not None else None for v in indicators.get("momentum_14", [])],
        "ohlcv_data": ohlcv_bars,
        "signals": signals,
        "rsi_classification": technical.get("rsi_classification", "Neutral"),
        "final_interpretation": technical.get("interpretation", technical.get("final_interpretation", "")),
        "citations": _normalize_citations(technical.get("citations", [])),
    }


def _normalize_critic(critic: dict | None) -> dict | None:
    """Normalize critic output to frontend format."""
    if not critic or critic.get("status") == "failed":
        return None
    details = critic.get("contradiction_details") or {}
    return {
        "contradiction_detected": critic.get("contradiction_detected", False),
        "contradiction_details": details.get("divergence_description") if details else None,
        "revision_iterations": critic.get("revision_iterations", 0),
        "final_interpretation": critic.get("final_interpretation", ""),
        "validation_status": critic.get("validation_status", "consistent"),
    }


def _normalize_citations(citations: list) -> list:
    """Normalize citations to frontend format."""
    result = []
    for c in citations:
        if not isinstance(c, dict):
            continue
        result.append({
            "source_type": c.get("source_type", "sec_filing"),
            "source_identifier": c.get("source_identifier", ""),
            "source_url": c.get("url") or c.get("source_url"),
            "retrieval_timestamp": str(c.get("retrieval_timestamp", "")),
            "claim_text": c.get("claim_text", ""),
            "content_hash": c.get("content_hash", ""),
        })
    return result


# ------------------------------------------------------------------ #
# GET /api/v1/analysis/{session_id}/citations
# ------------------------------------------------------------------ #

@router.get(
    "/analysis/{session_id}/citations",
    summary="Fetch citations grouped by agent",
)
async def get_citations(session_id: str, db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """Return all citations for a session, grouped by agent name."""
    from app.models.db import Citation  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415

    result = await db.execute(
        select(Citation).where(Citation.session_id == session_id)
    )
    citations = result.scalars().all()

    grouped: dict[str, list] = {}
    for c in citations:
        grouped.setdefault(c.agent_name, []).append({
            "citation_id": c.id,
            "source_type": c.source_type,
            "source_identifier": c.source_identifier,
            "section_title": c.section_title,
            "chunk_index": c.chunk_index,
            "url": c.url,
            "retrieval_timestamp": c.retrieval_timestamp.isoformat() if c.retrieval_timestamp else None,
            "claim_text": c.claim_text,
        })

    return JSONResponse(content={"session_id": session_id, "citations_by_agent": grouped})


# ------------------------------------------------------------------ #
# POST /api/v1/analysis/{session_id}/refresh
# ------------------------------------------------------------------ #

@router.post(
    "/analysis/{session_id}/refresh",
    summary="Invalidate cache and re-run analysis",
    status_code=202,
)
@limiter.limit("10/minute")
async def refresh_analysis(
    request: Request,
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    """Invalidate the cached report and start a fresh analysis."""
    from app.models.db import AnalysisSession  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415

    # Look up the original session to get the ticker
    result = await db.execute(
        select(AnalysisSession).where(AnalysisSession.id == session_id)
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=404,
            detail={"error": "SESSION_NOT_FOUND", "message": f"Session {session_id} not found"},
        )

    # Get ticker from the company relationship
    from app.models.db import Company  # noqa: PLC0415
    company_result = await db.execute(
        select(Company).where(Company.id == session.company_id)
    )
    company = company_result.scalar_one_or_none()
    ticker = company.ticker if company else "UNKNOWN"

    # Invalidate cache
    await delete_cached_report(ticker)

    # Create new session
    new_session_id = str(uuid.uuid4())
    await _create_session_record(db, new_session_id, ticker, company.name if company else ticker)

    # Enqueue new orchestrator task
    from app.tasks.agent_tasks import run_orchestrator  # noqa: PLC0415
    run_orchestrator.apply_async(
        args=[new_session_id, ticker, company.name if company else ticker],
        task_id=f"orch_{new_session_id}",
    )

    logger.info("analysis_refreshed", old_session=session_id, new_session=new_session_id, ticker=ticker)
    return JSONResponse(
        status_code=202,
        content={
            "session_id": new_session_id,
            "status": "pending",
            "message": "Cache invalidated. New analysis started.",
            "stream_url": f"/api/v1/analysis/{new_session_id}/stream",
        },
    )


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

async def _create_session_record(
    db: AsyncSession,
    session_id: str,
    ticker: str,
    company_name: str,
) -> None:
    """Create or upsert company and analysis_session records."""
    from app.models.db import AnalysisSession, Company  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415
    import uuid  # noqa: PLC0415

    # Upsert company
    result = await db.execute(select(Company).where(Company.ticker == ticker))
    company = result.scalar_one_or_none()

    if not company:
        company = Company(
            id=str(uuid.uuid4()),
            ticker=ticker,
            name=company_name,
        )
        db.add(company)
        await db.flush()

    # Create session
    session = AnalysisSession(
        id=session_id,
        company_id=company.id,
        status="pending",
        cache_key=f"report:{ticker}",
    )
    db.add(session)
    await db.commit()
