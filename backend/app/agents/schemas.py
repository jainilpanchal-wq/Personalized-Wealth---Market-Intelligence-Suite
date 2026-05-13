"""
Standard agent interface schemas (Requirement 19.1).

All agents implement the AgentInput / AgentOutput / AgentError contract.
The Orchestrator dispatches any registered agent through this uniform interface.

JSON Schema for AgentInput and AgentOutput is exported to docs/agent_interface_schema.json
by running: python -m app.agents.schemas
"""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


# ------------------------------------------------------------------ #
# Shared primitives
# ------------------------------------------------------------------ #

class Citation(BaseModel):
    """Traceable reference linking a claim to its source (Requirement 9.3)."""
    citation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    agent_name: str
    source_type: Literal["sec_filing", "news_article", "reddit_post", "market_data"]
    source_identifier: str          # URL, accession number, or ticker
    section_title: Optional[str] = None
    chunk_index: Optional[int] = None
    url: Optional[str] = None
    retrieval_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    claim_text: str
    content_hash: str               # SHA-256 of source content at retrieval time

    model_config = {"json_encoders": {datetime: lambda v: v.isoformat()}}


class AgentError(BaseModel):
    """Structured error payload returned by a failed agent (never raises)."""
    error_code: str                 # e.g. "TIMEOUT", "API_ERROR", "NOT_IMPLEMENTED"
    error_message: str
    retry_count: int = 0
    last_attempt_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


# ------------------------------------------------------------------ #
# Contradiction details (used by Critic Agent)
# ------------------------------------------------------------------ #

class ContradictionDetails(BaseModel):
    """Describes a detected divergence between sentiment and technical signals."""
    sentiment_signal: str           # e.g. "Bullish (score: 0.65)"
    technical_signal: str           # e.g. "Oversold RSI=28, Death Cross"
    divergence_description: str
    conflicting_data_points: List[str]
    interpretive_note: str
    revision_target: Literal["B", "C", "both"]


# ------------------------------------------------------------------ #
# Agent input / output base classes
# ------------------------------------------------------------------ #

class AgentInput(BaseModel):
    """Standard input contract for all agents (Requirement 19.1)."""
    session_id: str
    ticker: str
    company_name: str
    revision_context: Optional[ContradictionDetails] = None  # set during revision loop


class AgentOutput(BaseModel):
    """Standard output contract for all agents (Requirement 19.1)."""
    agent_id: str
    session_id: str
    status: Literal["completed", "failed"]
    started_at: datetime
    completed_at: datetime
    citations: List[Citation] = Field(default_factory=list)
    error: Optional[AgentError] = None

    model_config = {"json_encoders": {datetime: lambda v: v.isoformat()}}


# ------------------------------------------------------------------ #
# SEC Filer Agent (Agent A) schemas
# ------------------------------------------------------------------ #

class RiskFactor(BaseModel):
    title: str
    description: str
    severity: Literal["high", "medium", "low"]
    citation: Optional[Citation] = None


class FinancialWarning(BaseModel):
    title: str
    description: str
    citation: Optional[Citation] = None


class RegulatoryConcern(BaseModel):
    title: str
    description: str
    citation: Optional[Citation] = None


class FilingMetadataOut(BaseModel):
    ticker: str
    accession_number: str
    form_type: Literal["10-K", "10-Q"]
    filing_date: date
    company_name: str


class SECFilingOutput(AgentOutput):
    agent_id: Literal["SEC_Filer"] = "SEC_Filer"
    risk_factors: List[RiskFactor] = Field(default_factory=list)
    financial_warnings: List[FinancialWarning] = Field(default_factory=list)
    regulatory_concerns: List[RegulatoryConcern] = Field(default_factory=list)
    filing_metadata: Optional[FilingMetadataOut] = None


# ------------------------------------------------------------------ #
# Sentiment Analyst Agent (Agent B) schemas
# ------------------------------------------------------------------ #

class SentimentOutput(AgentOutput):
    agent_id: Literal["Sentiment_Analyst"] = "Sentiment_Analyst"
    news_sentiment_score: float = 0.0       # [-1.0, 1.0]
    reddit_sentiment_score: float = 0.0     # [-1.0, 1.0]
    aggregated_sentiment_score: float = 0.0 # [-1.0, 1.0]
    sentiment_classification: Literal["Bullish", "Bearish", "Neutral"] = "Neutral"
    confidence_score: float = 0.0           # [0.0, 1.0]
    trending_topics: List[str] = Field(default_factory=list)
    data_points_analyzed: int = 0


# ------------------------------------------------------------------ #
# Technical Analyst Agent (Agent C) schemas
# ------------------------------------------------------------------ #

class OHLCVBar(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int


class TechnicalSignal(BaseModel):
    signal_type: Literal[
        "golden_cross",
        "death_cross",
        "macd_bullish_crossover",
        "macd_bearish_crossover",
        "bb_upper_breach",
        "bb_lower_breach",
    ]
    detected_date: date
    description: str


class TechnicalIndicators(BaseModel):
    """Full time-series arrays for chart rendering (Requirement 6.5)."""
    dates: List[str]            # ISO date strings aligned with all series
    rsi_14: List[Optional[float]]
    macd_line: List[Optional[float]]
    macd_signal: List[Optional[float]]
    macd_histogram: List[Optional[float]]
    bb_upper: List[Optional[float]]
    bb_middle: List[Optional[float]]
    bb_lower: List[Optional[float]]
    sma_50: List[Optional[float]]
    sma_200: List[Optional[float]]
    momentum_14: List[Optional[float]]


class TechnicalOutput(AgentOutput):
    agent_id: Literal["Technical_Analyst"] = "Technical_Analyst"
    ohlcv_data: List[OHLCVBar] = Field(default_factory=list)
    indicators: Optional[TechnicalIndicators] = None
    signals: List[TechnicalSignal] = Field(default_factory=list)
    rsi_classification: Literal["Overbought", "Oversold", "Neutral"] = "Neutral"
    current_rsi: Optional[float] = None
    interpretation: str = ""


# ------------------------------------------------------------------ #
# Critic Agent (Agent D) schemas
# ------------------------------------------------------------------ #

class CriticOutput(AgentOutput):
    agent_id: Literal["Critic"] = "Critic"
    contradiction_detected: bool = False
    contradiction_details: Optional[ContradictionDetails] = None
    revision_iterations: int = 0
    final_interpretation: str = ""
    validation_status: Literal[
        "consistent", "contradictory_resolved", "contradictory_unresolved"
    ] = "consistent"


# ------------------------------------------------------------------ #
# AI Summary
# ------------------------------------------------------------------ #

class AISummary(BaseModel):
    overall_signal: str = ""
    investment_signal_label: Literal["BUY", "SELL", "HOLD", "INSUFFICIENT_DATA"] = "INSUFFICIENT_DATA"
    key_risk_factors: List[str] = Field(default_factory=list)
    sentiment_overview: str = ""
    technical_trend_summary: str = ""
    contradiction_notes: Optional[str] = None
    citations: List[str] = Field(default_factory=list)  # citation_ids


# ------------------------------------------------------------------ #
# Deep Dive Report (top-level output)
# ------------------------------------------------------------------ #

class DeepDiveReport(BaseModel):
    session_id: str
    ticker: str
    company_name: str
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    cached: bool = False
    summary: Optional[AISummary] = None
    sec_analysis: Optional[SECFilingOutput] = None
    sentiment_analysis: Optional[SentimentOutput] = None
    technical_analysis: Optional[TechnicalOutput] = None
    critic_report: Optional[CriticOutput] = None
    error_sections: List[str] = Field(default_factory=list)

    model_config = {"json_encoders": {datetime: lambda v: v.isoformat(), date: lambda v: v.isoformat()}}


# ------------------------------------------------------------------ #
# Streaming event schema (Requirement 11.3)
# ------------------------------------------------------------------ #

class StreamingEvent(BaseModel):
    event_type: Literal[
        "agent_started",
        "agent_completed",
        "agent_failed",
        "report_ready",
        "error",
    ]
    agent_id: Optional[str] = None
    session_id: str
    status: str
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    sequence_number: int
    progress_pct: int               # 0–100
    payload: Optional[Dict[str, Any]] = None
    message: Optional[str] = None

    model_config = {"json_encoders": {datetime: lambda v: v.isoformat()}}


# ------------------------------------------------------------------ #
# Progress percentage map
# ------------------------------------------------------------------ #

AGENT_PROGRESS_MAP: Dict[str, Dict[str, int]] = {
    "SEC_Filer":          {"started": 10, "completed": 25},
    "Sentiment_Analyst":  {"started": 10, "completed": 40},
    "Technical_Analyst":  {"started": 10, "completed": 55},
    "Critic":             {"started": 55, "completed": 80},
    "summary":            {"started": 80, "completed": 100},
}


# ------------------------------------------------------------------ #
# JSON Schema export (Requirement 19.4)
# ------------------------------------------------------------------ #

def export_agent_interface_schema(output_path: str = "docs/agent_interface_schema.json") -> None:
    """Export AgentInput and AgentOutput JSON Schemas to a file."""
    import os
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    schema = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "AgentInterface",
        "description": "Standard input/output contract for all agents (Requirement 19.1)",
        "definitions": {
            "AgentInput": AgentInput.model_json_schema(),
            "AgentOutput": AgentOutput.model_json_schema(),
            "AgentError": AgentError.model_json_schema(),
            "Citation": Citation.model_json_schema(),
            "ContradictionDetails": ContradictionDetails.model_json_schema(),
            "StreamingEvent": StreamingEvent.model_json_schema(),
        },
    }
    with open(output_path, "w") as f:
        json.dump(schema, f, indent=2)
    print(f"Agent interface schema exported to {output_path}")


if __name__ == "__main__":
    export_agent_interface_schema()
