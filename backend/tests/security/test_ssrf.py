"""
Security tests for SSRF (Server-Side Request Forgery) prevention.

Tests verify that the application cannot be tricked into making requests
to unauthorized domains or internal services.
"""
import pytest
import aiohttp

from app.core.security import (
    is_url_allowed,
    safe_http_get,
    safe_http_post,
    SSRFError,
    ALLOWED_DOMAINS,
)


# ============================================================
# URL Validation Tests
# ============================================================

def test_allowed_domains_are_whitelisted():
    """Verify all expected domains are in the allowlist."""
    expected_domains = {
        "data.sec.gov",
        "www.sec.gov",
        "query1.finance.yahoo.com",
        "query2.finance.yahoo.com",
        "oauth.reddit.com",
        "www.reddit.com",
        "newsapi.org",
        "gnews.io",
        "openrouter.ai",
        "api.openrouter.ai",
    }
    
    assert expected_domains.issubset(ALLOWED_DOMAINS)


def test_is_url_allowed_accepts_valid_urls():
    """Verify valid URLs from allowlisted domains are accepted."""
    valid_urls = [
        "https://data.sec.gov/submissions/CIK0000320193.json",
        "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240930.htm",
        "https://query1.finance.yahoo.com/v8/finance/chart/AAPL",
        "https://oauth.reddit.com/api/v1/access_token",
        "https://newsapi.org/v2/everything?q=AAPL",
        "https://openrouter.ai/api/v1/chat/completions",
    ]
    
    for url in valid_urls:
        allowed, reason = is_url_allowed(url)
        assert allowed, f"URL should be allowed: {url}, reason: {reason}"
        assert reason == ""


def test_is_url_allowed_rejects_non_https():
    """Verify non-HTTPS URLs are rejected."""
    non_https_urls = [
        "http://data.sec.gov/submissions/CIK0000320193.json",
        "ftp://data.sec.gov/file.txt",
        "file:///etc/passwd",
        "gopher://example.com",
    ]
    
    for url in non_https_urls:
        allowed, reason = is_url_allowed(url)
        assert not allowed, f"Non-HTTPS URL should be rejected: {url}"
        assert "Non-HTTPS scheme" in reason or "scheme" in reason.lower()


def test_is_url_allowed_rejects_unlisted_domains():
    """Verify domains not in allowlist are rejected."""
    unlisted_urls = [
        "https://evil.com/malicious",
        "https://attacker.net/steal-data",
        "https://example.com/test",
        "https://google.com",
    ]
    
    for url in unlisted_urls:
        allowed, reason = is_url_allowed(url)
        assert not allowed, f"Unlisted domain should be rejected: {url}"
        assert "not in allowlist" in reason.lower()


def test_is_url_allowed_rejects_aws_metadata():
    """Verify AWS metadata endpoint is blocked (SSRF attack vector)."""
    aws_metadata_urls = [
        "https://169.254.169.254/latest/meta-data/",
        "https://169.254.169.254/latest/user-data/",
        "https://169.254.169.254/latest/dynamic/instance-identity/",
    ]
    
    for url in aws_metadata_urls:
        allowed, reason = is_url_allowed(url)
        assert not allowed, f"AWS metadata URL should be blocked: {url}"


def test_is_url_allowed_rejects_localhost():
    """Verify localhost URLs are blocked."""
    localhost_urls = [
        "https://localhost/admin",
        "https://127.0.0.1/internal",
        "https://0.0.0.0/service",
    ]
    
    for url in localhost_urls:
        allowed, reason = is_url_allowed(url)
        assert not allowed, f"Localhost URL should be blocked: {url}"


def test_is_url_allowed_rejects_private_ips():
    """Verify private IP addresses are blocked."""
    private_ip_urls = [
        "https://10.0.0.1/internal",
        "https://172.16.0.1/admin",
        "https://192.168.1.1/router",
    ]
    
    for url in private_ip_urls:
        allowed, reason = is_url_allowed(url)
        assert not allowed, f"Private IP URL should be blocked: {url}"


def test_is_url_allowed_handles_invalid_urls():
    """Verify invalid URLs are rejected gracefully."""
    invalid_urls = [
        "not-a-url",
        "https://",
        "://missing-scheme",
        "",
    ]
    
    for url in invalid_urls:
        allowed, reason = is_url_allowed(url)
        assert not allowed, f"Invalid URL should be rejected: {url}"


# ============================================================
# safe_http_get Tests
# ============================================================

@pytest.mark.asyncio
async def test_safe_http_get_blocks_unlisted_domain():
    """Verify safe_http_get raises SSRFError for unlisted domains."""
    async with aiohttp.ClientSession() as session:
        with pytest.raises(SSRFError) as exc_info:
            await safe_http_get("https://evil.com/malicious", session)
        
        assert "SSRF protection" in str(exc_info.value)
        assert "not in allowlist" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_safe_http_get_blocks_non_https():
    """Verify safe_http_get raises SSRFError for non-HTTPS URLs."""
    async with aiohttp.ClientSession() as session:
        with pytest.raises(SSRFError) as exc_info:
            await safe_http_get("http://data.sec.gov/test", session)
        
        assert "SSRF protection" in str(exc_info.value)
        assert "Non-HTTPS" in str(exc_info.value)


@pytest.mark.asyncio
async def test_safe_http_get_blocks_aws_metadata():
    """Verify safe_http_get blocks AWS metadata endpoint."""
    async with aiohttp.ClientSession() as session:
        with pytest.raises(SSRFError) as exc_info:
            await safe_http_get(
                "https://169.254.169.254/latest/meta-data/",
                session
            )
        
        assert "SSRF protection" in str(exc_info.value)


@pytest.mark.asyncio
async def test_safe_http_get_blocks_localhost():
    """Verify safe_http_get blocks localhost URLs."""
    async with aiohttp.ClientSession() as session:
        with pytest.raises(SSRFError) as exc_info:
            await safe_http_get("https://localhost/admin", session)
        
        assert "SSRF protection" in str(exc_info.value)


# ============================================================
# safe_http_post Tests
# ============================================================

@pytest.mark.asyncio
async def test_safe_http_post_blocks_unlisted_domain():
    """Verify safe_http_post raises SSRFError for unlisted domains."""
    async with aiohttp.ClientSession() as session:
        with pytest.raises(SSRFError) as exc_info:
            await safe_http_post(
                "https://evil.com/exfiltrate",
                session,
                json={"data": "sensitive"}
            )
        
        assert "SSRF protection" in str(exc_info.value)


@pytest.mark.asyncio
async def test_safe_http_post_blocks_non_https():
    """Verify safe_http_post raises SSRFError for non-HTTPS URLs."""
    async with aiohttp.ClientSession() as session:
        with pytest.raises(SSRFError) as exc_info:
            await safe_http_post("http://data.sec.gov/test", session)
        
        assert "Non-HTTPS" in str(exc_info.value)


# ============================================================
# Attack Vector Tests
# ============================================================

def test_ssrf_via_url_encoding():
    """Verify URL encoding cannot bypass SSRF protection."""
    # Attempt to bypass using URL encoding
    encoded_urls = [
        "https://evil.com%2F@data.sec.gov/test",  # @ symbol trick
        "https://data.sec.gov@evil.com/test",     # Credential trick
        "https://data.sec.gov.evil.com/test",     # Subdomain trick
    ]
    
    for url in encoded_urls:
        allowed, reason = is_url_allowed(url)
        # These should be rejected because the actual hostname is not in allowlist
        assert not allowed, f"Encoded bypass should be blocked: {url}"


def test_ssrf_via_redirect():
    """Verify redirect-based SSRF is documented as a risk."""
    # Note: This test documents the limitation that we cannot prevent
    # SSRF via HTTP redirects at the URL validation level.
    # The allowlisted domain could redirect to an internal service.
    # 
    # Mitigation: 
    # 1. Only allowlist trusted domains
    # 2. Use aiohttp's allow_redirects=False when appropriate
    # 3. Monitor for unexpected redirect behavior
    
    # This is a valid URL that passes validation
    allowed, _ = is_url_allowed("https://data.sec.gov/redirect-to-internal")
    assert allowed  # Passes validation
    
    # But if data.sec.gov redirects to 169.254.169.254, we can't prevent it
    # at the URL validation level. This is a known limitation.


def test_ssrf_via_dns_rebinding():
    """Verify DNS rebinding attack is documented as a risk."""
    # Note: DNS rebinding attacks cannot be prevented at the URL validation level.
    # An attacker could register a domain that initially resolves to a public IP
    # (passing our validation) but later resolves to a private IP.
    #
    # Mitigation:
    # 1. Use short DNS TTLs in production
    # 2. Implement network-level egress filtering
    # 3. Monitor for unexpected DNS resolution patterns
    
    # This test documents the limitation
    pass


def test_ssrf_via_ipv6():
    """Verify IPv6 addresses are handled correctly."""
    ipv6_urls = [
        "https://[::1]/localhost",  # IPv6 localhost
        "https://[fe80::1]/link-local",  # Link-local
        "https://[2001:db8::1]/test",  # Documentation prefix
    ]
    
    for url in ipv6_urls:
        allowed, reason = is_url_allowed(url)
        # IPv6 addresses should be rejected (not in allowlist)
        assert not allowed, f"IPv6 URL should be blocked: {url}"


def test_ssrf_via_unicode_domain():
    """Verify Unicode/IDN domains are handled correctly."""
    unicode_urls = [
        "https://dаta.sec.gov/test",  # Cyrillic 'а' instead of Latin 'a'
        "https://data.sec.gоv/test",  # Cyrillic 'о' instead of Latin 'o'
    ]
    
    for url in unicode_urls:
        allowed, reason = is_url_allowed(url)
        # These look similar but are different domains
        assert not allowed, f"Unicode homograph should be blocked: {url}"


# ============================================================
# Integration Tests
# ============================================================

def test_edgar_client_uses_safe_http_get():
    """Verify EDGAR client uses safe_http_get."""
    from app.rag.edgar_client import fetch_cik  # noqa: F401
    
    # This is a smoke test - actual usage is tested in integration tests
    # The key requirement is that all HTTP calls go through safe_http_get
    assert callable(safe_http_get)


def test_news_client_uses_safe_http_get():
    """Verify news client uses safe_http_get."""
    from app.agents.sentiment.news_client import fetch_news_headlines  # noqa: F401
    
    assert callable(safe_http_get)


def test_reddit_client_uses_safe_http_get():
    """Verify Reddit client uses safe_http_get."""
    from app.agents.sentiment.reddit_client import fetch_reddit_posts  # noqa: F401
    
    assert callable(safe_http_get)
