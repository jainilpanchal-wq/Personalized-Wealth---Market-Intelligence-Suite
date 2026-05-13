"""
Agent execution state machine with atomic Redis transitions.

Valid transitions (design Section 3.3):
  pending  → running
  running  → completed
  running  → failed

Any other transition is rejected to prevent state regression.
State is stored in Redis as a Hash and persisted to PostgreSQL for audit.

Redis key: session:{session_id}:status  (Hash: agent_name → status)
"""
from datetime import datetime, timezone
from typing import Literal

import structlog

from app.core.cache import get_redis

logger = structlog.get_logger(__name__)

AgentStatus = Literal["pending", "running", "completed", "failed"]

# Valid state transitions
VALID_TRANSITIONS: dict[AgentStatus, set[AgentStatus]] = {
    "pending":   {"running"},
    "running":   {"completed", "failed"},
    "completed": set(),   # terminal — no further transitions
    "failed":    set(),   # terminal — no further transitions
}


class InvalidTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    pass


async def transition_agent_status(
    session_id: str,
    agent_name: str,
    new_status: AgentStatus,
) -> bool:
    """
    Atomically transition an agent's status in Redis.

    Uses a Lua script to ensure the read-check-write is atomic,
    preventing race conditions in concurrent worker environments.

    Args:
        session_id:  The analysis session ID.
        agent_name:  The agent name (e.g. "SEC_Filer").
        new_status:  The target status.

    Returns True if the transition succeeded, False if rejected.
    Raises InvalidTransitionError if the transition is not valid from
    the current state.
    """
    redis = get_redis()
    key = f"session:{session_id}:status"

    # Lua script: atomic read-validate-write
    lua_script = """
    local current = redis.call('HGET', KEYS[1], ARGV[1])
    if current == false then
        current = 'pending'
    end
    local new_status = ARGV[2]
    -- Validate transition
    if current == 'pending' and new_status == 'running' then
        redis.call('HSET', KEYS[1], ARGV[1], new_status)
        return 1
    elseif current == 'running' and (new_status == 'completed' or new_status == 'failed') then
        redis.call('HSET', KEYS[1], ARGV[1], new_status)
        return 1
    elseif current == new_status then
        return 0  -- Already in target state (idempotent)
    else
        return -1  -- Invalid transition
    end
    """

    try:
        result = await redis.eval(lua_script, 1, key, agent_name, new_status)
    except Exception as exc:
        logger.warning(
            "state_transition_redis_error",
            session_id=session_id,
            agent_name=agent_name,
            new_status=new_status,
            error=str(exc),
        )
        # Fall back to non-atomic set on Redis error
        await redis.hset(key, agent_name, new_status)
        result = 1

    if result == -1:
        current = await redis.hget(key, agent_name) or "pending"
        raise InvalidTransitionError(
            f"Invalid transition for {agent_name}: {current!r} → {new_status!r}. "
            f"Valid transitions from {current!r}: {VALID_TRANSITIONS.get(current, set())}"
        )

    if result == 1:
        logger.info(
            "agent_status_transition",
            session_id=session_id,
            agent_name=agent_name,
            new_status=new_status,
        )
        # Persist to PostgreSQL asynchronously (best-effort)
        try:
            await _persist_transition_to_db(session_id, agent_name, new_status)
        except Exception as exc:
            logger.warning(
                "state_transition_db_persist_failed",
                session_id=session_id,
                agent_name=agent_name,
                error=str(exc),
            )

    return result >= 0


async def get_agent_status(session_id: str, agent_name: str) -> AgentStatus:
    """Return the current status of an agent for a session."""
    try:
        redis = get_redis()
        status = await redis.hget(f"session:{session_id}:status", agent_name)
        return status or "pending"
    except Exception:
        return "pending"


async def get_all_agent_statuses(session_id: str) -> dict[str, AgentStatus]:
    """Return the status map for all agents in a session."""
    try:
        redis = get_redis()
        return await redis.hgetall(f"session:{session_id}:status")
    except Exception:
        return {}


def is_valid_transition(current: AgentStatus, new_status: AgentStatus) -> bool:
    """Return True if the transition from current to new_status is valid."""
    return new_status in VALID_TRANSITIONS.get(current, set())


async def _persist_transition_to_db(
    session_id: str,
    agent_name: str,
    new_status: AgentStatus,
) -> None:
    """Persist a state transition to the agent_executions table."""
    from app.core.database import AsyncSessionLocal  # noqa: PLC0415
    from app.models.db import AgentExecution  # noqa: PLC0415
    from sqlalchemy import select, update  # noqa: PLC0415
    import uuid  # noqa: PLC0415

    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        # Try to update existing record first
        result = await db.execute(
            select(AgentExecution).where(
                AgentExecution.session_id == session_id,
                AgentExecution.agent_name == agent_name,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            if new_status == "running":
                existing.status = "running"
                existing.started_at = now
            elif new_status in ("completed", "failed"):
                existing.status = new_status
                existing.completed_at = now
                if existing.started_at:
                    delta = (now - existing.started_at).total_seconds()
                    existing.duration_ms = int(delta * 1000)
        else:
            # Create new record
            record = AgentExecution(
                id=str(uuid.uuid4()),
                session_id=session_id,
                agent_name=agent_name,
                status=new_status,
                started_at=now if new_status == "running" else None,
                completed_at=now if new_status in ("completed", "failed") else None,
            )
            db.add(record)

        await db.commit()
