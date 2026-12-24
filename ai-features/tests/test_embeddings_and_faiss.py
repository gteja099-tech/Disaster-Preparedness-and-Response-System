"""Tests for preprocessing, chunking, FAISS index validation, and lexical fallback."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from saathi_ai.catalog import load_catalog
from saathi_ai.embeddings import (
    build_chunks_from_catalog,
    compute_metadata_checksum,
    has_negation,
    normalize_text,
    tokenize_multilingual,
)
from saathi_ai.retrieval import FaissIndexStore, LexicalRetriever

AI_ROOT = Path(__file__).resolve().parent.parent


def test_preprocess_preserves_negations_and_quantities() -> None:
    raw = "Do\u200b not  walk through 2 feet of floodwater; follow 30/30 rule!"
    cleaned = normalize_text(raw)
    assert "Do not walk" in cleaned
    assert "2 feet" in cleaned
    assert "30/30" in cleaned
    assert has_negation(cleaned) is True
    tokens = tokenize_multilingual(cleaned)
    assert "30/30" in tokens
    assert "2" in tokens


def test_chunking_keeps_safety_facts_intact() -> None:
    store = load_catalog(
        AI_ROOT / "content" / "release" / "catalog.v1.json",
        AI_ROOT / "content" / "sources" / "registry.json",
    )
    chunks = build_chunks_from_catalog(store)
    assert len(chunks) > 40
    flood_rule = next(c for c in chunks if c.itemId == "flood-in-during-1")
    assert flood_rule.hasNegation is True
    assert "2 feet" in flood_rule.text
    assert "SRC-NDMA-FLOOD" in flood_rule.sourceIds


def test_faiss_roundtrip_and_mismatch_rejection(tmp_path: Path) -> None:
    faiss = pytest.importorskip("faiss")
    assert faiss is not None

    store = load_catalog(
        AI_ROOT / "content" / "release" / "catalog.v1.json",
        AI_ROOT / "content" / "sources" / "registry.json",
    )
    chunks = build_chunks_from_catalog(store)[:12]
    rng = np.random.default_rng(42)
    vecs = rng.normal(size=(len(chunks), 8)).astype(np.float32)

    idx_store = FaissIndexStore(tmp_path / "idx")
    manifest = idx_store.build(
        chunks=chunks,
        vectors=vecs,
        embedding_model_id="test-model",
        embedding_revision="v1",
        catalog_revision=store.revision,
        preprocessing_version="1.0.0",
    )
    idx_store.save()
    assert manifest.chunkCount == len(chunks)

    # Matching manifest loads cleanly.
    reloaded = FaissIndexStore(tmp_path / "idx")
    ok, reason = reloaded.load_if_valid(
        expected_catalog_revision=store.revision,
        expected_checksum=compute_metadata_checksum(chunks),
        expected_preprocessing_version="1.0.0",
        expected_model_id="test-model",
        expected_model_revision="v1",
    )
    assert ok is True
    assert reason == "ok"

    hits = reloaded.search(vecs[0], top_k=5, approved_source_ids=store.all_approved_source_ids())
    assert len(hits) >= 1
    assert hits[0].chunk.chunkId == chunks[0].chunkId

    # Wrong catalog revision must be rejected.
    bad_ok, bad_reason = reloaded.load_if_valid(
        expected_catalog_revision="wrong-rev",
        expected_checksum=compute_metadata_checksum(chunks),
        expected_preprocessing_version="1.0.0",
        expected_model_id="test-model",
        expected_model_revision="v1",
    )
    assert bad_ok is False
    assert "mismatch" in bad_reason


def test_lexical_fallback_supports_multilingual_tokens() -> None:
    store = load_catalog(
        AI_ROOT / "content" / "release" / "catalog.v1.json",
        AI_ROOT / "content" / "sources" / "registry.json",
    )
    chunks = build_chunks_from_catalog(store)
    lexical = LexicalRetriever(chunks)

    hits_hi = lexical.search("भूकंप घर के अंदर", top_k=5, hazard="earthquake")
    assert len(hits_hi) >= 1
    assert any("Drop" in h.chunk.text for h in hits_hi)

    hits_te = lexical.search("పిడుగు చెట్ల కింద", top_k=5, hazard="severe_storm")
    assert len(hits_te) >= 1
    assert any("trees" in h.chunk.text.lower() for h in hits_te)
