"""
SSE event publisher via Redis pub/sub.

Agents publish StreamingEvent objects to a per-session Redis channel.
The FastAPI SSE endpoint subscribes to that channel and forwards events
to the connected browser client.

Channel naming: session:{session_id}:events
Sequence key:   session:{session_id}:seq  (monotonically increasing integer)

Event types (Requirement 11.3):
  agent_started    — agent began execution
  agent_completed  — agent finished successfully
  agent_failed     — agent failed after retries
  report_ready     — full Deep Dive Report is available
  error            — unrecoverable session error
"""
import json

import structlog

from app.agents.schemas import StreamingEvent
from app.core.cache import get_redis

logger = structlog.get_logger(__name__)


def _channel(session_id: str) -> str:
    return f"session:{session_id}:events"


def _seq_key(session_id: str) -> str:
    return f"session:{session_id}:seq"


async def publish_event(session_id: str, event: StreamingEvent) -> None:
    """
    Publish a StreamingEvent to the session's Redis pub/sub channel.

    Also appends to a Redis list buffer so reconnecting clients can
    replay missed events (solves the race condition where the client
    connects after report_ready was already published).

    Falls back gracefully if Redis is unavailable.
    """
    try:
        redis = get_redis()

        # Assign sequence number if not already set
        if event.sequence_number == 0:
            seq = await redis.incr(_seq_key(session_id))
            event = event.model_copy(update={"sequence_number": seq})

        payload = event.model_dump_json()

        # Write to buffer list (replay for reconnecting clients)
        buffer_key = f"session:{session_id}:event_buffer"
        await redis.rpush(buffer_key, payload)
        await redis.expire(buffer_key, 3600)  # 1 hour TTL

        # Publish to pub/sub channel (for live connected clients)
        await redis.publish(_channel(session_id), payload)

        logger.debug(
            "sse_event_published",
            session_id=session_id,
            event_type=event.event_type,
            agent_id=event.agent_id,
            sequence_number=event.sequence_number,
            progress_pct=event.progress_pct,
        )

    except Exception as exc:
        # SSE failure must never crash the agent pipeline
        logger.warning(
            "sse_publish_failed",
            session_id=session_id,
            event_type=event.event_type,
            error=str(exc),
        )


async def get_next_sequence_number(session_id: str) -> int:
    """Atomically increment and return the next sequence number for a session."""
    try:
        redis = get_redis()
        return await redis.incr(_seq_key(session_id))
    except Exception:
        return 0
