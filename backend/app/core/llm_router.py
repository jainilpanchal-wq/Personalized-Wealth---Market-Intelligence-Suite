"""
LLM Router — Ollama (primary) + OpenRouter (fallback).

Routes LLM completion requests to the appropriate model based on task type.
Implements a circuit breaker that opens after 3 consecutive Ollama failures
and recovers after 60 seconds.

Model routing (design Section 11.2):
  summarization / extraction / sentiment → mistral:7b-instruct-q4_K_M
  contradiction                          → qwen2.5:7b
  lightweight                            → qwen2.5:3b

Context window management:
  Max 4096 tokens to LLM (system prompt ~200 + context ~3500 + user ~200 + output ~196)
  Max output tokens: 2048

Security:
  User input (ticker, company name) is NEVER string-interpolated into system prompts.
  It is always passed as a structured JSON field in the user message.
"""
from __future__ import annotations

import asyncio
import time
from typing import Dict, List, Optional

import structlog

from app.core.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()

# Model routing table (task type → model name)
MODEL_MAP: Dict[str, Dict[str, str]] = {
    "summarization": {
        "ollama": "mistral:7b-instruct-q4_K_M",
        "openrouter": "openai/gpt-oss-20b:free",
    },
    "sentiment": {
        "ollama": "mistral:7b-instruct-q4_K_M",
        "openrouter": "openai/gpt-oss-20b:free",
    },
    "contradiction": {
        "ollama": "qwen2.5:7b",
        "openrouter": "openai/gpt-oss-20b:free",
    },
    "extraction": {
        "ollama": "mistral:7b-instruct-q4_K_M",
        "openrouter": "openai/gpt-oss-20b:free",
    },
    "lightweight": {
        "ollama": "qwen2.5:3b",
        "openrouter": "openai/gpt-oss-20b:free",
    },
}

# Maximum context tokens sent to the LLM (design Section 5.7)
MAX_CONTEXT_TOKENS = 4096


class CircuitBreaker:
    """
    Simple circuit breaker for Ollama availability.

    States:
      CLOSED  — normal operation, requests go to Ollama
      OPEN    — Ollama failed too many times, route to fallback
    """

    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 60.0) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._failure_count = 0
        self._opened_at: Optional[float] = None

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self.recovery_timeout:
            self._failure_count = 0
            self._opened_at = None
            logger.info("circuit_breaker_recovered")
            return False
        return True

    def record_success(self) -> None:
        self._failure_count = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            if self._opened_at is None:
                self._opened_at = time.monotonic()
                logger.warning(
                    "circuit_breaker_opened",
                    failures=self._failure_count,
                )


class LLMRouter:
    """
    Routes LLM completion requests to Ollama (primary) or OpenRouter (fallback).

    Usage:
        router = LLMRouter()
        text = await router.complete("sentiment", messages)
    """

    def __init__(self) -> None:
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=3,
            recovery_timeout=60.0,
        )
        self._ollama_client = None
        self._openrouter_client = None

    def _get_ollama_client(self):
        if self._ollama_client is None:
            try:
                from openai import AsyncOpenAI  # noqa: PLC0415
                self._ollama_client = AsyncOpenAI(
                    base_url=f"{settings.ollama_base_url}/v1",
                    api_key="ollama",  # required by openai client but unused by Ollama
                )
            except ImportError:
                logger.warning("openai_package_not_installed")
        return self._ollama_client

    def _get_openrouter_client(self):
        if self._openrouter_client is None and settings.openrouter_api_key:
            try:
                import httpx  # noqa: PLC0415
                from openai import AsyncOpenAI  # noqa: PLC0415
                # Use httpx client with SSL verification disabled for Docker
                http_client = httpx.AsyncClient(verify=False)
                self._openrouter_client = AsyncOpenAI(
                    base_url="https://openrouter.ai/api/v1",
                    api_key=settings.openrouter_api_key,
                    http_client=http_client,
                )
            except ImportError:
                pass
        return self._openrouter_client

    def _select_model(self, task: str) -> Dict[str, str]:
        return MODEL_MAP.get(task, MODEL_MAP["summarization"])

    async def complete(
        self,
        model_task: str,
        messages: List[Dict],
        max_tokens: int = 2048,
        **kwargs,
    ) -> str:
        """
        Generate a completion. Uses OpenRouter if API key is set (fast cloud LLM),
        otherwise falls back to local Ollama.
        """
        model = self._select_model(model_task)

        # ---- Primary: OpenRouter (if key configured — fast cloud LLM) ----
        openrouter_client = self._get_openrouter_client()
        if openrouter_client:
            try:
                response = await openrouter_client.chat.completions.create(
                    model=model["openrouter"],
                    messages=messages,
                    max_tokens=max_tokens,
                )
                content = response.choices[0].message.content or ""
                logger.info(
                    "llm_completion",
                    provider="openrouter",
                    model=model["openrouter"],
                    task=model_task,
                )
                return content
            except Exception as exc:
                logger.warning(
                    "openrouter_failed_trying_ollama",
                    model=model["openrouter"],
                    error=str(exc),
                )

        # ---- Fallback: Local Ollama ----
        if not self.circuit_breaker.is_open:
            client = self._get_ollama_client()
            if client:
                try:
                    response = await client.chat.completions.create(
                        model=model["ollama"],
                        messages=messages,
                        max_tokens=max_tokens,
                        **kwargs,
                    )
                    self.circuit_breaker.record_success()
                    content = response.choices[0].message.content or ""
                    logger.debug(
                        "llm_completion",
                        provider="ollama",
                        model=model["ollama"],
                        task=model_task,
                    )
                    return content
                except Exception as exc:
                    self.circuit_breaker.record_failure()
                    logger.warning(
                        "ollama_failed",
                        model=model["ollama"],
                        error=str(exc),
                    )

        raise RuntimeError(
            f"Both OpenRouter and Ollama failed for task {model_task!r}. "
            "Check OPENROUTER_API_KEY and that Ollama is running."
        )


def truncate_messages_to_context_window(
    messages: List[Dict],
    max_tokens: int = MAX_CONTEXT_TOKENS,
) -> List[Dict]:
    """
    Truncate the messages list to fit within the context window.

    Preserves the system message and truncates the user message content
    from the end if necessary. Lowest-similarity chunks are removed first
    (caller should order chunks by similarity descending before calling).
    """
    try:
        import tiktoken  # noqa: PLC0415
        encoder = tiktoken.get_encoding("cl100k_base")
    except ImportError:
        return messages  # Can't truncate without tiktoken

    total_tokens = sum(
        len(encoder.encode(m.get("content", "")))
        for m in messages
    )

    if total_tokens <= max_tokens:
        return messages

    # Find the user message and truncate its content
    result = []
    for msg in messages:
        if msg["role"] == "user" and total_tokens > max_tokens:
            content = msg["content"]
            tokens = encoder.encode(content)
            allowed = max_tokens - sum(
                len(encoder.encode(m.get("content", "")))
                for m in messages
                if m["role"] != "user"
            )
            if allowed > 0:
                truncated_tokens = tokens[:allowed]
                content = encoder.decode(truncated_tokens)
            result.append({"role": "user", "content": content})
        else:
            result.append(msg)

    return result
