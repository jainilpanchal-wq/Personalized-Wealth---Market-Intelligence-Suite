"""
GET /api/v1/health — service health check endpoint.

Checks connectivity to all downstream services and returns a structured
status map. Used by Docker Compose healthchecks and the Grafana system
health dashboard.
"""
import asyncio
from datetime import datetime, timezone

import aiohttp
import structlog
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.cache import get_redis, is_cache_available
from app.core.config import get_settings
from app.core.database import check_db_health

logger = structlog.get_logger(__name__)
settings = get_settings()
router = APIRouter()

VERSION = "1.0.0"


async def _check_redis() -> str:
    try:
        ok = await is_cache_available()
        return "healthy" if ok else "unhealthy"
    except Exception:
        return "unhealthy"


async def _check_chromadb() -> str:
    try:
        url = f"http://{settings.chromadb_host}:{settings.chromadb_port}/api/v1/heartbeat"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=3)) as resp:
                return "healthy" if resp.status == 200 else "unhealthy"
    except Exception:
        return "unhealthy"


async def _check_ollama() -> str:
    try:
        url = f"{settings.ollama_base_url}/api/tags"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=3)) as resp:
                return "healthy" if resp.status == 200 else "unhealthy"
    except Exception:
        return "unhealthy"


async def _check_celery() -> str:
    """
    Check Celery worker availability by importing the Celery app and
    pinging workers. Returns 'healthy' if at least one worker responds.
    """
    try:
        # Import here to avoid circular imports at module load time
        from app.tasks.celery_app import celery_app  # noqa: PLC0415

        inspector = celery_app.control.inspect(timeout=2.0)
        # Run synchronous Celery inspect in a thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        ping_result = await loop.run_in_executor(None, inspector.ping)
        if ping_result:
            return "healthy"
        return "unhealthy"
    except Exception:
        return "unhealthy"


@router.get(
    "/health",
    summary="Service health check",
    response_description="Health status of all downstream services",
    tags=["health"],
)
async def health_check() -> JSONResponse:
    """
    Check connectivity to PostgreSQL, Redis, ChromaDB, Ollama, and Celery.
    Returns HTTP 200 if all services are healthy, HTTP 503 otherwise.
    """
    # Run all checks concurrently
    db_status, redis_status, chromadb_status, ollama_status, celery_status = (
        await asyncio.gather(
            _wrap_db_check(),
            _check_redis(),
            _check_chromadb(),
            _check_ollama(),
            _check_celery(),
        )
    )

    services = {
        "postgresql": db_status,
        "redis": redis_status,
        "chromadb": chromadb_status,
        "ollama": ollama_status,
        "celery": celery_status,
    }

    all_healthy = all(v == "healthy" for v in services.values())
    overall = "healthy" if all_healthy else "degraded"

    payload = {
        "status": overall,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": services,
        "version": VERSION,
    }

    logger.info("health_check", status=overall, services=services)
    return JSONResponse(
        content=payload,
        status_code=200 if all_healthy else 503,
    )


async def _wrap_db_check() -> str:
    ok = await check_db_health()
    return "healthy" if ok else "unhealthy"
