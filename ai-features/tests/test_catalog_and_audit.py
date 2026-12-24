"""Tests for catalog schema, audit checks, draft separation, and fallback notices."""

from __future__ import annotations

from pathlib import Path

from saathi_ai.catalog import ALLOWED_HAZARDS, ALLOWED_LOCATIONS, audit_catalog, load_catalog

AI_ROOT = Path(__file__).resolve().parent.parent


def test_release_catalog_audit_passes() -> None:
    report = audit_catalog(
        catalog_path=AI_ROOT / "content" / "release" / "catalog.v1.json",
        registry_path=AI_ROOT / "content" / "sources" / "registry.json",
        drafts_dir=AI_ROOT / "content" / "drafts",
    )
    assert report["passed"] is True, f"Audit errors: {report['errors']}"
    summary = report["summary"]
    assert set(ALLOWED_HAZARDS).issubset(set(summary["hazards"]))
    assert set(ALLOWED_LOCATIONS).issubset(set(summary["directoryLocations"]))
    assert summary["approvedSourceCount"] >= 10


def test_location_and_language_fallback_labeled() -> None:
    store = load_catalog(
        AI_ROOT / "content" / "release" / "catalog.v1.json",
        AI_ROOT / "content" / "sources" / "registry.json",
    )
    guide, meta = store.resolve_guide("landslide", "IN-TS-HYD", "te")
    assert meta["locationFallback"] is True
    assert meta["langFallback"] is True
    assert guide.contentLang == "en"
    assert guide.requestedLang == "te"
    assert "NDMA" in guide.notice or "IN-GENERAL" in guide.notice or "మార్గదర్శకాలు" in guide.notice


def test_invalid_location_falls_back_to_national() -> None:
    store = load_catalog(
        AI_ROOT / "content" / "release" / "catalog.v1.json",
        AI_ROOT / "content" / "sources" / "registry.json",
    )
    guide, meta = store.resolve_guide("flood", "IN-UNKNOWN", "en")
    assert meta["invalidLocation"] is True
    assert guide.locationId == "IN-GENERAL"
