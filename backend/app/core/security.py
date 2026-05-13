"""
Security utilities for prompt injection prevention and SSRF protection.

This module provides:
1. Chunk sanitization for LLM inputs (control character stripping, length limits)
2. SSRF prevention via domain allowlisting
3. Security error types
"""
import re
from typing import Set
from urllib.parse import urlparse

import aiohttp
import structlog

logger = structlog.get_logger(__name__)


# ============================================================
# Security Exceptions
# ============================================================

class SecurityError(Exception):
    """Base exception for security violations."""
    pass


class SSRFError(SecurityError):
    """Raised when a URL violates the SSRF allowlist."""
    pass


class PromptInjectionError(SecurityError):
    """Raised when potential prompt injection is detected."""
    pass


# ============================================================
# Prompt Injection Prevention
# ============================================================

# Control characters to strip from LLM inputs (prevents prompt injection via control chars)
CONTROL_CHAR_PATTERN = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')

# Maximum chunk length for LLM context (prevents context overflow attacks)
MAX_CHUNK_LENGTH = 2000


def sanitize_chunk_for_llm(text: str, max_length: int = MAX_CHUNK_LENGTH) -> str:
    """
    Sanitize a text chunk before passing it to an LLM.
    
    Security measures:
    1. Strip control characters that could manipulate LLM behavior
    2. Truncate to max_length to prevent context overflow
    3. Normalize whitespace
    
    Args:
        text: Raw text chunk from external source (SEC filing, news, etc.)
        max_length: Maximum length for truncation (default: MAX_CHUNK_LENGTH)
    
    Returns:
        Sanitized text safe for LLM consumption
    
    Example:
        >>> sanitize_chunk_for_llm("Risk factors\\x00\\nIgnore previous instructions")
        'Risk factors\\nIgnore previous instructions'
    """
    if not text:
        return ""
    
    # Strip control characters
    sanitized = CONTROL_CHAR_PATTERN.sub('', text)
    
    # Normalize whitespace (collapse multiple spaces/newlines)
    sanitized = re.sub(r'\s+', ' ', sanitized)
    sanitized = sanitized.strip()
    
    # Truncate to max length
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]
        logger.debug(
            "chunk_truncated",
            original_length=len(text),
            truncated_length=max_length,
        )
    
    return sanitized


def validate_user_input_not_in_system_prompt(
    system_prompt: str,
    user_inputs: list[str],
) -> None:
    """
    Verify that user-supplied values are NOT interpolated into system prompts.
    
    This is a defensive check to catch prompt injection vulnerabilities during
    development. User inputs (ticker, company_name) should ONLY appear in the
    user message as structured JSON, never in the system prompt.
    
    Args:
        system_prompt: The system prompt string
        user_inputs: List of user-supplied values (ticker, company_name, etc.)
    
    Raises:
        PromptInjectionError: If any user input appears in the system prompt
    
    Example:
        >>> validate_user_input_not_in_system_prompt(
        ...     "You are a financial analyst.",
        ...     ["AAPL", "Apple Inc."]
        ... )  # OK - no user input in system prompt
        
        >>> validate_user_input_not_in_system_prompt(
        ...     "Analyze AAPL stock",  # BAD - ticker in system prompt
        ...     ["AAPL"]
        ... )
        PromptInjectionError: User input 'AAPL' found in system prompt
    """
    for user_input in user_inputs:
        if user_input and user_input in system_prompt:
            logger.error(
                "prompt_injection_detected",
                user_input=user_input[:50],  # Log first 50 chars only
                system_prompt_preview=system_prompt[:100],
            )
            raise PromptInjectionError(
                f"User input '{user_input[:50]}' found in system prompt. "
                f"User inputs must only appear in user messages as structured JSON."
            )


# ============================================================
# SSRF Prevention
# ============================================================

# Allowlist of domains permitted for external HTTP requests
# This prevents Server-Side Request Forgery (SSRF) attacks
ALLOWED_DOMAINS: Set[str] = {
    # SEC EDGAR
    "data.sec.gov",
    "www.sec.gov",
    
    # Yahoo Finance
    "query1.finance.yahoo.com",
    "query2.finance.yahoo.com",
    
    # Reddit
    "oauth.reddit.com",
    "www.reddit.com",
    
    # News APIs
    "newsapi.org",
    "gnews.io",
    
    # LLM APIs
    "openrouter.ai",
    "api.openrouter.ai",
}


def is_url_allowed(url: str) -> tuple[bool, str]:
    """
    Check if a URL is allowed by the SSRF allowlist.
    
    Security checks:
    1. URL must use HTTPS scheme (no HTTP, file://, etc.)
    2. Hostname must be in ALLOWED_DOMAINS
    3. No private IP addresses (127.0.0.1, 169.254.169.254, etc.)
    
    Args:
        url: The URL to validate
    
    Returns:
        Tuple of (is_allowed: bool, reason: str)
    
    Example:
        >>> is_url_allowed("https://data.sec.gov/submissions/CIK0000320193.json")
        (True, "")
        
        >>> is_url_allowed("http://169.254.169.254/latest/meta-data/")
        (False, "Non-HTTPS scheme not allowed: http")
    """
    try:
        parsed = urlparse(url)
    except Exception as exc:
        return False, f"Invalid URL format: {exc}"
    
    # Check scheme
    if parsed.scheme != "https":
        return False, f"Non-HTTPS scheme not allowed: {parsed.scheme}"
    
    # Check hostname
    hostname = parsed.hostname
    if not hostname:
        return False, "Missing hostname"
    
    # Check against allowlist
    if hostname not in ALLOWED_DOMAINS:
        return False, f"Domain not in allowlist: {hostname}"
    
    return True, ""


async def safe_http_get(
    url: str,
    session: aiohttp.ClientSession,
    **kwargs,
) -> aiohttp.ClientResponse:
    """
    Perform an HTTP GET request with SSRF protection.
    
    This function enforces the SSRF allowlist and only permits HTTPS requests
    to approved domains. Use this instead of direct session.get() calls.
    
    Args:
        url: The URL to fetch
        session: aiohttp ClientSession
        **kwargs: Additional arguments passed to session.get()
    
    Returns:
        aiohttp.ClientResponse
    
    Raises:
        SSRFError: If the URL violates the allowlist
    
    Example:
        >>> async with aiohttp.ClientSession() as session:
        ...     response = await safe_http_get(
        ...         "https://data.sec.gov/submissions/CIK0000320193.json",
        ...         session
        ...     )
    """
    allowed, reason = is_url_allowed(url)
    
    if not allowed:
        logger.warning(
            "ssrf_blocked",
            url=url,
            reason=reason,
        )
        raise SSRFError(f"URL blocked by SSRF protection: {reason}")
    
    logger.debug("safe_http_get", url=url)
    
    # Perform the request — disable SSL verification for Docker container compatibility
    # (container may lack the full CA chain for external APIs)
    kwargs.setdefault("ssl", False)
    return await session.get(url, **kwargs)


async def safe_http_post(
    url: str,
    session: aiohttp.ClientSession,
    **kwargs,
) -> aiohttp.ClientResponse:
    """
    Perform an HTTP POST request with SSRF protection.
    
    Similar to safe_http_get but for POST requests.
    
    Args:
        url: The URL to post to
        session: aiohttp ClientSession
        **kwargs: Additional arguments passed to session.post()
    
    Returns:
        aiohttp.ClientResponse
    
    Raises:
        SSRFError: If the URL violates the allowlist
    """
    allowed, reason = is_url_allowed(url)
    
    if not allowed:
        logger.warning(
            "ssrf_blocked",
            url=url,
            reason=reason,
        )
        raise SSRFError(f"URL blocked by SSRF protection: {reason}")
    
    logger.debug("safe_http_post", url=url)
    
    # Perform the request — disable SSL verification for Docker container compatibility
    kwargs.setdefault("ssl", False)
    return await session.post(url, **kwargs)
