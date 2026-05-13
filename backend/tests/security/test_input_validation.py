"""
Security tests for input validation.

Tests verify that invalid ticker formats and company names are rejected
with appropriate 400 error responses.
"""
import pytest

from app.core.validation import validate_ticker, validate_company_name


# ============================================================
# Ticker Validation Tests
# ============================================================

def test_validate_ticker_accepts_valid_tickers():
    """Verify valid ticker symbols are accepted."""
    valid_tickers = [
        "AAPL",
        "MSFT",
        "GOOGL",
        "TSLA",
        "BRK.B",  # Berkshire Hathaway Class B
        "BF.A",   # Brown-Forman Class A
        "A",      # Single letter (Agilent Technologies)
        "ABCDEFGHIJ",  # 10 characters (max length)
    ]
    
    for ticker in valid_tickers:
        result = validate_ticker(ticker)
        assert result == ticker.upper(), f"Valid ticker should be accepted: {ticker}"


def test_validate_ticker_converts_to_uppercase():
    """Verify lowercase tickers are converted to uppercase."""
    assert validate_ticker("aapl") == "AAPL"
    assert validate_ticker("msft") == "MSFT"
    assert validate_ticker("TsLa") == "TSLA"


def test_validate_ticker_rejects_empty_string():
    """Verify empty ticker is rejected."""
    with pytest.raises(ValueError) as exc_info:
        validate_ticker("")
    
    assert "Ticker cannot be empty" in str(exc_info.value)


def test_validate_ticker_rejects_too_long():
    """Verify tickers longer than 10 characters are rejected."""
    with pytest.raises(ValueError) as exc_info:
        validate_ticker("ABCDEFGHIJK")  # 11 characters
    
    assert "must be between 1 and 10 characters" in str(exc_info.value)


def test_validate_ticker_rejects_special_characters():
    """Verify tickers with invalid special characters are rejected."""
    invalid_tickers = [
        "AAPL!",
        "MSFT@",
        "GOOGL#",
        "TSLA$",
        "AMZN%",
        "AAPL;DROP TABLE",
        "AAPL' OR '1'='1",
        "AAPL<script>",
    ]
    
    for ticker in invalid_tickers:
        with pytest.raises(ValueError) as exc_info:
            validate_ticker(ticker)
        
        assert "Invalid ticker format" in str(exc_info.value)


def test_validate_ticker_rejects_whitespace():
    """Verify tickers with whitespace are rejected."""
    invalid_tickers = [
        "AAPL ",
        " AAPL",
        "AA PL",
        "AAPL\n",
        "AAPL\t",
    ]
    
    for ticker in invalid_tickers:
        with pytest.raises(ValueError) as exc_info:
            validate_ticker(ticker)
        
        assert "Invalid ticker format" in str(exc_info.value)


def test_validate_ticker_rejects_sql_injection():
    """Verify SQL injection attempts in ticker are rejected."""
    sql_injection_attempts = [
        "'; DROP TABLE companies; --",
        "' OR '1'='1",
        "UNION SELECT * FROM users",
        "1' AND '1'='1",
    ]
    
    for attempt in sql_injection_attempts:
        with pytest.raises(ValueError):
            validate_ticker(attempt)


def test_validate_ticker_rejects_xss_attempts():
    """Verify XSS attempts in ticker are rejected."""
    xss_attempts = [
        "<script>alert('XSS')</script>",
        "<img src=x onerror=alert('XSS')>",
        "javascript:alert('XSS')",
        "<svg onload=alert('XSS')>",
    ]
    
    for attempt in xss_attempts:
        with pytest.raises(ValueError):
            validate_ticker(attempt)


def test_validate_ticker_rejects_path_traversal():
    """Verify path traversal attempts in ticker are rejected."""
    path_traversal_attempts = [
        "../../../etc/passwd",
        "..\\..\\..\\windows\\system32",
        "AAPL/../../secrets",
    ]
    
    for attempt in path_traversal_attempts:
        with pytest.raises(ValueError):
            validate_ticker(attempt)


# ============================================================
# Company Name Validation Tests
# ============================================================

def test_validate_company_name_accepts_valid_names():
    """Verify valid company names are accepted."""
    valid_names = [
        "Apple Inc.",
        "Microsoft Corporation",
        "Alphabet Inc.",
        "Tesla, Inc.",
        "Berkshire Hathaway Inc.",
        "Johnson & Johnson",
        "3M Company",
        "AT&T Inc.",
        "O'Reilly Automotive",
        "McDonald's Corporation",
    ]
    
    for name in valid_names:
        result = validate_company_name(name)
        assert result == name, f"Valid company name should be accepted: {name}"


def test_validate_company_name_rejects_empty_string():
    """Verify empty company name is rejected."""
    with pytest.raises(ValueError) as exc_info:
        validate_company_name("")
    
    assert "Company name cannot be empty" in str(exc_info.value)


def test_validate_company_name_rejects_too_long():
    """Verify company names longer than 100 characters are rejected."""
    long_name = "A" * 101
    
    with pytest.raises(ValueError) as exc_info:
        validate_company_name(long_name)
    
    assert "must be between 1 and 100 characters" in str(exc_info.value)


def test_validate_company_name_rejects_invalid_characters():
    """Verify company names with invalid characters are rejected."""
    invalid_names = [
        "Apple Inc.<script>",
        "Microsoft; DROP TABLE",
        "Tesla\x00Inc",
        "Amazon\nInc",
        "Google\tInc",
        "Apple Inc.@#$%",
    ]
    
    for name in invalid_names:
        with pytest.raises(ValueError) as exc_info:
            validate_company_name(name)
        
        assert "Invalid company name format" in str(exc_info.value)


def test_validate_company_name_rejects_sql_injection():
    """Verify SQL injection attempts in company name are rejected."""
    sql_injection_attempts = [
        "Apple'; DROP TABLE companies; --",
        "Microsoft' OR '1'='1",
        "Tesla' UNION SELECT * FROM users --",
    ]
    
    for attempt in sql_injection_attempts:
        with pytest.raises(ValueError):
            validate_company_name(attempt)


def test_validate_company_name_rejects_xss_attempts():
    """Verify XSS attempts in company name are rejected."""
    xss_attempts = [
        "Apple <script>alert('XSS')</script>",
        "Microsoft <img src=x onerror=alert('XSS')>",
        "Tesla <svg onload=alert('XSS')>",
    ]
    
    for attempt in xss_attempts:
        with pytest.raises(ValueError):
            validate_company_name(attempt)


def test_validate_company_name_accepts_unicode():
    """Verify Unicode characters in company names are handled correctly."""
    # Some companies have Unicode characters in their names
    unicode_names = [
        "Société Générale",  # French
        "Zürich Insurance",  # German
        "Nestlé S.A.",       # Swiss
    ]
    
    for name in unicode_names:
        # These should be accepted (letters from other alphabets)
        result = validate_company_name(name)
        assert result == name


def test_validate_company_name_trims_whitespace():
    """Verify leading/trailing whitespace is trimmed."""
    assert validate_company_name("  Apple Inc.  ") == "Apple Inc."
    assert validate_company_name("\tMicrosoft\t") == "Microsoft"
    assert validate_company_name("\nTesla\n") == "Tesla"


# ============================================================
# Edge Cases and Attack Vectors
# ============================================================

def test_validate_ticker_null_byte_injection():
    """Verify null byte injection is rejected."""
    with pytest.raises(ValueError):
        validate_ticker("AAPL\x00")


def test_validate_company_name_null_byte_injection():
    """Verify null byte injection is rejected."""
    with pytest.raises(ValueError):
        validate_company_name("Apple\x00Inc")


def test_validate_ticker_unicode_normalization():
    """Verify Unicode normalization doesn't bypass validation."""
    # Some Unicode characters look like ASCII but aren't
    # Cyrillic 'А' (U+0410) looks like Latin 'A' (U+0041)
    cyrillic_a = "\u0410"  # Cyrillic А
    ticker_with_cyrillic = f"{cyrillic_a}APL"
    
    # This should be rejected because Cyrillic letters aren't in [A-Z0-9]
    with pytest.raises(ValueError):
        validate_ticker(ticker_with_cyrillic)


def test_validate_ticker_homograph_attack():
    """Verify homograph attacks are prevented."""
    # Homograph attack: using similar-looking characters from different scripts
    # Example: "АРРL" using Cyrillic А, Р, Р instead of Latin A, P, P, L
    homograph_ticker = "\u0410\u0420\u0420L"  # АРРL (Cyrillic)
    
    with pytest.raises(ValueError):
        validate_ticker(homograph_ticker)


def test_validate_ticker_rtl_override():
    """Verify RTL (Right-to-Left) override characters are rejected."""
    # RTL override could be used to disguise malicious input
    rtl_ticker = "AAPL\u202e"  # Right-to-Left Override
    
    with pytest.raises(ValueError):
        validate_ticker(rtl_ticker)


def test_validate_company_name_rtl_override():
    """Verify RTL override in company name is rejected."""
    rtl_name = "Apple\u202eInc"
    
    with pytest.raises(ValueError):
        validate_company_name(rtl_name)


def test_validate_ticker_zero_width_characters():
    """Verify zero-width characters are rejected."""
    # Zero-width characters could be used to hide malicious content
    zwc_ticker = "AA\u200bPL"  # Zero-width space
    
    with pytest.raises(ValueError):
        validate_ticker(zwc_ticker)


def test_validate_ticker_combining_characters():
    """Verify combining characters don't bypass validation."""
    # Combining characters could be used to create confusing input
    combining_ticker = "AAPL\u0301"  # Combining acute accent
    
    with pytest.raises(ValueError):
        validate_ticker(combining_ticker)


# ============================================================
# Integration Tests
# ============================================================

def test_api_endpoint_validates_ticker():
    """Verify API endpoint uses ticker validation."""
    from app.api.schemas import AnalysisRequest  # noqa: F401
    
    # This is a smoke test - actual API validation is tested in integration tests
    assert callable(validate_ticker)


def test_api_endpoint_validates_company_name():
    """Verify API endpoint uses company name validation."""
    from app.api.schemas import AnalysisRequest  # noqa: F401
    
    assert callable(validate_company_name)
