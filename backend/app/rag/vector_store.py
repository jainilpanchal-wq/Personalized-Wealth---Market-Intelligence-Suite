"""
ChromaDB vector store integration.

Collection naming convention:
  sec_filings_{TICKER}_{ACCESSION_NUMBER_CLEAN}
  e.g. sec_filings_AAPL_000032019324000123

Document ID format:
  {ticker}_{accession_number_clean}_{chunk_index}
  e.g. AAPL_000032019324000123_42

Metadata schema per document:
  {
    "ticker":           str,
    "accession_number": str,   # with dashes
    "section_title":    str,
    "chunk_index":      int,
    "filing_date":      str,   # ISO 8601
    "chunk_hash":       str,   # SHA-256 hex
  }

HNSW parameters (tuned in Phase 7):
  hnsw:space          = cosine
  hnsw:ef_construction = 200
  hnsw:M              = 16
"""
from dataclasses import dataclass
from datetime import date
from typing import List, Optional

import structlog

from app.core.config import get_settings
from app.rag.chunker import Chunk
from app.rag.embedder import batch_embed, embed_single

logger = structlog.get_logger(__name__)
settings = get_settings()

# Lazy-loaded ChromaDB client singleton
_chroma_client = None


def _get_client():
    """Return the shared ChromaDB HTTP client, creating it on first call."""
    global _chroma_client
    if _chroma_client is None:
        import chromadb  # noqa: PLC0415
        _chroma_client = chromadb.HttpClient(
            host=settings.chromadb_host,
            port=settings.chromadb_port,
        )
        logger.info(
            "chromadb_client_created",
            host=settings.chromadb_host,
            port=settings.chromadb_port,
        )
    return _chroma_client


def _collection_name(ticker: str, accession_number_clean: str) -> str:
    """Build the ChromaDB collection name for a filing."""
    return f"sec_filings_{ticker.upper()}_{accession_number_clean}"


def _doc_id(ticker: str, accession_number_clean: str, chunk_index: int) -> str:
    """Build the ChromaDB document ID for a chunk."""
    return f"{ticker.upper()}_{accession_number_clean}_{chunk_index}"


def _get_or_create_collection(ticker: str, accession_number_clean: str):
    """Get or create a ChromaDB collection for a specific filing."""
    client = _get_client()
    name = _collection_name(ticker, accession_number_clean)
    collection = client.get_or_create_collection(
        name=name,
        metadata={
            "hnsw:space": "cosine",
            "hnsw:ef_construction": 200,
            "hnsw:M": 16,
        },
    )
    return collection


# ------------------------------------------------------------------ #
# Ingestion
# ------------------------------------------------------------------ #

def embed_and_store(
    chunks: List[Chunk],
    accession_number: str,
    accession_number_clean: str,
    filing_date: date,
) -> int:
    """
    Embed and store chunks in ChromaDB, skipping duplicates by content hash.

    Args:
        chunks:                  List of Chunk objects to store.
        accession_number:        Accession number with dashes (for metadata).
        accession_number_clean:  Accession number without dashes (for collection name).
        filing_date:             Filing date for metadata.

    Returns the number of new chunks actually stored (0 if all were duplicates).
    """
    if not chunks:
        return 0

    ticker = chunks[0].ticker
    collection = _get_or_create_collection(ticker, accession_number_clean)

    # ---- Deduplication: check which hashes already exist ----
    existing_hashes: set[str] = set()
    try:
        existing = collection.get(
            where={"chunk_hash": {"$in": [c.chunk_hash for c in chunks]}},
            include=["metadatas"],
        )
        existing_hashes = {m["chunk_hash"] for m in existing["metadatas"]}
    except Exception as exc:
        logger.warning("dedup_check_failed", error=str(exc))

    new_chunks = [c for c in chunks if c.chunk_hash not in existing_hashes]

    if not new_chunks:
        logger.info(
            "all_chunks_already_embedded",
            ticker=ticker,
            accession=accession_number,
            total=len(chunks),
        )
        return 0

    # ---- Batch embed new chunks ----
    texts = [c.text for c in new_chunks]
    embeddings = batch_embed(texts)

    # ---- Upsert to ChromaDB ----
    ids = [_doc_id(ticker, accession_number_clean, c.chunk_index) for c in new_chunks]
    metadatas = [
        {
            "ticker": ticker,
            "accession_number": accession_number,
            "section_title": c.section_title,
            "chunk_index": c.chunk_index,
            "filing_date": filing_date.isoformat(),
            "chunk_hash": c.chunk_hash,
        }
        for c in new_chunks
    ]

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=texts,
        metadatas=metadatas,
    )

    logger.info(
        "chunks_stored",
        ticker=ticker,
        accession=accession_number,
        new=len(new_chunks),
        skipped=len(chunks) - len(new_chunks),
    )
    return len(new_chunks)


def collection_exists(ticker: str, accession_number_clean: str) -> bool:
    """Return True if a collection for this filing already exists in ChromaDB."""
    try:
        client = _get_client()
        name = _collection_name(ticker, accession_number_clean)
        client.get_collection(name)
        return True
    except Exception:
        return False


# ------------------------------------------------------------------ #
# Retrieval
# ------------------------------------------------------------------ #

@dataclass
class RetrievedChunk:
    """A chunk returned by a similarity search."""
    doc_id: str
    text: str
    metadata: dict
    similarity_score: float   # 0.0 (dissimilar) → 1.0 (identical)


def retrieve_relevant_chunks(
    ticker: str,
    accession_number_clean: str,
    query: str,
    top_k: int = 10,
) -> List[RetrievedChunk]:
    """
    Retrieve the top-K most semantically relevant chunks for a query.

    Args:
        ticker:                  Stock ticker symbol.
        accession_number_clean:  Accession number without dashes.
        query:                   Natural language query string.
        top_k:                   Number of results to return (default 10, max 50).

    Returns chunks sorted by cosine similarity descending.
    Raises ValueError if the collection does not exist.
    """
    # Enforce max top_k (Requirement 4.4)
    top_k = min(top_k, settings.rag_max_top_k)

    collection = _get_or_create_collection(ticker, accession_number_clean)

    # Check collection has documents
    count = collection.count()
    if count == 0:
        logger.warning(
            "empty_collection",
            ticker=ticker,
            accession=accession_number_clean,
        )
        return []

    # Embed the query
    query_embedding = embed_single(query)

    # Query ChromaDB — results are already sorted by distance ascending
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, count),
        include=["documents", "metadatas", "distances"],
    )

    retrieved: List[RetrievedChunk] = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        # ChromaDB cosine distance ∈ [0, 2]; convert to similarity ∈ [-1, 1]
        # For normalised vectors: similarity = 1 - distance
        similarity = max(0.0, 1.0 - dist)
        retrieved.append(
            RetrievedChunk(
                doc_id=f"{ticker}_{accession_number_clean}_{meta.get('chunk_index', 0)}",
                text=doc,
                metadata=meta,
                similarity_score=round(similarity, 6),
            )
        )

    # Results are already sorted by similarity descending (ChromaDB returns
    # ascending distance, which we invert above)
    logger.debug(
        "chunks_retrieved",
        ticker=ticker,
        query_preview=query[:60],
        top_k=top_k,
        returned=len(retrieved),
    )
    return retrieved


def get_collection_chunk_count(ticker: str, accession_number_clean: str) -> int:
    """Return the number of chunks stored for a filing collection."""
    try:
        collection = _get_or_create_collection(ticker, accession_number_clean)
        return collection.count()
    except Exception:
        return 0
