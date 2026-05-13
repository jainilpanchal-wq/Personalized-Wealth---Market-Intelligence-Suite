"""
Property-based tests for the token-aware chunker.

Feature: wealth-market-intelligence-suite, Property 2: Chunk Size Invariant
Validates: Requirements 3.2

For any filing document text, all chunks produced by the chunking pipeline
should have a token count of at most 512 tokens.
"""
import sys
import os

import pytest

# Ensure backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

try:
    import tiktoken
    from hypothesis import given, settings, HealthCheck
    from hypothesis import strategies as st
    from app.rag.chunker import chunk_filing_text, _sha256, Chunk

    HYPOTHESIS_AVAILABLE = True
except ImportError:
    HYPOTHESIS_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not HYPOTHESIS_AVAILABLE,
    reason="hypothesis or tiktoken not installed",
)


# ------------------------------------------------------------------ #
# Property 2: Chunk Size Invariant
# ------------------------------------------------------------------ #

@given(
    text=st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "N", "P", "Z", "Cc"),
            blacklist_characters="\x00",
        ),
        min_size=100,
        max_size=50_000,
    )
)
@settings(
    max_examples=100,
    suppress_health_check=[HealthCheck.too_slow],
    deadline=10_000,  # 10 seconds per example
)
def test_chunk_size_invariant(text: str) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 2: Chunk Size Invariant
    Validates: Requirements 3.2

    For any input text, every produced chunk must have ≤ 512 tokens.
    """
    encoder = tiktoken.get_encoding("cl100k_base")
    chunks = chunk_filing_text(text, ticker="TEST", section_title="Test Section")

    for chunk in chunks:
        token_count = len(encoder.encode(chunk.text))
        assert token_count <= 512, (
            f"Chunk {chunk.chunk_index} has {token_count} tokens (max 512). "
            f"Text preview: {chunk.text[:100]!r}"
        )


# ------------------------------------------------------------------ #
# Example-based unit tests
# ------------------------------------------------------------------ #

def test_empty_text_returns_no_chunks() -> None:
    chunks = chunk_filing_text("", ticker="AAPL", section_title="Risk Factors")
    assert chunks == []


def test_short_text_returns_single_chunk() -> None:
    text = "This is a short risk factor description."
    chunks = chunk_filing_text(text, ticker="AAPL", section_title="Item 1A")
    assert len(chunks) == 1
    assert chunks[0].text == text
    assert chunks[0].chunk_index == 0
    assert chunks[0].ticker == "AAPL"
    assert chunks[0].section_title == "Item 1A"


def test_chunk_hash_is_sha256() -> None:
    import hashlib
    text = "Risk factor: supply chain disruption."
    chunks = chunk_filing_text(text, ticker="AAPL", section_title="Item 1A")
    assert len(chunks) == 1
    expected_hash = hashlib.sha256(chunks[0].text.encode("utf-8")).hexdigest()
    assert chunks[0].chunk_hash == expected_hash


def test_long_text_produces_multiple_chunks() -> None:
    # Generate text that is definitely > 512 tokens
    paragraph = "The company faces significant risks related to supply chain disruptions. " * 20
    long_text = paragraph * 10  # ~2000+ tokens
    chunks = chunk_filing_text(long_text, ticker="MSFT", section_title="Item 1A")
    assert len(chunks) > 1


def test_all_chunks_have_unique_indices() -> None:
    paragraph = "Risk factor text. " * 200
    chunks = chunk_filing_text(paragraph, ticker="TSLA", section_title="Item 1A")
    indices = [c.chunk_index for c in chunks]
    assert len(indices) == len(set(indices)), "Chunk indices must be unique"


def test_chunk_metadata_preserved() -> None:
    text = "Regulatory risk: the company is subject to evolving regulations. " * 50
    chunks = chunk_filing_text(text, ticker="GOOG", section_title="Item 1A. Risk Factors")
    for chunk in chunks:
        assert chunk.ticker == "GOOG"
        assert chunk.section_title == "Item 1A. Risk Factors"
        assert len(chunk.chunk_hash) == 64  # SHA-256 hex = 64 chars
