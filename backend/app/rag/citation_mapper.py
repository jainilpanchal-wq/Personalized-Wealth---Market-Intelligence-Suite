"""
Citation mapper for the RAG pipeline.

Maps retrieved ChromaDB chunks back to their source SEC filing documents,
producing Citation objects that satisfy Requirements 9.2 and 9.3:
  - source_type:          "sec_filing"
  - source_identifier:    accession number (with dashes)
  - section_title:        filing section heading
  - chunk_index:          position within the section
  - url:                  public EDGAR URL for the filing
  - retrieval_timestamp:  UTC datetime of retrieval
  - claim_text:           the claim this citation supports
  - content_hash:         SHA-256 of the source chunk text at retrieval time
"""
import hashlib
import uuid
from datetime import datetime, timezone
from typing import Optional

from app.rag.vector_store import RetrievedChunk


# ------------------------------------------------------------------ #
# Citation data class
# (Full Pydantic model defined in app/agents/schemas.py — Phase 3)
# ------------------------------------------------------------------ #

class Citation:
    """
    Lightweight citation object produced by the RAG pipeline.
    Converted to the full Pydantic Citation model in Phase 3.
    """
    __slots__ = (
        "citation_id",
        "session_id",
        "agent_name",
        "source_type",
        "source_identifier",
        "section_title",
        "chunk_index",
        "url",
        "retrieval_timestamp",
        "claim_text",
        "content_hash",
    )

    def __init__(
        self,
        session_id: str,
        agent_name: str,
        source_type: str,
        source_identifier: str,
        claim_text: str,
        content_hash: str,
        section_title: Optional[str] = None,
        chunk_index: Optional[int] = None,
        url: Optional[str] = None,
    ) -> None:
        self.citation_id = str(uuid.uuid4())
        self.session_id = session_id
        self.agent_name = agent_name
        self.source_type = source_type
        self.source_identifier = source_identifier
        self.section_title = section_title
        self.chunk_index = chunk_index
        self.url = url
        self.retrieval_timestamp = datetime.now(timezone.utc)
        self.claim_text = claim_text
        self.content_hash = content_hash

    def to_dict(self) -> dict:
        return {
            "citation_id": self.citation_id,
            "session_id": self.session_id,
            "agent_name": self.agent_name,
            "source_type": self.source_type,
            "source_identifier": self.source_identifier,
            "section_title": self.section_title,
            "chunk_index": self.chunk_index,
            "url": self.url,
            "retrieval_timestamp": self.retrieval_timestamp.isoformat(),
            "claim_text": self.claim_text,
            "content_hash": self.content_hash,
        }


# ------------------------------------------------------------------ #
# Public API
# ------------------------------------------------------------------ #

def create_sec_citation(
    chunk: RetrievedChunk,
    session_id: str,
    claim_text: str,
    cik: Optional[str] = None,
) -> Citation:
    """
    Build a Citation from a retrieved SEC filing chunk.

    Args:
        chunk:       The RetrievedChunk from ChromaDB.
        session_id:  The current analysis session ID.
        claim_text:  The specific claim this citation supports.
        cik:         Optional CIK for building the public EDGAR URL.

    Returns a Citation with source_type="sec_filing".
    """
    meta = chunk.metadata
    accession_number = meta.get("accession_number", "")
    section_title = meta.get("section_title")
    chunk_index = meta.get("chunk_index")

    # Build public EDGAR URL if CIK is available
    url: Optional[str] = None
    if cik and accession_number:
        url = build_edgar_url(cik, accession_number)

    # Hash the source content at retrieval time for integrity verification
    content_hash = hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()

    return Citation(
        session_id=session_id,
        agent_name="SEC_Filer",
        source_type="sec_filing",
        source_identifier=accession_number,
        claim_text=claim_text,
        content_hash=content_hash,
        section_title=section_title,
        chunk_index=chunk_index,
        url=url,
    )


def build_edgar_url(cik: str, accession_number: str) -> str:
    """
    Build the public SEC EDGAR URL for a filing document.

    Format:
      https://www.sec.gov/Archives/edgar/data/{CIK_INT}/{ACCESSION_CLEAN}/

    Args:
        cik:              Zero-padded 10-digit CIK.
        accession_number: Accession number with dashes (e.g. "0000320193-24-000123").

    Returns the EDGAR archive URL for the filing index.
    """
    cik_int = str(int(cik))  # Remove leading zeros
    accession_clean = accession_number.replace("-", "")
    return (
        f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_clean}/"
    )
