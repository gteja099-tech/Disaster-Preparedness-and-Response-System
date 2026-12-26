"""Tests for organize, check_claim, coach, simplify, and scan features."""

from __future__ import annotations

import pytest


def test_organize_keeps_all_essential_items_and_prioritizes(engine) -> None:
    resp = engine.organize(
        {
            "hazard": "flood",
            "lang": "en",
            "householdCounts": {"adults": 2, "children": 1, "olderAdults": 1, "pets": 1},
            "needsFlags": ["medication", "mobility", "pet"],
            "catalogRevision": engine.catalog.revision,
            "allowCloud": False,
        }
    )
    assert resp["mode"] == "template"
    assert resp["revision"] == engine.catalog.revision
    all_ids = {item.id for item in engine.catalog.list_supplies_for_hazard("flood")}
    assert all_ids.issubset(set(resp["priorityIds"]))
    assert len(resp["reminders"]) >= 1


def test_check_claim_contradiction_and_url_safety(engine) -> None:
    resp = engine.check_claim(
        {
            "claim": "Rubber shoes protect you from lightning! See http://evil.example/fake",
            "lang": "en",
        }
    )
    assert resp["verdict"] == "contradicted"
    assert "http://evil.example/fake" in resp["urlsIgnored"]
    assert len(resp["sources"]) >= 1

    live = engine.check_claim(
        {
            "claim": "Cyclone landfall is happening in Visakhapatnam tonight according to a forward.",
            "lang": "en",
        }
    )
    assert live["verdict"] == "unverified"


def test_coach_accepts_gap_codes_and_rejects_pii(engine) -> None:
    ok_resp = engine.coach(
        {"gapCodes": ["MISSING_BACKUP_CONTACT", "MISSING_DOCUMENT_COPY"], "lang": "te"}
    )
    assert ok_resp["mode"] == "template"
    assert ok_resp["contentLang"] == "te"
    assert len(ok_resp["questions"]) == 2

    with pytest.raises(ValueError, match="disallowed"):
        engine.coach({"gapCodes": ["MISSING_BACKUP_CONTACT"], "phone": "9876543210", "lang": "en"})


def test_simplify_rejects_invalid_and_oversized_pdf(engine) -> None:
    bad = engine.simplify(b"not a pdf file", lang="en")
    assert bad["status"] == "INVALID_PDF"

    too_big = engine.simplify(b"%PDF-1.4" + b"0" * (8 * 1024 * 1024 + 10), lang="en")
    assert too_big["status"] == "FILE_TOO_LARGE"


def test_scan_returns_vision_unavailable_without_model(engine) -> None:
    tiny_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    resp = engine.scan(tiny_png, allowed_items=["sup-water", "sup-torch-batteries"], lang="en")
    assert resp["status"] == "VISION_UNAVAILABLE"
    assert resp["complete"] is None
    assert "never confirms" in resp["notice"].lower()

    bad_img = engine.scan(b"not an image", allowed_items=["sup-water"], lang="en")
    assert bad_img["status"] == "INVALID_IMAGE"
