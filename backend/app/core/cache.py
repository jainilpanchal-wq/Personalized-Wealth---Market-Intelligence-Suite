"""
Redis cache operations for Deep Dive Reports and session state.

Key schema:
  report:{TICKER}              → serialized DeepDiveReport JSON, TTL 900s
  session:{id}:status          → Hash of agent_name → status
  session:{id}:seq             → Integer sequence counter for SSE events
  session:{id}:cancelled       → "1" if session was cancelled
  active_sessions              → Integer count of in-flight sessions
"""
import json
from typing import Any, Optional

import structlog
from redis.asyncio import Redis, from_url
from redis.exceptions import RedisError

from app.core.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()

# Module-level Redis client (lazy-initialised)
_redis_client: Optional[Redis] = None


def get_redis() -> Redis:
    """Return a fresh async Redis client for the current event loop.
    
    Creates a new client each call to avoid 'Event loop is closed' errors
    when Celery tasks create new event loops per task execution.
    """
    return from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
        retry_on_timeout=True,
    )


# ------------------------------------------------------------------ #
# Report cache
# ------------------------------------------------------------------ #

def _report_key(ticker: str) -> str:
    return f"report:{ticker.upper()}"


async def get_cached_report(ticker: str) -> Optional[dict]:
    """
    Return the cached DeepDiveReport for *ticker*, or None if absent/expired.
    Falls back gracefully if Redis is unavailable.
    """
    try:
        raw = await get_redis().get(_report_key(ticker))
        if raw is None:
            logger.info("cache_miss", ticker=ticker)
            return None
        
        report = json.loads(raw)
        
        # Calculate age of cached entry if cached_at is present
        cached_at = report.get("cached_at")
        age_info = {}
        if cached_at:
            from datetime import datetime
            try:
                cached_time = datetime.fromisoformat(cached_at.replace('Z', '+00:00'))
                age_seconds = (datetime.utcnow() - cached_time.replace(tzinfo=None)).total_seconds()
                age_info = {"age_seconds": round(age_seconds, 2)}
            except (ValueError, AttributeError):
                pass
        
        logger.info("cache_hit", ticker=ticker, **age_info)
        return report
    except RedisError as exc:
        logger.warning("cache_get_failed", ticker=ticker, error=str(exc))
        return None


async def set_cached_report(
    ticker: str,
    report: dict,
    ttl: int = None,
) -> bool:
    """
    Store *report* in the cache under *ticker* with the configured TTL.
    Returns True on success, False if Redis is unavailable.
    """
    ttl = ttl or settings.report_cache_ttl_seconds
    try:
        await get_redis().setex(
            _report_key(ticker),
            ttl,
            json.dumps(report, default=str),
        )
        logger.info("cache_set", ticker=ticker, ttl=ttl)
        return True
    except RedisError as exc:
        logger.warning("cache_set_failed", ticker=ticker, error=str(exc))
        return False


async def delete_cached_report(ticker: str) -> bool:
    """Invalidate the cached report for *ticker*. Returns True on success."""
    try:
        deleted = await get_redis().delete(_report_key(ticker))
        logger.info("cache_invalidated", ticker=ticker, deleted=deleted)
        return True
    except RedisError as exc:
        logger.warning("cache_delete_failed", ticker=ticker, error=str(exc))
        return False


async def is_cache_available() -> bool:
    """Return True if Redis responds to PING."""
    try:
        return await get_redis().ping()
    except RedisError:
        return False


# ------------------------------------------------------------------ #
# Active session counter (concurrency cap)
# ------------------------------------------------------------------ #

_ACTIVE_SESSIONS_KEY = "active_sessions"


async def increment_active_sessions() -> int:
    """Atomically increment the active session counter. Returns new count."""
    try:
        return await get_redis().incr(_ACTIVE_SESSIONS_KEY)
    except RedisError as exc:
        logger.warning("active_sessions_incr_failed", error=str(exc))
        return 0


async def decrement_active_sessions() -> int:
    """Atomically decrement the active session counter. Returns new count."""
    try:
        count = await get_redis().decr(_ACTIVE_SESSIONS_KEY)
        # Guard against negative values from missed decrements
        if count < 0:
            await get_redis().set(_ACTIVE_SESSIONS_KEY, 0)
            return 0
        return count
    except RedisError as exc:
        logger.warning("active_sessions_decr_failed", error=str(exc))
        return 0


async def get_active_sessions() -> int:
    """Return the current active session count."""
    try:
        val = await get_redis().get(_ACTIVE_SESSIONS_KEY)
        return int(val) if val else 0
    except RedisError:
        return 0


async def is_session_limit_reached() -> bool:
    """Return True if the concurrent session cap has been reached."""
    count = await get_active_sessions()
    return count >= settings.max_concurrent_sessions


# ------------------------------------------------------------------ #
# Session state helpers
# ------------------------------------------------------------------ #

def _session_status_key(session_id: str) -> str:
    return f"session:{session_id}:status"


async def get_session_status(session_id: str) -> dict[str, str]:
    """Return the agent status map for a session."""
    try:
        return await get_redis().hgetall(_session_status_key(session_id))
    except RedisError:
        return {}


async def set_agent_status(session_id: str, agent_name: str, status: str) -> None:
    """Update a single agent's status within the session status hash."""
    try:
        await get_redis().hset(_session_status_key(session_id), agent_name, status)
    except RedisError as exc:
        logger.warning(
            "set_agent_status_failed",
            session_id=session_id,
            agent_name=agent_name,
            error=str(exc),
        )


async def mark_session_cancelled(session_id: str) -> None:
    """Set the cancellation flag for a session (checked by agents before retries)."""
    try:
        await get_redis().setex(f"session:{session_id}:cancelled", 3600, "1")
    except RedisError as exc:
        logger.warning("mark_cancelled_failed", session_id=session_id, error=str(exc))


async def is_session_cancelled(session_id: str) -> bool:
    """Return True if the session has been cancelled."""
    try:
        val = await get_redis().get(f"session:{session_id}:cancelled")
        return val == "1"
    except RedisError:
        return False
