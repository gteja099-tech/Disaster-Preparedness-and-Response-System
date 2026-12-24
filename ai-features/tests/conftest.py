"""Shared pytest fixtures for Saathi AI unit and integration tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from saathi_ai import Settings, build_engine

AI_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Offline, isolated settings with no cloud credentials or downloaded models."""
    return Settings(
        catalog_path=AI_ROOT / "content" / "release" / "catalog.v1.json",
        source_registry_path=AI_ROOT / "content" / "sources" / "registry.json",
        index_dir=tmp_path / "index_store",
        enable_embeddings=False,
        enable_groq=False,
        langfuse_enabled=False,
        enable_ocr=False,
        enable_vision=False,
    )


@pytest.fixture()
def engine(test_settings: Settings):
    eng = build_engine(test_settings)
    try:
        yield eng
    finally:
        eng.close()
