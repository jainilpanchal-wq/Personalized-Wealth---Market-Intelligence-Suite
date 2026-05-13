"""
LLM-based extraction of risk factors from SEC filing chunks.
"""

from typing import List, Dict, Any
import json
from datetime import datetime
import structlog

from app.agents.schemas import Citation
from app.rag.vector_store import RetrievedChunk
from app.rag.citation_mapper import create_sec_citation
from app.core.llm_router import LLMRouter
from app.core.security import sanitize_chunk_for_llm

logger = structlog.get_logger(__name__)


class RiskFactor:
    """Extracted risk factor from SEC filing."""
    
    def __init__(self, title: str, description: str, severity: str):
        self.title = title
        self.description = description
        self.severity = severity  # "high", "medium", or "low"
    
    def to_dict(self) -> Dict[str, str]:
        return {
            "title": self.title,
            "description": self.description,
            "severity": self.severity,
        }


class SECExtractionResult:
    """Result of SEC filing extraction."""
    
    def __init__(
        self,
        risk_factors: List[RiskFactor],
        financial_warnings: List[str],
        regulatory_concerns: List[str],
        citations: List[Citation],
    ):
        self.risk_factors = risk_factors
        self.financial_warnings = financial_warnings
        self.regulatory_concerns = regulatory_concerns
        self.citations = citations


async def extract_risk_factors(
    chunks: List[RetrievedChunk],
    ticker: str,
    session_id: str,
    llm_router: LLMRouter,
) -> SECExtractionResult:
    """
    Extract risk factors, financial warnings, and regulatory concerns from SEC filing chunks.
    
    Uses LLM to analyze retrieved chunks and extract structured information.
    Never interpolates user input into system prompts.
    
    Args:
        chunks: Retrieved chunks from vector store
        ticker: Stock ticker symbol
        session_id: Analysis session ID
        llm_router: LLM router instance
        
    Returns:
        SECExtractionResult with extracted information and citations
    """
    logger.info(
        "Extracting risk factors from SEC filings",
        ticker=ticker,
        session_id=session_id,
        chunk_count=len(chunks),
    )
    
    if not chunks:
        logger.warning("No chunks provided for extraction", ticker=ticker)
        return SECExtractionResult(
            risk_factors=[],
            financial_warnings=[],
            regulatory_concerns=[],
            citations=[],
        )
    
    # Sanitize chunks before LLM processing
    sanitized_chunks = []
    for chunk in chunks:
        sanitized_text = sanitize_chunk_for_llm(chunk.text, max_length=2000)
        sanitized_chunks.append({
            "text": sanitized_text,
            "section": chunk.metadata.get("section_title", "Unknown"),
            "chunk_index": chunk.metadata.get("chunk_index", 0),
        })
    
    # Build system prompt (no user input interpolation)
    system_prompt = """You are a financial analyst extracting risk information from SEC filings.

Your task is to analyze the provided filing excerpts and extract:
1. Risk factors (with title, description, and severity: high/medium/low)
2. Financial warnings (specific statements about financial concerns)
3. Regulatory concerns (mentions of regulatory issues or compliance risks)

CRITICAL GROUNDING RULES:
- Only extract information that is explicitly stated in the provided text
- Do not infer, speculate, or add information not present in the source
- If a claim cannot be directly traced to the source text, do not include it
- Quote or paraphrase directly from the source material

Return your response as a JSON object with this exact structure:
{
  "risk_factors": [
    {"title": "Risk title", "description": "Description from filing", "severity": "high|medium|low"}
  ],
  "financial_warnings": ["Warning statement 1", "Warning statement 2"],
  "regulatory_concerns": ["Concern 1", "Concern 2"]
}

Severity guidelines:
- high: Material risks that could significantly impact business operations or financial results
- medium: Notable risks that require monitoring but are not immediately critical
- low: Minor risks or standard industry disclosures"""

    # Build user message with structured data (ticker passed as data, not in prompt)
    user_message = {
        "ticker": ticker,
        "filing_excerpts": sanitized_chunks,
        "instruction": "Extract risk factors, financial warnings, and regulatory concerns from these SEC filing excerpts. Return only valid JSON.",
    }
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_message)},
    ]
    
    try:
        # Call LLM with extraction task
        response = await llm_router.complete(
            model_task="extraction",
            messages=messages,
        )
        
        # Parse JSON response
        extracted_data = json.loads(response)
        
        # Validate structure
        if not isinstance(extracted_data, dict):
            raise ValueError("LLM response is not a JSON object")
        
        # Extract risk factors
        risk_factors = []
        for rf_data in extracted_data.get("risk_factors", []):
            if isinstance(rf_data, dict):
                risk_factors.append(RiskFactor(
                    title=rf_data.get("title", "Unknown Risk"),
                    description=rf_data.get("description", ""),
                    severity=rf_data.get("severity", "medium"),
                ))
        
        # Extract financial warnings
        financial_warnings = [
            str(w) for w in extracted_data.get("financial_warnings", [])
            if isinstance(w, str)
        ]
        
        # Extract regulatory concerns
        regulatory_concerns = [
            str(c) for c in extracted_data.get("regulatory_concerns", [])
            if isinstance(c, str)
        ]
        
        # Build citations for each extracted claim
        citations = []
        for chunk in chunks:
            # Create citation for each chunk used
            citation = create_sec_citation(
                chunk=chunk,
                session_id=session_id,
                claim_text=chunk.text[:200],  # First 200 chars as claim preview
            )
            citations.append(citation)
        
        logger.info(
            "SEC extraction completed",
            ticker=ticker,
            session_id=session_id,
            risk_factor_count=len(risk_factors),
            financial_warning_count=len(financial_warnings),
            regulatory_concern_count=len(regulatory_concerns),
            citation_count=len(citations),
        )
        
        return SECExtractionResult(
            risk_factors=risk_factors,
            financial_warnings=financial_warnings,
            regulatory_concerns=regulatory_concerns,
            citations=citations,
        )
        
    except json.JSONDecodeError as e:
        logger.error(
            "Failed to parse LLM extraction response",
            ticker=ticker,
            error=str(e),
            response_preview=response[:200] if 'response' in locals() else None,
        )
        # Return empty result on parse failure
        return SECExtractionResult(
            risk_factors=[],
            financial_warnings=[],
            regulatory_concerns=[],
            citations=[],
        )
    
    except Exception as e:
        logger.error(
            "SEC extraction failed",
            ticker=ticker,
            session_id=session_id,
            error=str(e),
        )
        # Return empty result on failure
        return SECExtractionResult(
            risk_factors=[],
            financial_warnings=[],
            regulatory_concerns=[],
            citations=[],
        )
