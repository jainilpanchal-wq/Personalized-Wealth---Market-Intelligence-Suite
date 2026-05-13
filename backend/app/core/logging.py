"""
Structured JSON logging configuration using structlog.
Every log entry includes: timestamp, level, event, request_id, and any
additional context bound by the caller.
"""
import logging
import sys
import uuid
from typing import Any, MutableMapping

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


def configure_logging(log_level: str = "INFO") -> None:
    """
    Configure structlog with JSON rendering for production and
    console rendering for development.  Call once at application startup.
    """
    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    structlog.configure(
        processors=shared_processors
        + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        # JSON output — compatible with Grafana Loki / ELK
        processor=structlog.processors.JSONRenderer(),
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Silence noisy third-party loggers
    for noisy in ("uvicorn.access", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware that:
    - Generates a unique request_id for every incoming request
    - Binds request_id into structlog context so all log lines within
      the request carry it automatically
    - Logs request start and completion with method, path, status, duration
    """

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        import time

        request_id = str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
        )

        logger = structlog.get_logger(__name__)
        start = time.perf_counter()

        logger.info("request_started")

        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error("request_failed", error=str(exc), exc_info=True)
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "request_completed",
            status_code=response.status_code,
            duration_ms=duration_ms,
        )

        # Expose request_id in response header for client-side correlation
        response.headers["X-Request-ID"] = request_id
        return response
