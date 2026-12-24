"""Reproducible FAISS IndexFlatIP store with strict manifest validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict

from saathi_ai.embeddings.chunker import KnowledgeChunk, compute_metadata_checksum
from saathi_ai.retrieval.manifest import IndexManifest

INDEX_FILENAME = "saathi.faiss"
METADATA_FILENAME = "metadata.json"
MANIFEST_FILENAME = "manifest.json"


class RetrievedChunk(BaseModel):
    """Single scored search hit returned from FAISS or lexical retrieval."""

    model_config = ConfigDict(extra="forbid")

    chunk: KnowledgeChunk
    score: float
    backend: str


def _safe_inside_dir(base_dir: Path, filename: str) -> Path:
    """Resolve index artifact path strictly inside base_dir (blocks traversal)."""
    base = base_dir.resolve()
    target = (base / filename).resolve()
    if target.parent != base:
        raise ValueError(f"Refusing to access index path outside {base}: {target}")
    return target


class FaissIndexStore:
    """Manages saving, loading, validating, and searching an exact IndexFlatIP index.

    Never loads arbitrary user-provided index files; artifacts live exclusively
    under the configured index_dir and must pass manifest checksum validation.
    """

    def __init__(self, index_dir: Path) -> None:
        self.index_dir = index_dir.resolve()
        self._index: Any = None
        self._chunks: list[KnowledgeChunk] = []
        self._manifest: IndexManifest | None = None

    @property
    def is_ready(self) -> bool:
        return self._index is not None and self._manifest is not None

    @property
    def manifest(self) -> IndexManifest | None:
        return self._manifest

    @property
    def chunks(self) -> list[KnowledgeChunk]:
        return list(self._chunks)

    @staticmethod
    def _import_faiss() -> Any:
        import faiss  # type: ignore[import-not-found]

        return faiss

    def build(
        self,
        *,
        chunks: list[KnowledgeChunk],
        vectors: np.ndarray,
        embedding_model_id: str,
        embedding_revision: str,
        catalog_revision: str,
        preprocessing_version: str,
    ) -> IndexManifest:
        """Build an exact inner-product FAISS index over L2-normalized float32 vectors."""
        faiss = self._import_faiss()
        arr = np.ascontiguousarray(np.asarray(vectors, dtype=np.float32))
        if arr.ndim != 2:
            raise ValueError(f"Expected 2D embedding array, got shape {arr.shape}")
        if arr.shape[0] != len(chunks):
            raise ValueError(
                f"Vector count ({arr.shape[0]}) does not match chunk count ({len(chunks)})"
            )

        # Ensure unit length for cosine similarity via IndexFlatIP.
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0.0, 1.0, norms)
        arr = np.ascontiguousarray(arr / norms, dtype=np.float32)

        dim = int(arr.shape[1])
        index = faiss.IndexFlatIP(dim)
        if arr.shape[0] > 0:
            index.add(arr)

        checksum = compute_metadata_checksum(chunks)
        manifest = IndexManifest(
            backend="faiss",
            embeddingModelId=embedding_model_id,
            embeddingRevision=embedding_revision,
            vectorDimensions=dim,
            catalogRevision=catalog_revision,
            chunkCount=len(chunks),
            preprocessingVersion=preprocessing_version,
            metadataChecksum=checksum,
        )
        self._index = index
        self._chunks = list(chunks)
        self._manifest = manifest
        return manifest

    def save(self) -> None:
        """Atomically persist FAISS index, metadata mapping, and manifest."""
        if not self.is_ready or self._manifest is None:
            raise RuntimeError("Cannot save uninitialized FAISS index")
        faiss = self._import_faiss()
        self.index_dir.mkdir(parents=True, exist_ok=True)

        index_path = _safe_inside_dir(self.index_dir, INDEX_FILENAME)
        meta_path = _safe_inside_dir(self.index_dir, METADATA_FILENAME)
        manifest_path = _safe_inside_dir(self.index_dir, MANIFEST_FILENAME)

        faiss.write_index(self._index, str(index_path))

        meta_tmp = meta_path.with_suffix(".tmp")
        meta_tmp.write_text(
            json.dumps([c.model_dump() for c in self._chunks], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        meta_tmp.replace(meta_path)
        self._manifest.save(manifest_path)

    def save_lexical_manifest(
        self,
        *,
        chunks: list[KnowledgeChunk],
        embedding_model_id: str,
        embedding_revision: str,
        catalog_revision: str,
        preprocessing_version: str,
    ) -> IndexManifest:
        """Persist metadata and manifest when built without sentence-transformers weights."""
        self.index_dir.mkdir(parents=True, exist_ok=True)
        meta_path = _safe_inside_dir(self.index_dir, METADATA_FILENAME)
        manifest_path = _safe_inside_dir(self.index_dir, MANIFEST_FILENAME)

        checksum = compute_metadata_checksum(chunks)
        manifest = IndexManifest(
            backend="lexical_only",
            embeddingModelId=embedding_model_id,
            embeddingRevision=embedding_revision,
            vectorDimensions=0,
            catalogRevision=catalog_revision,
            chunkCount=len(chunks),
            preprocessingVersion=preprocessing_version,
            metadataChecksum=checksum,
        )
        meta_tmp = meta_path.with_suffix(".tmp")
        meta_tmp.write_text(
            json.dumps([c.model_dump() for c in chunks], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        meta_tmp.replace(meta_path)
        manifest.save(manifest_path)

        self._index = None
        self._chunks = list(chunks)
        self._manifest = manifest
        return manifest

    def load_if_valid(
        self,
        *,
        expected_catalog_revision: str,
        expected_checksum: str,
        expected_preprocessing_version: str,
        expected_model_id: str,
        expected_model_revision: str,
    ) -> tuple[bool, str]:
        """Load the FAISS index only if manifest, checksum, and versions strictly match."""
        manifest_path = _safe_inside_dir(self.index_dir, MANIFEST_FILENAME)
        meta_path = _safe_inside_dir(self.index_dir, METADATA_FILENAME)
        index_path = _safe_inside_dir(self.index_dir, INDEX_FILENAME)

        if not manifest_path.exists() or not meta_path.exists():
            return False, "manifest_or_metadata_missing"

        try:
            manifest = IndexManifest.load(manifest_path)
        except Exception as exc:  # noqa: BLE001
            return False, f"manifest_invalid: {exc}"

        if manifest.backend != "faiss":
            return False, "manifest_is_lexical_only"

        if not index_path.exists():
            return False, "faiss_file_missing"

        if not manifest.matches(
            catalog_revision=expected_catalog_revision,
            metadata_checksum=expected_checksum,
            preprocessing_version=expected_preprocessing_version,
            embedding_model_id=expected_model_id,
            embedding_revision=expected_model_revision,
        ):
            return False, "manifest_version_or_checksum_mismatch"

        try:
            raw_meta = json.loads(meta_path.read_text(encoding="utf-8"))
            chunks = [KnowledgeChunk.model_validate(item) for item in raw_meta]
            if compute_metadata_checksum(chunks) != manifest.metadataChecksum:
                return False, "metadata_checksum_corrupted"
            faiss = self._import_faiss()
            index = faiss.read_index(str(index_path))
            if int(index.ntotal) != len(chunks):
                return False, "index_vector_count_mismatch"
            if int(index.d) != manifest.vectorDimensions:
                return False, "index_dimension_mismatch"
        except Exception as exc:  # noqa: BLE001
            return False, f"faiss_load_failed: {exc}"

        self._index = index
        self._chunks = chunks
        self._manifest = manifest
        return True, "ok"

    def search(
        self,
        query_vector: np.ndarray,
        *,
        top_k: int = 5,
        candidate_multiplier: int = 6,
        hazard: str | None = None,
        location_id: str | None = None,
        lang: str | None = None,
        approved_source_ids: set[str] | None = None,
        deduplicate: bool = True,
    ) -> list[RetrievedChunk]:
        """Run exact inner-product search with metadata filtering and deduplication."""
        if not self.is_ready:
            return []
        vec = np.asarray(query_vector, dtype=np.float32).reshape(1, -1)
        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec = vec / norm
        vec = np.ascontiguousarray(vec, dtype=np.float32)

        total = len(self._chunks)
        if total == 0:
            return []
        fetch_k = min(total, max(top_k * candidate_multiplier, top_k))
        scores, indices = self._index.search(vec, fetch_k)

        hits: list[RetrievedChunk] = []
        seen_text: set[str] = set()
        for raw_score, idx in zip(scores[0].tolist(), indices[0].tolist()):
            if idx < 0 or idx >= total:
                continue
            chunk = self._chunks[idx]
            if approved_source_ids is not None:
                if not any(sid in approved_source_ids for sid in chunk.sourceIds):
                    continue
            if hazard and chunk.hazard not in {hazard, "general"}:
                continue
            if location_id and chunk.locationId not in {location_id, "IN-GENERAL"}:
                continue
            if lang and chunk.contentLang != lang:
                # English approved content is allowed as fallback for hi/te requests.
                if not (lang in {"hi", "te"} and chunk.contentLang == "en"):
                    continue

            score = float(raw_score)
            # Prefer exact location match slightly over national fallback without distorting rank.
            if location_id and chunk.locationId == location_id and location_id != "IN-GENERAL":
                score = min(1.0, score + 0.03)
            if hazard and chunk.hazard == hazard:
                score = min(1.0, score + 0.02)

            if deduplicate:
                sig = " ".join(chunk.text.lower().split())
                if sig in seen_text:
                    continue
                seen_text.add(sig)

            hits.append(RetrievedChunk(chunk=chunk, score=score, backend="faiss"))

        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:top_k]
