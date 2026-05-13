"""
Pydantic request/response schemas for the Analysis API.
"""
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.core.validation import validate_company_name, validate_ticker


class AnalysisRequest(BaseModel):
    """Request body for POST /api/v1/analysis."""

    ticker: str = Field(
        ...,
        min_length=1,
        max_length=10,
        description="Stock ticker symbol (uppercase alphanumeric, 1–10 chars)",
        examples=["AAPL", "MSFT", "TSLA"],
    )
    company_name: Optional[str] = Field(
        None,
        max_length=100,
        description="Optional company name (resolved from ticker if omitted)",
        examples=["Apple Inc.", "Microsoft Corporation"],
    )

    @field_validator("ticker", mode="before")
    @classmethod
    def normalise_ticker(cls, v: str) -> str:
        return validate_ticker(v)

    @field_validator("company_name", mode="before")
    @classmethod
    def normalise_company_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return validate_company_name(v)


class AnalysisInitiatedResponse(BaseModel):
    """Returned when a new analysis session is created (202 Accepted)."""

    session_id: str
    status: str = "pending"
    cached: bool = False
    stream_url: str
    report_url: str


class AnalysisCachedResponse(BaseModel):
    """Returned when a cached report is available (200 OK)."""

    session_id: str
    status: str = "completed"
    cached: bool = True
    cached_at: str
    report_url: str


class ErrorResponse(BaseModel):
    """Standard error response body."""

    error: str
    message: str
    field: Optional[str] = None
    retry_after: Optional[int] = None
