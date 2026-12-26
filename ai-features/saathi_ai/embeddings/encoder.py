"""Hugging Face Sentence Transformers encoder wrapper for local CPU execution."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

import numpy as np

from saathi_ai.embeddings.preprocess import normalize_text

DEFAULT_MULTILINGUAL_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class EmbeddingUnavailableError(RuntimeError):
    """Raised when the local embedding model cannot be loaded or invoked."""


class SentenceTransformerEncoder:
    """CPU-friendly multilingual embedding generator with L2 normalization and caching.

    Model download is intentionally explicit via download_model() or setting
    allow_download=True during setup (build_index). Runtime engine calls keep
    local_files_only=True by default so requests never stall on network fetches.
    """

    def __init__(
        self,
        model_id: str = DEFAULT_MULTILINGUAL_MODEL,
        revision: str = "main",
        batch_size: int = 32,
        cache_size: int = 256,
        device: str = "cpu",
    ) -> None:
        self.model_id = model_id
        self.revision = revision
        self.batch_size = batch_size
        self.cache_size = cache_size
        self.device = device
        self._model: Any = None
        self._dimension: int | None = None
        self._load_error: str | None = None
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    @property
    def dimension(self) -> int | None:
        return self._dimension

    def load(self, allow_download: bool = False) -> bool:
        """Load the SentenceTransformer model on CPU. Returns True on success."""
        if self._model is not None:
            return True
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
        except Exception as exc:  # noqa: BLE001
            self._load_error = f"sentence-transformers package unavailable: {exc}"
            return False

        kwargs: dict[str, Any] = {"device": self.device}
        if self.revision and self.revision != "main":
            kwargs["revision"] = self.revision
        if not allow_download:
            kwargs["local_files_only"] = True

        try:
            self._model = SentenceTransformer(self.model_id, **kwargs)
            dim_fn = getattr(self._model, "get_embedding_dimension", None) or self._model.get_sentence_embedding_dimension
            self._dimension = int(dim_fn())
            self._load_error = None
            return True
        except Exception as exc:  # noqa: BLE001
            self._model = None
            self._load_error = f"Could not load embedding model '{self.model_id}': {exc}"
            return False

    def download_model(self) -> bool:
        """Explicit setup helper to download and cache model weights locally."""
        return self.load(allow_download=True)

    @staticmethod
    def _l2_normalize(vectors: np.ndarray) -> np.ndarray:
        arr = np.asarray(vectors, dtype=np.float32)
        if arr.ndim == 1:
            norm = float(np.linalg.norm(arr))
            return arr if norm == 0.0 else arr / norm
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0.0, 1.0, norms)
        return (arr / norms).astype(np.float32)

    def encode_documents(self, texts: list[str], allow_download: bool = False) -> np.ndarray:
        """Batch-encode documents into L2-normalized float32 vectors."""
        if not texts:
            dim = self._dimension or 0
            return np.zeros((0, dim), dtype=np.float32)
        if not self.load(allow_download=allow_download):
            raise EmbeddingUnavailableError(self._load_error or "Embedding model unavailable")
        normalized = [normalize_text(t) for t in texts]
        vectors = self._model.encode(
            normalized,
            batch_size=self.batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return self._l2_normalize(vectors)

    def encode_query(self, query: str) -> np.ndarray:
        """Encode a single query into a normalized 1D float32 vector with LRU caching."""
        clean = normalize_text(query)
        cached = self._cache.get(clean)
        if cached is not None:
            self._cache.move_to_end(clean)
            return cached
        if not self.load(allow_download=False):
            raise EmbeddingUnavailableError(self._load_error or "Embedding model unavailable")
        vec = self._model.encode(
            [clean],
            batch_size=1,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )[0]
        normed = self._l2_normalize(vec)
        if self.cache_size > 0:
            self._cache[clean] = normed
            self._cache.move_to_end(clean)
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)
        return normed

    def model_info(self) -> dict[str, Any]:
        return {
            "modelId": self.model_id,
            "revision": self.revision,
            "device": self.device,
            "loaded": self.is_loaded,
            "dimension": self._dimension,
            "cacheEntries": len(self._cache),
            "error": self._load_error,
        }
