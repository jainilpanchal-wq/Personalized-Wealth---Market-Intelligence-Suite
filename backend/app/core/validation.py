"""
Input validation for user-supplied ticker symbols and company names.

All validation is strict allowlist-based to prevent injection attacks.
User input is NEVER interpolated into LLM prompts or SQL queries directly —
it is always passed through these validators first.
"""
import re

TICKER_PATTERN = re.compile(r"^[A-Z0-9]{1,10}$")
COMPANY_NAME_PATTERN = re.compile(r"^[A-Za-z0-9 .,&'\-]{1,100}$")


class ValidationError(ValueError):
    """Raised when user-supplied input fails validation."""

    def __init__(self, field: str, message: str) -> None:
        self.field = field
        self.message = message
        super().__init__(message)


def validate_ticker(ticker: str) -> str:
    """
    Validate and normalise a stock ticker symbol.

    Rules:
    - Uppercase alphanumeric characters only
    - 1–10 characters
    - Leading/trailing whitespace is stripped before validation

    Returns the normalised (uppercased, stripped) ticker on success.
    Raises ValidationError on failure.
    """
    if not isinstance(ticker, str):
        raise ValidationError("ticker", "Ticker must be a string.")

    normalised = ticker.strip().upper()

    if not normalised:
        raise ValidationError("ticker", "Ticker symbol cannot be empty.")

    if not TICKER_PATTERN.match(normalised):
        raise ValidationError(
            "ticker",
            f"Invalid ticker format: {ticker!r}. "
            "Ticker must be 1–10 uppercase alphanumeric characters (e.g. AAPL, MSFT).",
        )

    return normalised


def validate_company_name(name: str) -> str:
    """
    Validate and normalise a company name.

    Rules:
    - Letters, digits, spaces, and the characters: . , & ' -
    - 1–100 characters
    - Leading/trailing whitespace is stripped

    Returns the normalised name on success.
    Raises ValidationError on failure.
    """
    if not isinstance(name, str):
        raise ValidationError("company_name", "Company name must be a string.")

    normalised = name.strip()

    if not normalised:
        raise ValidationError("company_name", "Company name cannot be empty.")

    if not COMPANY_NAME_PATTERN.match(normalised):
        raise ValidationError(
            "company_name",
            f"Invalid company name format: {name!r}. "
            "Only letters, digits, spaces, and . , & ' - are allowed (max 100 chars).",
        )

    return normalised
