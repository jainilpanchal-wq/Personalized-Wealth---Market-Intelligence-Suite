"""
Exponential-backoff retry decorator for async functions.

Backoff schedule (base_delay=1.0, multiplier=2.0):
  attempt 1 → wait 1s → attempt 2 → wait 2s → attempt 3 → wait 4s → FAILED

Usage:
    @with_retry(max_retries=3, base_delay=1.0)
    async def call_external_api(...):
        ...
"""
import asyncio
import functools
from typing import Callable, Type, Tuple

import structlog

logger = structlog.get_logger(__name__)


def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    backoff_multiplier: float = 2.0,
    retryable_exceptions: Tuple[Type[Exception], ...] = (Exception,),
) -> Callable:
    """
    Async retry decorator with exponential backoff.

    Args:
        max_retries:          Maximum number of retry attempts (not counting the first call).
        base_delay:           Initial wait time in seconds before the first retry.
        backoff_multiplier:   Factor by which the delay grows on each retry.
        retryable_exceptions: Tuple of exception types that trigger a retry.
                              Non-matching exceptions propagate immediately.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            last_exc: Exception | None = None
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as exc:
                    last_exc = exc
                    if attempt < max_retries:
                        delay = base_delay * (backoff_multiplier ** attempt)
                        logger.warning(
                            "retry_attempt",
                            func=func.__qualname__,
                            attempt=attempt + 1,
                            max_retries=max_retries,
                            delay_seconds=delay,
                            error=str(exc),
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(
                            "retry_exhausted",
                            func=func.__qualname__,
                            total_attempts=max_retries + 1,
                            error=str(exc),
                        )
            raise last_exc  # type: ignore[misc]

        return wrapper
    return decorator
