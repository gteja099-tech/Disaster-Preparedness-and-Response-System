"""Embeddings package exports."""

from saathi_ai.embeddings.chunker import (
    KnowledgeChunk,
    build_chunks_from_catalog,
    compute_metadata_checksum,
)
from saathi_ai.embeddings.encoder import (
    DEFAULT_MULTILINGUAL_MODEL,
    EmbeddingUnavailableError,
    SentenceTransformerEncoder,
)
from saathi_ai.embeddings.preprocess import (
    PREPROCESSING_VERSION,
    has_negation,
    normalize_for_embedding,
    normalize_text,
    tokenize_multilingual,
)

__all__ = [
    "DEFAULT_MULTILINGUAL_MODEL",
    "PREPROCESSING_VERSION",
    "EmbeddingUnavailableError",
    "KnowledgeChunk",
    "SentenceTransformerEncoder",
    "build_chunks_from_catalog",
    "compute_metadata_checksum",
    "has_negation",
    "normalize_for_embedding",
    "normalize_text",
    "tokenize_multilingual",
]
