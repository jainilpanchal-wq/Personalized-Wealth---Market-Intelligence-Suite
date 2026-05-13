"""
Celery task definitions for all 5 agents.

Fan-out / fan-in pattern (design Section 6.2):
  run_orchestrator dispatches A, B, C as a celery.group()
  wrapped in a celery.chord() that triggers run_critic_agent
  only after all three parallel tasks reach a terminal state.

Each task:
  - Wraps its async implementation with asyncio.run()
  - Returns a structured dict (NEVER raises) so the chord always fires
  - Enforces per-agent SLA via Celery soft_time_limit
"""
import asyncio

import structlog
from celery import chord, group
from celery.exceptions import SoftTimeLimitExceeded

from app.tasks.celery_app import celery_app

logger = structlog.get_logger(__name__)


# ------------------------------------------------------------------ #
# Agent A — SEC Filer
# ------------------------------------------------------------------ #

@celery_app.task(
    name="tasks.run_sec_filer_agent",
    bind=True,
    soft_time_limit=300,
    time_limit=330,
    max_retries=3,
    default_retry_delay=1,
)
def run_sec_filer_agent(self, session_id: str, ticker: str, company_name: str) -> dict:
    """
    Agent A — SEC Filer.
    Full implementation wired in Phase 5 (task 5.11).
    Returns structured dict; never raises.
    """
    try:
        from app.agents.sec_filer.agent import run_sec_filer  # noqa: PLC0415
        from app.agents.schemas import AgentInput  # noqa: PLC0415

        agent_input = AgentInput(
            session_id=session_id,
            ticker=ticker,
            company_name=company_name,
        )
        result = asyncio.run(run_sec_filer(agent_input))
        return result.model_dump(mode="json")

    except SoftTimeLimitExceeded:
        logger.warning("sec_filer_timeout", session_id=session_id)
        return {
            "status": "failed",
            "agent_id": "SEC_Filer",
            "error": {"error_code": "TIMEOUT", "error_message": "SEC_Filer exceeded 30s SLA"},
        }
    except Exception as exc:
        logger.error("sec_filer_error", session_id=session_id, error=str(exc))
        return {
            "status": "failed",
            "agent_id": "SEC_Filer",
            "error": {"error_code": "EXECUTION_ERROR", "error_message": str(exc)},
        }


# ------------------------------------------------------------------ #
# Agent B — Sentiment Analyst
# ------------------------------------------------------------------ #

@celery_app.task(
    name="tasks.run_sentiment_agent",
    bind=True,
    soft_time_limit=120,
    time_limit=150,
    max_retries=3,
    default_retry_delay=1,
)
def run_sentiment_agent(self, session_id: str, ticker: str, company_name: str) -> dict:
    """
    Agent B — Sentiment Analyst.
    Full implementation wired in Phase 5 (task 5.9).
    Returns structured dict; never raises.
    """
    try:
        from app.agents.sentiment.agent import run_sentiment_analyst  # noqa: PLC0415
        from app.agents.schemas import AgentInput  # noqa: PLC0415

        agent_input = AgentInput(
            session_id=session_id,
            ticker=ticker,
            company_name=company_name,
        )
        result = asyncio.run(run_sentiment_analyst(agent_input))
        return result.model_dump(mode="json")

    except SoftTimeLimitExceeded:
        logger.warning("sentiment_agent_timeout", session_id=session_id)
        return {
            "status": "failed",
            "agent_id": "Sentiment_Analyst",
            "error": {"error_code": "TIMEOUT", "error_message": "Sentiment_Analyst exceeded 20s SLA"},
        }
    except Exception as exc:
        logger.error("sentiment_agent_error", session_id=session_id, error=str(exc))
        return {
            "status": "failed",
            "agent_id": "Sentiment_Analyst",
            "error": {"error_code": "EXECUTION_ERROR", "error_message": str(exc)},
        }


# ------------------------------------------------------------------ #
# Agent C — Technical Analyst
# ------------------------------------------------------------------ #

@celery_app.task(
    name="tasks.run_technical_agent",
    bind=True,
    soft_time_limit=120,
    time_limit=150,
    max_retries=3,
    default_retry_delay=1,
)
def run_technical_agent(self, session_id: str, ticker: str, company_name: str) -> dict:
    """
    Agent C — Technical Analyst.
    Full implementation wired in Phase 4 (task 4.8).
    Returns structured dict; never raises.
    """
    try:
        from app.agents.technical.agent import run_technical_analyst  # noqa: PLC0415
        from app.agents.schemas import AgentInput  # noqa: PLC0415

        agent_input = AgentInput(
            session_id=session_id,
            ticker=ticker,
            company_name=company_name,
        )
        result = asyncio.run(run_technical_analyst(agent_input))
        return result.model_dump(mode="json")

    except SoftTimeLimitExceeded:
        logger.warning("technical_agent_timeout", session_id=session_id)
        return {
            "status": "failed",
            "agent_id": "Technical_Analyst",
            "error": {"error_code": "TIMEOUT", "error_message": "Technical_Analyst exceeded 20s SLA"},
        }
    except Exception as exc:
        logger.error("technical_agent_error", session_id=session_id, error=str(exc))
        return {
            "status": "failed",
            "agent_id": "Technical_Analyst",
            "error": {"error_code": "EXECUTION_ERROR", "error_message": str(exc)},
        }


# ------------------------------------------------------------------ #
# Agent D — Critic (chord callback — fires after A, B, C all complete)
# ------------------------------------------------------------------ #

@celery_app.task(
    name="tasks.run_critic_agent",
    bind=True,
    soft_time_limit=120,
    time_limit=150,
    max_retries=2,
    default_retry_delay=1,
)
def run_critic_agent(self, agent_results: list, session_id: str) -> dict:
    """
    Agent D — Critic.
    Receives [sec_result, sentiment_result, technical_result] from the chord.
    Full implementation wired in Phase 5 (task 5.17).
    Returns structured dict; never raises.
    """
    try:
        from app.agents.critic.agent import run_critic, CriticInput  # noqa: PLC0415
        from app.agents.schemas import SECFilingOutput, SentimentOutput, TechnicalOutput  # noqa: PLC0415

        # Unpack parallel results — each is a dict (completed or failed)
        sec_dict = agent_results[0] if len(agent_results) > 0 else {}
        sentiment_dict = agent_results[1] if len(agent_results) > 1 else {}
        technical_dict = agent_results[2] if len(agent_results) > 2 else {}

        sec_output = SECFilingOutput(**sec_dict) if sec_dict.get("status") == "completed" else None
        sentiment_output = SentimentOutput(**sentiment_dict) if sentiment_dict.get("status") == "completed" else None
        technical_output = TechnicalOutput(**technical_dict) if technical_dict.get("status") == "completed" else None

        critic_input = CriticInput(
            session_id=session_id,
            ticker=sec_output.filing_metadata.ticker if sec_output and sec_output.filing_metadata else "UNKNOWN",
            company_name="",
            sentiment_output=sentiment_output,
            technical_output=technical_output,
            revision_count=0,
        )
        result = asyncio.run(run_critic(critic_input))
        return result.model_dump(mode="json")

    except SoftTimeLimitExceeded:
        logger.warning("critic_agent_timeout", session_id=session_id)
        return {
            "status": "failed",
            "agent_id": "Critic",
            "error": {"error_code": "TIMEOUT", "error_message": "Critic exceeded 15s SLA"},
        }
    except Exception as exc:
        logger.error("critic_agent_error", session_id=session_id, error=str(exc))
        return {
            "status": "failed",
            "agent_id": "Critic",
            "error": {"error_code": "EXECUTION_ERROR", "error_message": str(exc)},
        }


# ------------------------------------------------------------------ #
# Orchestrator — dispatches A, B, C in parallel via group/chord
# ------------------------------------------------------------------ #

@celery_app.task(
    name="tasks.run_orchestrator",
    bind=True,
    soft_time_limit=900,
    time_limit=1000,
)
def run_orchestrator(self, session_id: str, ticker: str, company_name: str) -> dict:
    """
    Orchestrator task — runs the full async orchestration workflow.
    Creates a fresh event loop for each task to avoid closed-loop errors.
    """
    try:
        # Always create a fresh event loop — never reuse a closed one
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(
                _run_orchestration_async(session_id, ticker, company_name)
            )
        finally:
            # Clean up the loop properly
            try:
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            loop.close()

        return {"status": "completed", "session_id": session_id}

    except SoftTimeLimitExceeded:
        logger.error("orchestrator_timeout", session_id=session_id)
        return {"status": "failed", "error_code": "TIMEOUT", "session_id": session_id}
    except Exception as exc:
        logger.error("orchestrator_error", session_id=session_id, error=str(exc), exc_info=True)
        return {"status": "failed", "error_code": "EXECUTION_ERROR", "session_id": session_id}


async def _run_orchestration_async(session_id: str, ticker: str, company_name: str):
    """Async wrapper for the LangGraph orchestration workflow."""
    from app.agents.orchestrator import run_orchestration  # noqa: PLC0415
    return await run_orchestration(session_id, ticker, company_name)


def dispatch_parallel_agents(session_id: str, ticker: str, company_name: str):
    """
    Dispatch Agents A, B, C in parallel using Celery group/chord.
    The chord callback (run_critic_agent) fires only after all three complete.

    This is an alternative to the LangGraph path — used when direct
    Celery fan-out is preferred over the state graph.
    """
    parallel_tasks = group(
        run_sec_filer_agent.s(session_id, ticker, company_name),
        run_sentiment_agent.s(session_id, ticker, company_name),
        run_technical_agent.s(session_id, ticker, company_name),
    )
    workflow = chord(
        parallel_tasks,
        run_critic_agent.s(session_id),
    )
    return workflow.apply_async()


# ------------------------------------------------------------------ #
# Maintenance Tasks (Phase 8)
# ------------------------------------------------------------------ #

@celery_app.task(
    name="app.tasks.agent_tasks.drop_old_partitions_task",
    bind=True,
    soft_time_limit=300,  # 5 minutes
    time_limit=360,       # 6 minutes
)
def drop_old_partitions_task(self) -> dict:
    """
    Periodic task to drop old table partitions (log retention).
    
    Runs daily at midnight UTC via Celery Beat.
    Drops partitions older than 7 days from analysis_sessions and agent_executions.
    
    Returns:
        Dict with dropped_count and dropped_partitions list
    """
    try:
        from app.core.maintenance import drop_old_partitions  # noqa: PLC0415
        
        logger.info("Starting scheduled partition cleanup")
        
        dropped_partitions = asyncio.run(drop_old_partitions(days=7, dry_run=False))
        
        logger.info(
            "Scheduled partition cleanup completed",
            dropped_count=len(dropped_partitions),
        )
        
        return {
            "status": "success",
            "dropped_count": len(dropped_partitions),
            "dropped_partitions": dropped_partitions,
        }
        
    except Exception as exc:
        logger.error("Partition cleanup task failed", error=str(exc))
        return {
            "status": "failed",
            "error": str(exc),
        }


@celery_app.task(
    name="app.tasks.agent_tasks.create_future_partitions_task",
    bind=True,
    soft_time_limit=300,  # 5 minutes
    time_limit=360,       # 6 minutes
)
def create_future_partitions_task(self) -> dict:
    """
    Periodic task to create future table partitions.
    
    Runs weekly via Celery Beat.
    Creates partitions for the next 4 weeks to ensure data can be inserted.
    
    Returns:
        Dict with created_count and created_partitions list
    """
    try:
        from app.core.maintenance import create_future_partitions  # noqa: PLC0415
        
        logger.info("Starting scheduled future partition creation")
        
        created_partitions = asyncio.run(create_future_partitions(weeks_ahead=4))
        
        logger.info(
            "Scheduled future partition creation completed",
            created_count=len(created_partitions),
        )
        
        return {
            "status": "success",
            "created_count": len(created_partitions),
            "created_partitions": created_partitions,
        }
        
    except Exception as exc:
        logger.error("Future partition creation task failed", error=str(exc))
        return {
            "status": "failed",
            "error": str(exc),
        }
