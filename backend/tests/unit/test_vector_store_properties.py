"""
Property-based tests for vector store operations.

Tests Property 19 from the design document.
"""

import pytest
from hypothesis import given, settings, strategies as st
from datetime import date

from app.rag.chunker import Chunk
from app.rag.vector_store import embed_and_store, retrieve_relevant_chunks


class TestVectorStoreProperties:
    """Property-based tests for vector store namespace isolation."""

    @given(
        ticker_a=st.sampled_from(["AAPL", "MSFT", "TSLA", "GOOG"]),
        ticker_b=st.sampled_from(["AMZN", "META", "NVDA", "NFLX"]),
    )
    @settings(max_examples=20)
    def test_namespace_isolation(self, ticker_a: str, ticker_b: str):
        """
        Property 19: Namespace Isolation
        
        Validates: Requirements 15.3
        
        Chunks stored under one ticker's collection must not appear
        in retrieval results for a different ticker's collection.
        
        This ensures that SEC filings for different companies are
        properly isolated and cannot contaminate each other's results.
        """
        # Skip if tickers are the same
        if ticker_a == ticker_b:
            return
        
        # Create unique test text for ticker A
        test_text = f"This is a unique test document for {ticker_a} with specific content about quarterly earnings."
        
        # Create chunks for ticker A
        chunks_a = [
            Chunk(
                text=test_text,
                chunk_index=0,
                section_title="Test Section",
                ticker=ticker_a,
                chunk_hash="test_hash_a",
            )
        ]
        
        # Use unique accession numbers for each ticker
        accession_a = "0001234567890000001"
        accession_b = "0009876543210000001"
        filing_date = date(2024, 1, 15)
        
        # Store chunks under ticker A's collection
        stored_count = embed_and_store(
            chunks=chunks_a,
            accession_number=f"{accession_a[:10]}-{accession_a[10:12]}-{accession_a[12:]}",
            accession_number_clean=accession_a,
            filing_date=filing_date,
        )
        
        assert stored_count > 0, "Chunks should be stored for ticker A"
        
        # Create a minimal chunk for ticker B to ensure collection exists
        chunks_b = [
            Chunk(
                text="Different content for ticker B",
                chunk_index=0,
                section_title="Different Section",
                ticker=ticker_b,
                chunk_hash="test_hash_b",
            )
        ]
        
        embed_and_store(
            chunks=chunks_b,
            accession_number=f"{accession_b[:10]}-{accession_b[10:12]}-{accession_b[12:]}",
            accession_number_clean=accession_b,
            filing_date=filing_date,
        )
        
        # Query ticker B's collection with the exact text from ticker A
        results_b = retrieve_relevant_chunks(
            ticker=ticker_b,
            accession_number_clean=accession_b,
            query=test_text,
            top_k=10,
        )
        
        # Assert that ticker A's chunks do NOT appear in ticker B's results
        for result in results_b:
            assert result.text != test_text, (
                f"Ticker A's content should not appear in ticker B's results. "
                f"Found: {result.text[:100]}"
            )
            assert result.metadata.get("ticker") == ticker_b, (
                f"All results should belong to ticker B, found: {result.metadata.get('ticker')}"
            )
        
        # Verify ticker A's collection still has the content
        results_a = retrieve_relevant_chunks(
            ticker=ticker_a,
            accession_number_clean=accession_a,
            query=test_text,
            top_k=10,
        )
        
        # Should find the exact match in ticker A's collection
        assert len(results_a) > 0, "Should find results in ticker A's collection"
        assert any(result.text == test_text for result in results_a), (
            "Should find exact match in ticker A's collection"
        )
