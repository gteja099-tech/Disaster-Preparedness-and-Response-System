"""Unified retriever combining FAISS semantic search with lexical fallback."""

from __future__ import annotations

from typing import Any

from saathi_ai.catalog.loader import CatalogStore
from saathi_ai.embeddings.chunker import (
    KnowledgeChunk,
    build_chunks_from_catalog,
    compute_metadata_checksum,
)
from saathi_ai.embeddings.encoder import (
    EmbeddingUnavailableError,
    SentenceTransformerEncoder,
)
from saathi_ai.retrieval.faiss_store import FaissIndexStore, RetrievedChunk
from saathi_ai.retrieval.lexical import LexicalRetriever
from saathi_ai.settings import Settings


class SaathiRetriever:
    """Loads/validates the reproducible FAISS index and falls back to lexical BM25."""

    def __init__(self, settings: Settings, catalog_store: CatalogStore) -> None:
        self.settings = settings
        self.catalog_store = catalog_store
        self.chunks: list[KnowledgeChunk] = build_chunks_from_catalog(
            catalog_store,
            preprocessing_version=settings.preprocessing_version,
        )
        self.checksum: str = compute_metadata_checksum(self.chunks)
        self.encoder = SentenceTransformerEncoder(
            model_id=settings.embedding_model,
            revision=settings.embedding_revision,
        )
        self.faiss_store = FaissIndexStore(settings.index_dir)
        self.lexical = LexicalRetriever(self.chunks)
        self._faiss_status: str = "uninitialized"
        self._initialize_faiss()

    def _initialize_faiss(self) -> None:
        if not self.settings.enable_embeddings:
            self._faiss_status = "disabled_by_config"
            return
        loaded, reason = self.faiss_store.load_if_valid(
            expected_catalog_revision=self.catalog_store.revision,
            expected_checksum=self.checksum,
            expected_preprocessing_version=self.settings.preprocessing_version,
            expected_model_id=self.settings.embedding_model,
            expected_model_revision=self.settings.embedding_revision,
        )
        if loaded:
            self._faiss_status = "ready"
            return
        self._faiss_status = f"fallback_lexical ({reason})"

    def build_index(self, *, allow_download: bool = False) -> dict[str, Any]:
        """Explicitly build and save the FAISS index from approved catalog content."""
        if not self.settings.enable_embeddings:
            manifest = self.faiss_store.save_lexical_manifest(
                chunks=self.chunks,
                embedding_model_id=self.settings.embedding_model,
                embedding_revision=self.settings.embedding_revision,
                catalog_revision=self.catalog_store.revision,
                preprocessing_version=self.settings.preprocessing_version,
            )
            self._faiss_status = "lexical_only"
            return {"status": "lexical_only", "manifest": manifest.model_dump()}

        if not self.encoder.load(allow_download=allow_download):
            manifest = self.faiss_store.save_lexical_manifest(
                chunks=self.chunks,
                embedding_model_id=self.settings.embedding_model,
                embedding_revision=self.settings.embedding_revision,
                catalog_revision=self.catalog_store.revision,
                preprocessing_version=self.settings.preprocessing_version,
            )
            self._faiss_status = f"fallback_lexical ({self.encoder.load_error})"
            return {
                "status": "lexical_fallback",
                "reason": self.encoder.load_error,
                "manifest": manifest.model_dump(),
            }

        texts = [c.embedText for c in self.chunks]
        vectors = self.encoder.encode_documents(texts, allow_download=allow_download)
        manifest = self.faiss_store.build(
            chunks=self.chunks,
            vectors=vectors,
            embedding_model_id=self.settings.embedding_model,
            embedding_revision=self.settings.embedding_revision,
            catalog_revision=self.catalog_store.revision,
            preprocessing_version=self.settings.preprocessing_version,
        )
        self.faiss_store.save()
        self._faiss_status = "ready"
        return {"status": "faiss_ready", "manifest": manifest.model_dump()}

    def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        hazard: str | None = None,
        location_id: str | None = None,
        lang: str | None = None,
        stage: str | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve strongest deduplicated approved chunks for a sanitized query."""
        k = top_k if top_k is not None else self.settings.top_k
        approved_sources = self.catalog_store.all_approved_source_ids()

        hits: list[RetrievedChunk] = []
        if self.faiss_store.is_ready and self.settings.enable_embeddings:
            try:
                q_vec = self.encoder.encode_query(query)
                hits = self.faiss_store.search(
                    q_vec,
                    top_k=k * 2 if stage else k,
                    hazard=hazard,
                    location_id=location_id,
                    lang=lang,
                    approved_source_ids=approved_sources,
                    deduplicate=True,
                )
            except EmbeddingUnavailableError:
                hits = []

        if not hits:
            hits = self.lexical.search(
                query,
                top_k=k * 2 if stage else k,
                hazard=hazard,
                location_id=location_id,
                lang=lang,
                approved_source_ids=approved_sources,
                deduplicate=True,
            )

        if stage and hits:
            # Boost matching stage chunks without excluding other highly relevant evidence.
            boosted: list[RetrievedChunk] = []
            for h in hits:
                bonus = 0.05 if h.chunk.stage == stage else 0.0
                boosted.append(
                    RetrievedChunk(
                        chunk=h.chunk,
                        score=min(1.0, h.score + bonus),
                        backend=h.backend,
                    )
                )
            boosted.sort(key=lambda h: h.score, reverse=True)
            hits = boosted

        return hits[:k]

    def status(self) -> dict[str, Any]:
        return {
            "faissStatus": self._faiss_status,
            "faissReady": self.faiss_store.is_ready,
            "chunkCount": len(self.chunks),
            "checksum": self.checksum,
            "activeBackend": "faiss" if self.faiss_store.is_ready else "lexical",
            "embeddingModel": self.encoder.model_info(),
            "manifest": self.faiss_store.manifest.model_dump()
            if self.faiss_store.manifest
            else None,
        }
