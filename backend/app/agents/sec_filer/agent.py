"""
SEC Filer Agent (Agent A) implementation.
"""

from typing import List, Optional
from datetime import datetime, date
import structlog

from app.agents.schemas import (
    AgentInput,
    SECFilingOutput,
    AgentError,
    FilingMetadataOut,
)
from app.rag.edgar_client import fetch_cik, get_recent_filings, fetch_filing_document
from app.rag.parser import parse_filing_sections
from app.rag.chunker import chunk_filing_text
from app.rag.vector_store import embed_and_store, retrieve_relevant_chunks, collection_exists
from app.agents.sec_filer.llm_extractor import extract_risk_factors
from app.core.llm_router import LLMRouter

logger = structlog.get_logger(__name__)


async def run_sec_filer(input_data: AgentInput) -> SECFilingOutput:
    """
    Run the SEC Filer Agent.
    
    Fetches SEC filings, embeds them in vector store if not already present,
    retrieves relevant chunks, and extracts risk factors using LLM.
    
    Args:
        input_data: Agent input with session_id, ticker, company_name
        
    Returns:
        SECFilingOutput with risk factors, warnings, concerns, and citations
    """
    started_at = datetime.utcnow()
    logger.info(
        "Starting SEC Filer Agent",
        session_id=input_data.session_id,
        ticker=input_data.ticker,
    )
    
    try:
        llm_router = LLMRouter()
        
        # Step 1: Fetch CIK for the ticker
        logger.info("Fetching CIK", ticker=input_data.ticker)
        cik = await fetch_cik(input_data.ticker)
        
        if not cik:
            logger.warning("CIK not found", ticker=input_data.ticker)
            return SECFilingOutput(
                agent_id="SEC_Filer",
                session_id=input_data.session_id,
                status="failed",
                started_at=started_at,
                completed_at=datetime.utcnow(),
                risk_factors=[],
                financial_warnings=[],
                regulatory_concerns=[],
                filing_metadata=None,
                citations=[],
                error=AgentError(
                    error_code="CIK_NOT_FOUND",
                    error_message=f"Could not find CIK for ticker {input_data.ticker}",
                    retry_count=0,
                    last_attempt_at=datetime.utcnow(),
                ),
            )
        
        # Step 2: Get recent 10-K and 10-Q filings
        logger.info("Fetching recent filings", ticker=input_data.ticker, cik=cik)
        filings = await get_recent_filings(cik, form_types=["10-K", "10-Q"])
        
        if not filings:
            logger.warning("No filings found", ticker=input_data.ticker, cik=cik)
            return SECFilingOutput(
                agent_id="SEC_Filer",
                session_id=input_data.session_id,
                status="failed",
                started_at=started_at,
                completed_at=datetime.utcnow(),
                risk_factors=[],
                financial_warnings=[],
                regulatory_concerns=[],
                filing_metadata=None,
                citations=[],
                error=AgentError(
                    error_code="NO_FILINGS",
                    error_message=f"No 10-K or 10-Q filings found for {input_data.ticker}",
                    retry_count=0,
                    last_attempt_at=datetime.utcnow(),
                ),
            )
        
        # Use the most recent filing
        filing = filings[0]
        logger.info(
            "Using filing",
            ticker=input_data.ticker,
            accession_number=filing.accession_number,
            form_type=filing.form_type,
            filing_date=filing.filing_date,
        )
        
        # Step 3: Check if filing is already embedded in ChromaDB
        # Remove dashes from accession number for collection name
        accession_clean = filing.accession_number.replace("-", "")
        already_embedded = collection_exists(input_data.ticker, accession_clean)
        
        if not already_embedded:
            logger.info(
                "Filing not yet embedded, fetching and processing",
                ticker=input_data.ticker,
                accession_number=filing.accession_number,
            )
            
            # Fetch filing document
            filing_html = await fetch_filing_document(cik, filing.accession_number)
            
            # Parse sections
            sections = parse_filing_sections(filing_html)
            logger.info(
                "Parsed filing sections",
                ticker=input_data.ticker,
                section_count=len(sections),
            )
            
            # Chunk all sections
            all_chunks = []
            for section in sections:
                chunks = chunk_filing_text(
                    text=section.text,
                    ticker=input_data.ticker,
                    section_title=section.section_title,
                )
                all_chunks.extend(chunks)
            
            logger.info(
                "Chunked filing",
                ticker=input_data.ticker,
                total_chunks=len(all_chunks),
            )
            
            # Embed and store in ChromaDB
            embed_and_store(
                chunks=all_chunks,
                accession_number=filing.accession_number,
                accession_number_clean=accession_clean,
                filing_date=filing.filing_date,
            )
            
            logger.info(
                "Embedded filing in vector store",
                ticker=input_data.ticker,
                accession_number=filing.accession_number,
            )
        else:
            logger.info(
                "Filing already embedded, skipping ingestion",
                ticker=input_data.ticker,
                accession_number=filing.accession_number,
            )
        
        # Step 4: Retrieve relevant chunks for risk analysis
        risk_query = "risk factors financial warnings regulatory concerns material risks business risks"
        
        retrieved_chunks = retrieve_relevant_chunks(
            ticker=input_data.ticker,
            accession_number_clean=accession_clean,
            query=risk_query,
            top_k=10,
        )
        
        logger.info(
            "Retrieved relevant chunks",
            ticker=input_data.ticker,
            chunk_count=len(retrieved_chunks),
        )
        
        # Step 5: Extract risk factors using LLM
        extraction_result = await extract_risk_factors(
            chunks=retrieved_chunks,
            ticker=input_data.ticker,
            session_id=input_data.session_id,
            llm_router=llm_router,
        )
        
        # Build filing metadata
        filing_metadata = FilingMetadataOut(
            ticker=input_data.ticker,
            form_type=filing.form_type,
            filing_date=filing.filing_date,
            accession_number=filing.accession_number,
            company_name=input_data.company_name,
        )
        
        completed_at = datetime.utcnow()
        
        logger.info(
            "SEC Filer Agent completed",
            session_id=input_data.session_id,
            ticker=input_data.ticker,
            risk_factor_count=len(extraction_result.risk_factors),
            duration_seconds=(completed_at - started_at).total_seconds(),
        )
        
        return SECFilingOutput(
            agent_id="SEC_Filer",
            session_id=input_data.session_id,
            status="completed",
            started_at=started_at,
            completed_at=completed_at,
            risk_factors=[
                {"title": rf.title, "description": rf.description, "severity": rf.severity}
                for rf in extraction_result.risk_factors
            ],
            financial_warnings=extraction_result.financial_warnings,
            regulatory_concerns=extraction_result.regulatory_concerns,
            filing_metadata=filing_metadata,
            citations=extraction_result.citations,
            error=None,
        )
        
    except Exception as e:
        logger.error(
            "SEC Filer Agent failed",
            session_id=input_data.session_id,
            ticker=input_data.ticker,
            error=str(e),
        )
        return SECFilingOutput(
            agent_id="SEC_Filer",
            session_id=input_data.session_id,
            status="failed",
            started_at=started_at,
            completed_at=datetime.utcnow(),
            risk_factors=[],
            financial_warnings=[],
            regulatory_concerns=[],
            filing_metadata=None,
            citations=[],
            error=AgentError(
                error_code="AGENT_ERROR",
                error_message=str(e),
                retry_count=0,
                last_attempt_at=datetime.utcnow(),
            ),
        )
