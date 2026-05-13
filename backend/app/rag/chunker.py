"""
Token-aware document chunker for SEC filing sections.

Splits text into overlapping chunks of at most 512 tokens each,
using tiktoken (cl100k_base encoding) for accurate token counting.

Design parameters (from design doc Section 5.2):
  chunk_size    = 512 tokens
  chunk_overlap = 50 tokens
  separators    = ["\n\n", "\n", ". ", " ", ""]

Each chunk is assigned a SHA-256 content hash for deduplication.
"""
import hashlib
from dataclasses import dataclass
from typing import List

import structlog
import tiktoken

logger = structlog.get_logger(__name__)

# Tiktoken encoding used by GPT-4 / text-embedding-ada-002 family
_ENCODING_NAME = "cl100k_base"

# Separator hierarchy for recursive splitting (most → least preferred break point)
_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]


@dataclass
class Chunk:
    """A single text chunk ready for embedding."""
    text: str
    chunk_index: int
    section_title: str
    ticker: str
    chunk_hash: str   # SHA-256 hex digest of chunk text


def _token_count(text: str, encoder: tiktoken.Encoding) -> int:
    return len(encoder.encode(text))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_filing_text(
    text: str,
    ticker: str,
    section_title: str,
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> List[Chunk]:
    """
    Split *text* into overlapping token-bounded chunks.

    Args:
        text:          Plain text content of a filing section.
        ticker:        Stock ticker symbol (for metadata).
        section_title: Section heading (for metadata and citation).
        chunk_size:    Maximum tokens per chunk (default 512).
        chunk_overlap: Token overlap between consecutive chunks (default 50).

    Returns a list of Chunk objects, each with at most *chunk_size* tokens.
    """
    encoder = tiktoken.get_encoding(_ENCODING_NAME)

    if not text.strip():
        return []

    raw_chunks = _recursive_split(text, chunk_size, chunk_overlap, encoder, _SEPARATORS)

    chunks: List[Chunk] = []
    for i, chunk_text in enumerate(raw_chunks):
        chunk_text = chunk_text.strip()
        if not chunk_text:
            continue
        chunks.append(
            Chunk(
                text=chunk_text,
                chunk_index=i,
                section_title=section_title,
                ticker=ticker,
                chunk_hash=_sha256(chunk_text),
            )
        )

    logger.debug(
        "chunks_created",
        ticker=ticker,
        section=section_title,
        count=len(chunks),
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return chunks


def _recursive_split(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    encoder: tiktoken.Encoding,
    separators: List[str],
) -> List[str]:
    """
    Recursively split *text* using the separator hierarchy.

    Tries each separator in order; if a split produces pieces that are still
    too large, recurses with the next separator.
    """
    # Base case: text fits in one chunk
    if _token_count(text, encoder) <= chunk_size:
        return [text] if text.strip() else []

    # Try each separator
    for sep in separators:
        if sep == "":
            # Last resort: split by tokens directly
            return _split_by_tokens(text, chunk_size, chunk_overlap, encoder)

        parts = text.split(sep)
        if len(parts) <= 1:
            continue  # This separator doesn't split the text — try next

        # Merge small parts into chunks, respecting size and overlap
        return _merge_splits(parts, sep, chunk_size, chunk_overlap, encoder)

    return [text]


def _merge_splits(
    parts: List[str],
    separator: str,
    chunk_size: int,
    chunk_overlap: int,
    encoder: tiktoken.Encoding,
) -> List[str]:
    """
    Merge split parts back into chunks that respect the token size limit,
    with overlap between consecutive chunks.
    """
    chunks: List[str] = []
    current_parts: List[str] = []
    current_tokens = 0

    for part in parts:
        part_tokens = _token_count(part, encoder)

        # If a single part exceeds chunk_size, recursively split it further
        if part_tokens > chunk_size:
            # Flush current buffer first
            if current_parts:
                chunks.append(separator.join(current_parts))
                current_parts = []
                current_tokens = 0
            # Recursively split the oversized part
            sub_chunks = _recursive_split(
                part, chunk_size, chunk_overlap, encoder, _SEPARATORS[1:]
            )
            chunks.extend(sub_chunks)
            continue

        sep_tokens = _token_count(separator, encoder) if current_parts else 0

        if current_tokens + sep_tokens + part_tokens > chunk_size and current_parts:
            # Flush current chunk
            chunks.append(separator.join(current_parts))

            # Build overlap: keep trailing parts that fit within chunk_overlap tokens
            overlap_parts: List[str] = []
            overlap_tokens = 0
            for p in reversed(current_parts):
                p_tokens = _token_count(p, encoder)
                if overlap_tokens + p_tokens <= chunk_overlap:
                    overlap_parts.insert(0, p)
                    overlap_tokens += p_tokens
                else:
                    break

            current_parts = overlap_parts
            current_tokens = overlap_tokens

        current_parts.append(part)
        current_tokens += sep_tokens + part_tokens

    if current_parts:
        chunks.append(separator.join(current_parts))

    return [c for c in chunks if c.strip()]


def _split_by_tokens(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    encoder: tiktoken.Encoding,
) -> List[str]:
    """
    Last-resort split: encode the text to tokens and slice directly.
    Used when no separator produces manageable pieces.
    """
    tokens = encoder.encode(text)
    chunks: List[str] = []
    start = 0

    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        chunk_tokens = tokens[start:end]
        chunk_text = encoder.decode(chunk_tokens)
        if chunk_text.strip():
            chunks.append(chunk_text)
        start += chunk_size - chunk_overlap

    return chunks
