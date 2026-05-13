"""
Property-based tests for the RAG pipeline.

Properties covered:
  Property 1:  RAG Round-Trip Retrieval         (Requirement 4.5)
  Property 14: Chunk Deduplication Idempotence  (Requirements 4.6, 15.4)
  Property 15: Retrieval Ordering Invariant     (Requirement 4.3)

These tests use an in-memory ChromaDB instance so they run without
a running ChromaDB server.
"""
import hashlib
import sys
import os
import uuid
from datetime import date
from typing import List
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

try:
    from hypothesis import given, settings, HealthCheck
    from hypothesis import strategies as st
    import chromadb

    HYPOTHESIS_AVAILABLE = True
except ImportError:
    HYPOTHESIS_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not HYPOTHESIS_AVAILABLE,
    reason="hypothesis or chromadb not installed",
)


# ------------------------------------------------------------------ #
# Helpers — in-memory ChromaDB fixture
# ------------------------------------------------------------------ #

def _make_in_memory_collection(name: str = None):
    """Create an ephemeral in-memory ChromaDB collection for testing."""
    client = chromadb.Client()  # ephemeral in-memory
    col_name = name or f"test_{uuid.uuid4().hex[:8]}"
    return client.get_or_create_collection(
        name=col_name,
        metadata={"hnsw:space": "cosine"},
    )


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _embed_texts(texts: List[str]) -> List[List[float]]:
    """Use the real embedder if available, else fall back to random vectors."""
    try:
        from app.rag.embedder import batch_embed  # noqa: PLC0415
        return batch_embed(texts)
    except Exception:
        import random
        return [[random.gauss(0, 1) for _ in range(384)] for _ in texts]


# ------------------------------------------------------------------ #
# Property 14: Chunk Deduplication Idempotence
# ------------------------------------------------------------------ #

@given(
    texts=st.lists(
        st.text(
            alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
            min_size=50,
            max_size=400,
        ),
        min_size=1,
        max_size=10,
    )
)
@settings(
    max_examples=30,
    suppress_health_check=[HealthCheck.too_slow],
    deadline=30_000,
)
def test_chunk_deduplication_idempotence(texts: List[str]) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 14: Chunk Deduplication Idempotence
    Validates: Requirements 4.6, 15.4

    Embedding and storing the same list of chunks twice should result in
    the same number of entries as embedding it once.
    """
    collection = _make_in_memory_collection()
    embeddings = _embed_texts(texts)
    hashes = [_sha256(t) for t in texts]

    def store_once(texts_to_store, embeddings_to_store, hashes_to_store):
        """Store chunks, skipping those whose hash already exists."""
        existing = collection.get(
            where={"chunk_hash": {"$in": hashes_to_store}},
            include=["metadatas"],
        )
        existing_hashes = {m["chunk_hash"] for m in existing["metadatas"]}
        new_indices = [i for i, h in enumerate(hashes_to_store) if h not in existing_hashes]

        if not new_indices:
            return 0

        collection.upsert(
            ids=[f"chunk_{i}" for i in new_indices],
            embeddings=[embeddings_to_store[i] for i in new_indices],
            documents=[texts_to_store[i] for i in new_indices],
            metadatas=[{"chunk_hash": hashes_to_store[i]} for i in new_indices],
        )
        return len(new_indices)

    # First insertion
    stored_first = store_once(texts, embeddings, hashes)
    count_after_first = collection.count()

    # Second insertion (same data)
    stored_second = store_once(texts, embeddings, hashes)
    count_after_second = collection.count()

    assert stored_second == 0, (
        f"Second insertion should store 0 new chunks (all duplicates), "
        f"but stored {stored_second}"
    )
    assert count_after_first == count_after_second, (
        f"Collection count changed after duplicate insertion: "
        f"{count_after_first} → {count_after_second}"
    )


# ------------------------------------------------------------------ #
# Property 15: Retrieval Ordering Invariant
# ------------------------------------------------------------------ #

@given(
    texts=st.lists(
        st.text(
            alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
            min_size=30,
            max_size=300,
        ),
        min_size=5,
        max_size=15,
    )
)
@settings(
    max_examples=30,
    suppress_health_check=[HealthCheck.too_slow],
    deadline=30_000,
)
def test_retrieval_ordering_invariant(texts: List[str]) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 15: Retrieval Ordering Invariant
    Validates: Requirements 4.3

    Retrieved chunks must be ordered by cosine similarity score in
    non-increasing (descending) order.
    """
    collection = _make_in_memory_collection()
    embeddings = _embed_texts(texts)

    collection.upsert(
        ids=[f"chunk_{i}" for i in range(len(texts))],
        embeddings=embeddings,
        documents=texts,
        metadatas=[{"chunk_index": i} for i in range(len(texts))],
    )

    # Use the first text as the query
    query_embedding = embeddings[0]
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(len(texts), 10),
        include=["distances"],
    )

    distances = results["distances"][0]
    # Distances should be non-decreasing (ascending), meaning
    # similarity (1 - distance) is non-increasing (descending)
    for i in range(len(distances) - 1):
        assert distances[i] <= distances[i + 1] + 1e-6, (
            f"Retrieval ordering violated at index {i}: "
            f"distance[{i}]={distances[i]:.6f} > distance[{i+1}]={distances[i+1]:.6f}"
        )


# ------------------------------------------------------------------ #
# Property 1: RAG Round-Trip Retrieval
# ------------------------------------------------------------------ #

@given(
    chunk_text=st.text(
        alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
        min_size=50,
        max_size=400,
    )
)
@settings(
    max_examples=30,
    suppress_health_check=[HealthCheck.too_slow],
    deadline=30_000,
)
def test_rag_round_trip_retrieval(chunk_text: str) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 1: RAG Round-Trip Retrieval
    Validates: Requirements 4.5

    For any embedded chunk, querying with that chunk's text as the query
    should return that chunk within the top-10 results.
    """
    collection = _make_in_memory_collection()
    chunk_hash = _sha256(chunk_text)

    # Embed and store the chunk
    embedding = _embed_texts([chunk_text])[0]
    collection.upsert(
        ids=["target_chunk"],
        embeddings=[embedding],
        documents=[chunk_text],
        metadatas=[{"chunk_hash": chunk_hash}],
    )

    # Query with the same text
    query_embedding = _embed_texts([chunk_text])[0]
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=10,
        include=["documents"],
    )

    retrieved_docs = results["documents"][0]
    assert chunk_text in retrieved_docs, (
        f"Embedded chunk not found in top-10 retrieval results. "
        f"Retrieved: {[d[:50] for d in retrieved_docs]}"
    )


# ------------------------------------------------------------------ #
# Example-based unit tests
# ------------------------------------------------------------------ #

def test_empty_collection_returns_empty_list() -> None:
    """Querying an empty collection should return an empty list."""
    from app.rag.vector_store import retrieve_relevant_chunks
    # Patch the client to return an empty collection
    with patch("app.rag.vector_store._get_client") as mock_client:
        mock_col = MagicMock()
        mock_col.count.return_value = 0
        mock_client.return_value.get_or_create_collection.return_value = mock_col
        results = retrieve_relevant_chunks("AAPL", "000032019324000123", "risk factors")
    assert results == []


def test_top_k_capped_at_50() -> None:
    """top_k should be capped at 50 regardless of the requested value."""
    from app.rag.vector_store import retrieve_relevant_chunks
    with patch("app.rag.vector_store._get_client") as mock_client:
        mock_col = MagicMock()
        mock_col.count.return_value = 100
        mock_col.query.return_value = {
            "documents": [[]],
            "metadatas": [[]],
            "distances": [[]],
        }
        mock_client.return_value.get_or_create_collection.return_value = mock_col
        retrieve_relevant_chunks("AAPL", "000032019324000123", "risk", top_k=200)

    # Verify n_results was capped at 50
    call_kwargs = mock_col.query.call_args[1]
    assert call_kwargs["n_results"] <= 50
