"""
SEC EDGAR API client.

Uses the free public EDGAR REST API (https://data.sec.gov) to:
  1. Resolve a ticker symbol to a CIK number
  2. Fetch the most recent 10-K and 10-Q filing metadata
  3. Download the full filing document HTML

All HTTP calls go through safe_http_get() (SSRF allowlist enforced).
Retry logic is applied to every external call.

EDGAR rate limit guidance: ≤10 requests/second, identify with User-Agent.
"""
import asyncio
import re
from dataclasses import dataclass
from datetime import date
from typing import List, Optional

import aiohttp
import structlog

from app.core.config import get_settings
from app.core.retry import with_retry
from app.core.security import safe_http_get

logger = structlog.get_logger(__name__)
settings = get_settings()

# EDGAR base URLs
EDGAR_DATA_URL = "https://data.sec.gov"
EDGAR_ARCHIVES_URL = "https://www.sec.gov/Archives/edgar/data"
EDGAR_COMPANY_TICKERS_URL = "https://data.sec.gov/submissions"

# Identify ourselves to EDGAR as required by their terms of service
EDGAR_USER_AGENT = "WealthIntelSuite/1.0 contact@example.com"

# Timeout for individual EDGAR HTTP requests
EDGAR_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)


@dataclass
class FilingMetadata:
    """Metadata for a single SEC filing."""
    ticker: str
    cik: str
    accession_number: str          # e.g. "0000320193-24-000123"
    accession_number_clean: str    # e.g. "000032019324000123" (no dashes)
    form_type: str                 # "10-K" or "10-Q"
    filing_date: date
    primary_document: str          # filename of the primary document


def _normalise_cik(cik: str) -> str:
    """Zero-pad CIK to 10 digits as required by EDGAR."""
    return cik.strip().lstrip("0").zfill(10)


def _clean_accession(accession: str) -> str:
    """Remove dashes from accession number for URL construction."""
    return accession.replace("-", "")


async def _get_session() -> aiohttp.ClientSession:
    """Create an aiohttp session with EDGAR-required User-Agent header."""
    # Use a browser-like User-Agent to avoid EDGAR rate limiting
    # EDGAR requires identification per their terms of service
    connector = aiohttp.TCPConnector(ssl=False)
    return aiohttp.ClientSession(
        headers={
            "User-Agent": EDGAR_USER_AGENT,
            "Accept": "application/json, text/html, */*",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        },
        timeout=EDGAR_REQUEST_TIMEOUT,
        connector=connector,
    )


@with_retry(max_retries=3, base_delay=1.0, retryable_exceptions=(aiohttp.ClientError, asyncio.TimeoutError))
async def fetch_cik(ticker: str) -> str:
    """
    Resolve a ticker symbol to its SEC CIK number.

    Uses the EDGAR company_tickers.json endpoint which maps tickers to CIKs.
    Returns the zero-padded 10-digit CIK string.
    Raises ValueError if the ticker is not found.
    """
    url = f"{EDGAR_DATA_URL}/submissions/CIK{ticker.upper()}.json"

    await asyncio.sleep(0.2)  # Respect EDGAR rate limit (≤10 req/s)
    async with await _get_session() as session:
        try:
            resp = await safe_http_get(url, session)
            if resp.status == 200:
                data = await resp.json(content_type=None)
                cik_raw = str(data.get("cik", ""))
                if cik_raw:
                    cik = _normalise_cik(cik_raw)
                    logger.info("cik_resolved", ticker=ticker, cik=cik)
                    return cik
        except Exception:
            pass

    # Fallback: search the company_tickers.json bulk file
    url_bulk = f"{EDGAR_DATA_URL}/submissions/company_tickers.json"
    async with await _get_session() as session:
        resp = await safe_http_get(url_bulk, session)
        if resp.status != 200:
            raise ValueError(f"EDGAR company_tickers.json returned HTTP {resp.status}")

        data = await resp.json(content_type=None)
        ticker_upper = ticker.upper()

        for _idx, entry in data.items():
            if entry.get("ticker", "").upper() == ticker_upper:
                cik = _normalise_cik(str(entry["cik_str"]))
                logger.info("cik_resolved_bulk", ticker=ticker, cik=cik)
                return cik

    raise ValueError(
        f"Ticker {ticker!r} not found in SEC EDGAR. "
        "Verify the ticker symbol is correct and the company is publicly listed."
    )


@with_retry(max_retries=3, base_delay=1.0, retryable_exceptions=(aiohttp.ClientError, asyncio.TimeoutError))
async def get_recent_filings(
    cik: str,
    form_types: Optional[List[str]] = None,
    max_per_type: int = 1,
) -> List[FilingMetadata]:
    """
    Fetch the most recent filings of the specified form types for a CIK.

    Args:
        cik:          Zero-padded 10-digit CIK.
        form_types:   List of form types to retrieve (default: ["10-K", "10-Q"]).
        max_per_type: Maximum number of filings to return per form type.

    Returns a list of FilingMetadata sorted by filing_date descending.
    """
    if form_types is None:
        form_types = ["10-K", "10-Q"]

    url = f"{EDGAR_DATA_URL}/submissions/CIK{cik}.json"

    async with await _get_session() as session:
        resp = await safe_http_get(url, session)
        if resp.status != 200:
            raise ValueError(f"EDGAR submissions endpoint returned HTTP {resp.status} for CIK {cik}")

        data = await resp.json(content_type=None)

    ticker = data.get("tickers", ["UNKNOWN"])[0] if data.get("tickers") else "UNKNOWN"
    recent = data.get("filings", {}).get("recent", {})

    forms = recent.get("form", [])
    accessions = recent.get("accessionNumber", [])
    filing_dates = recent.get("filingDate", [])
    primary_docs = recent.get("primaryDocument", [])

    results: List[FilingMetadata] = []
    counts: dict[str, int] = {ft: 0 for ft in form_types}

    for form, accession, filing_date_str, primary_doc in zip(
        forms, accessions, filing_dates, primary_docs
    ):
        if form not in form_types:
            continue
        if counts[form] >= max_per_type:
            continue

        try:
            filing_date = date.fromisoformat(filing_date_str)
        except ValueError:
            continue

        results.append(
            FilingMetadata(
                ticker=ticker,
                cik=cik,
                accession_number=accession,
                accession_number_clean=_clean_accession(accession),
                form_type=form,
                filing_date=filing_date,
                primary_document=primary_doc,
            )
        )
        counts[form] += 1

        if all(v >= max_per_type for v in counts.values()):
            break

    logger.info(
        "filings_fetched",
        cik=cik,
        ticker=ticker,
        count=len(results),
        form_types=form_types,
    )
    return results


@with_retry(max_retries=3, base_delay=1.0, retryable_exceptions=(aiohttp.ClientError, asyncio.TimeoutError))
async def fetch_filing_document(filing: FilingMetadata) -> str:
    """
    Download the primary HTML document for a filing.

    Returns the raw HTML string.
    Raises ValueError if the document cannot be retrieved.
    """
    # EDGAR archive URL pattern:
    # https://www.sec.gov/Archives/edgar/data/{CIK}/{accession_clean}/{primary_doc}
    cik_int = str(int(filing.cik))  # Remove leading zeros for archive path
    url = (
        f"{EDGAR_ARCHIVES_URL}/{cik_int}"
        f"/{filing.accession_number_clean}"
        f"/{filing.primary_document}"
    )

    async with await _get_session() as session:
        resp = await safe_http_get(url, session)
        if resp.status != 200:
            raise ValueError(
                f"Failed to fetch filing document: HTTP {resp.status} for {url}"
            )
        html = await resp.text(encoding="utf-8", errors="replace")

    logger.info(
        "filing_document_fetched",
        ticker=filing.ticker,
        form_type=filing.form_type,
        accession=filing.accession_number,
        size_bytes=len(html),
    )
    return html
