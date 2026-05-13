"""
Sentence-transformers embedding module.

Model: all-MiniLM-L6-v2 (384-dimensional, Apache 2.0 license)
  - ~22M parameters
  - ~5ms per chunk on CPU
  - No paid API dependency (Requirement 14.5)

The model is loaded once at module level (singleton) to avoid
reloading on every agent invocation.
"""
from typing import List

import structlog

logger = structlog.get_logger(__name__)

# Lazy-loaded model singleton — avoids import-time download
_model = None
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSIONS = 384


def _get_model():
    """Return the shared SentenceTransformer model, loading it on first call."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415
        logger.info("loading_embedding_model", model=EMBEDDING_MODEL_NAME)
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        logger.info("embedding_model_loaded", dimensions=EMBEDDING_DIMENSIONS)
    return _model


def batch_embed(texts: List[str], batch_size: int = 32) -> List[List[float]]:
    """
    Encode a list of text strings into 384-dimensional embedding vectors.

    Args:
        texts:      List of text strings to embed.
        batch_size: Number of texts to encode per batch (default 32).

    Returns a list of float lists, one per input text.
    Each inner list has exactly EMBEDDING_DIMENSIONS (384) elements.
    """
    if not texts:
        return []

    model = _get_model()
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,  # L2-normalise for cosine similarity
    )

    logger.debug("embeddings_computed", count=len(texts), dimensions=EMBEDDING_DIMENSIONS)
    return embeddings.tolist()


def embed_single(text: str) -> List[float]:
    """Embed a single text string. Convenience wrapper around batch_embed."""
    results = batch_embed([text])
    return results[0] if results else []
