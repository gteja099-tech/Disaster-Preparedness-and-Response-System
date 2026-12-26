"""Cross-module integration tests wiring real saathi_api + saathi_db + saathi_ai."""

from __future__ import annotations

import io
import os
from pathlib import Path
import sys

from fastapi.testclient import TestClient
from PIL import Image
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DB_TESTS_DIR = REPO_ROOT / "database" / "tests"
if str(DB_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(DB_TESTS_DIR))

from conftest import InMemoryClient  # type: ignore[import-not-found]
from saathi_ai import build_engine
from saathi_api.main import create_app
from saathi_api.settings import Settings
from saathi_db import open_store


def _make_pdf(text: str) -> bytes:
    safe = text.replace("(", "\\(").replace(")", "\\)")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [4 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1", errors="replace")
    objs.append(
        b"4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 3 0 R >> >> /Contents 5 0 R >>\nendobj\n"
    )
    objs.append(
        f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
        + stream
        + b"\nendstream\nendobj\n"
    )
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return buf.getvalue()


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (64, 64), color=(14, 79, 74))
    exif = Image.Exif()
    exif[0x010E] = "Private GPS Metadata"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def _csrf_headers(tc: TestClient) -> dict[str, str]:
    r = tc.get("/auth/csrf")
    assert r.status_code == 200
    data = r.json()
    return {data["headerName"]: data["token"]}


@pytest.fixture()
def integrated_env():
    """Real FastAPI app + real saathi_db store (InMemoryClient) + real saathi_ai engine."""
    mem_client = InMemoryClient()
    store = open_store(
        {"MONGODB_URI": "mongodb://127.0.0.1:27017", "MONGODB_DB": "saathi_integration_test"},
        init_schema=False,
        client=mem_client,
    )
    engine = build_engine(
        {
            "SAATHI_CATALOG_PATH": str(REPO_ROOT / "ai-features" / "content" / "release" / "catalog.v1.json"),
            "SAATHI_SOURCE_REGISTRY_PATH": str(REPO_ROOT / "ai-features" / "content" / "sources" / "registry.json"),
            "SAATHI_INDEX_DIR": str(REPO_ROOT / "ai-features" / "index_store"),
            "SAATHI_ENABLE_EMBEDDINGS": os.getenv("SAATHI_TEST_EMBEDDINGS", "false"),
            "ENABLE_GROQ": "false",
            "LANGFUSE_ENABLED": "false",
            "SAATHI_ENABLE_VISION": "false",
        }
    )
    cfg = Settings(
        environment="test",
        rate_limit_enabled=False,
        metrics_token="integration-test-token",
    )
    app = create_app(store=store, engine=engine, settings=cfg)
    with TestClient(app) as tc:
        yield tc, store, engine


def test_merged_catalog_guides_locations_helplines_and_health(integrated_env):
    tc, _, _ = integrated_env

    health = tc.get("/health")
    assert health.status_code == 200
    h = health.json()
    assert h["status"] == "ok"
    assert h["database"] == "ok"
    assert h["ai"] == "ok"
    assert h["content"] == "ok"
    assert h["alerts"] == "unavailable"

    locs = tc.get("/locations")
    assert locs.status_code == 200
    loc_ids = {item["locationId"] for item in locs.json()["items"]}
    assert {"IN-AP-VSKP", "IN-TS-HYD", "IN-GENERAL"} <= loc_ids

    for hazard in ("flood", "cyclone", "earthquake", "fire", "landslide", "severe_storm"):
        g = tc.get(f"/guides?hazard={hazard}&locationId=IN-AP-VSKP&lang=en")
        assert g.status_code == 200, f"Guide failed for {hazard}: {g.text}"
        body = g.json()
        assert body["hazard"] == hazard
        assert len(body["sections"]) >= 3
        assert len(body["sources"]) >= 1
        assert body["verifiedTranslation"] is True

    # Draft translations kept separate; transparent fallback to approved English
    hi = tc.get("/guides?hazard=cyclone&locationId=IN-AP-VSKP&lang=hi").json()
    assert hi["contentLang"] == "en"
    assert hi["verifiedTranslation"] is False
    assert "not yet published" in hi["notice"].lower()

    hl = tc.get("/helplines?locationId=IN-AP-VSKP").json()
    assert any(item["number"] == "112" for item in hl["items"])
    assert len(hl["sources"]) >= 1

    alerts = tc.get("/alerts?locationId=IN-AP-VSKP").json()
    assert alerts["status"] == "unavailable"
    assert alerts["items"] == []


def test_auth_csrf_name_and_plan_personalization(integrated_env):
    tc, store, _ = integrated_env
    headers = _csrf_headers(tc)

    reg = tc.post(
        "/auth/register",
        json={"name": "Ananya Rao", "email": "ananya@example.com", "password": "SafePassword123"},
        headers=headers,
    )
    assert reg.status_code == 201, reg.text
    user = reg.json()
    assert user["name"] == "Ananya Rao"
    assert user["email"] == "ananya@example.com"

    # Refresh rotated CSRF headers
    headers = _csrf_headers(tc)
    assert tc.get("/auth/me").json()["name"] == "Ananya Rao"

    # Verify session stored with csrfHash
    assert len(store._conn.database["sessions"].find_one({"userId": user["id"]})["csrfHash"]) == 64

    # Regression test: Cyclone with 3 adults MUST summarize cyclone for 3 people (not flood for 1!)
    scenarios = [
        ("cyclone", {"adults": 3, "children": 0, "olderAdults": 0, "mobilitySupport": False, "medicationReminder": False, "pets": 0}),
        ("flood", {"adults": 2, "children": 1, "olderAdults": 0, "mobilitySupport": False, "medicationReminder": False, "pets": 0}),
        ("earthquake", {"adults": 1, "children": 0, "olderAdults": 2, "mobilitySupport": False, "medicationReminder": False, "pets": 0}),
        ("fire", {"adults": 1, "children": 0, "olderAdults": 0, "mobilitySupport": True, "medicationReminder": False, "pets": 0}),
        ("landslide", {"adults": 2, "children": 0, "olderAdults": 0, "mobilitySupport": False, "medicationReminder": False, "pets": 2}),
        ("severe_storm", {"adults": 2, "children": 0, "olderAdults": 0, "mobilitySupport": False, "medicationReminder": True, "pets": 0}),
    ]
    for hazard, hh in scenarios:
        res = tc.post(
            "/plans",
            json={
                "title": f"{hazard} Household Plan",
                "hazard": hazard,
                "locationId": "IN-AP-VSKP",
                "lang": "en",
                "household": hh,
                "contacts": [
                    {"name": "Ramesh Rao", "role": "Primary", "phone": "9000000001", "isPrimary": True},
                    {"name": "Lakshmi Devi", "role": "Backup", "phone": "9000000002", "isPrimary": False},
                ],
                "meetingPoint": "Ward 12 Community Hall",
                "backupMeetingPoint": "Railway Station East Gate",
                "checkIn": "Every 4 hours",
                "channel": "sms",
            },
            headers=headers,
        )
        assert res.status_code == 201, f"{hazard} plan failed: {res.text}"
        plan = res.json()
        summary_low = plan["summary"].lower()
        assert hazard.replace("_", " ") in summary_low or hazard in summary_low, (
            f"Expected {hazard} in summary, got: {plan['summary']}"
        )
        if hazard == "cyclone":
            assert "3" in plan["summary"], f"Expected 3 people in cyclone summary, got: {plan['summary']}"
            assert "flood" not in summary_low
        # Checklist conforms to frontend/DB schema (label, note, category, done, sourceIds)
        for item in plan["checklist"]:
            assert item["label"]
            assert "note" in item
            assert item["category"] in {"supply", "task"}
            assert isinstance(item["done"], bool)


def test_checklist_inventory_budget_drills_coach_uploads_claims_and_isolation(integrated_env):
    tc, _, _ = integrated_env
    h_a = _csrf_headers(tc)
    tc.post(
        "/auth/register",
        json={"name": "User One", "email": "one@example.com", "password": "SafePassword123"},
        headers=h_a,
    )
    h_a = _csrf_headers(tc)

    plan = tc.post(
        "/plans",
        json={
            "title": "VSKP Cyclone Plan",
            "hazard": "cyclone",
            "locationId": "IN-AP-VSKP",
            "lang": "en",
            "household": {"adults": 3, "children": 1, "olderAdults": 0, "mobilitySupport": False, "medicationReminder": False, "pets": 0},
            "contacts": [{"name": "Primary Only", "role": "Spouse", "phone": "9000000010", "isPrimary": True}],
            "meetingPoint": "School Ground",
            "backupMeetingPoint": "",
            "checkIn": "Every 6 hours",
            "channel": "sms",
        },
        headers=h_a,
    ).json()
    pid = plan["id"]

    # Checklist toggle persists
    first_item = plan["checklist"][0]["id"]
    patched = tc.patch(
        f"/plans/{pid}/checklist/{first_item}",
        json={"version": plan["version"], "done": True},
        headers=h_a,
    )
    assert patched.status_code == 200
    assert patched.json()["doneCount"] == 1
    assert patched.json()["version"] == 2

    # Inventory create with version=0 (frontend behavior), priority=1, and unknown price (null)
    inv_unknown = tc.put(
        f"/plans/{pid}/inventory/sup-water",
        json={"version": 0, "ownedUnits": 2, "neededUnits": 12, "unitPricePaise": None, "priority": 1, "expiryDate": "2027-06-01"},
        headers=h_a,
    )
    assert inv_unknown.status_code == 200, inv_unknown.text
    assert inv_unknown.json()["version"] == 1
    assert inv_unknown.json()["unitPricePaise"] is None
    assert inv_unknown.json()["priority"] == 1

    # Inventory item with explicit ₹0 vs real price
    inv_priced = tc.put(
        f"/plans/{pid}/inventory/sup-torch-batteries",
        json={"version": 0, "ownedUnits": 0, "neededUnits": 2, "unitPricePaise": 25000, "priority": 2, "expiryDate": None},
        headers=h_a,
    )
    assert inv_priced.status_code == 200

    # Budget planner: unknown price stays missing_price, NOT free
    budget = tc.post(f"/plans/{pid}/budget", json={"budgetPaise": 30000}, headers=h_a)
    assert budget.status_code == 200, budget.text
    bdata = budget.json()
    assert bdata["spentPaise"] + bdata["remainingPaise"] == 30000
    lines_by_id = {ln["itemId"]: ln for ln in bdata["lines"]}
    assert lines_by_id["sup-water"]["reason"] == "missing_price"
    assert lines_by_id["sup-torch-batteries"]["buyUnits"] == 1
    assert lines_by_id["sup-torch-batteries"]["unfundedUnits"] == 1
    assert lines_by_id["sup-torch-batteries"]["reason"] == "partial"

    # Family drills: multi-scenario payload matching frontend
    drill = tc.post(
        f"/plans/{pid}/drills",
        json={"version": 2, "scenarios": ["network", "contact", "place"], "offlineAgreed": False},
        headers=h_a,
    )
    assert drill.status_code == 201, drill.text
    ddata = drill.json()
    assert ddata["total"] == 3
    assert ddata["gaps"] == 3
    assert len(ddata["gapItems"]) == 3

    # AI coach uses gapCodes only and never errors on private fields
    coach = tc.get(f"/plans/{pid}/drills/{ddata['id']}/coach?lang=en")
    assert coach.status_code == 200, coach.text
    assert len(coach.json()["questions"]) >= 1

    # Chat: urgent cross-hazard safety (fire query sent while dropdown is on cyclone MUST NOT return cyclone shelter-indoors advice)
    urgent = tc.post(
        "/chat",
        json={"question": "We are trapped inside a building on fire!", "hazard": "cyclone", "locationId": "IN-GENERAL", "lang": "en", "allowCloud": False},
        headers=h_a,
    )
    assert urgent.status_code == 200
    assert urgent.json()["mode"] == "urgent"
    assert "112" in urgent.json()["answer"]
    assert "cyclone" not in urgent.json()["answer"].lower()
    assert "strong shelter" not in urgent.json()["answer"].lower()

    rag = tc.post(
        "/chat",
        json={"question": "What should I do before a cyclone hits Visakhapatnam?", "hazard": "cyclone", "locationId": "IN-AP-VSKP", "lang": "en", "allowCloud": False},
        headers=h_a,
    )
    assert rag.status_code == 200
    assert rag.json()["mode"] == "extractive"
    assert len(rag.json()["sources"]) >= 1

    # Claim verification: structured evidence objects
    claim = tc.post(
        "/claims/check",
        json={"claim": "Rubber shoes protect you from lightning during a severe storm.", "hazard": "severe_storm", "locationId": "IN-GENERAL", "lang": "en"},
        headers=h_a,
    )
    assert claim.status_code == 200, claim.text
    cdata = claim.json()
    assert cdata["verdict"] == "contradicted"
    assert isinstance(cdata["evidence"], list)
    assert len(cdata["evidence"]) >= 1
    assert "sourceId" in cdata["evidence"][0]
    assert "summary" in cdata["evidence"][0]

    # PDF simplifier: consent enforced, real page-cited points
    pdf_bytes = _make_pdf("Evacuate low-lying roads before heavy rain. Keep 3 liters of water per person.")
    up = tc.post(
        "/upload",
        data={"lang": "en", "consent": "true"},
        files={"file": ("advisory.pdf", pdf_bytes, "application/pdf")},
        headers=h_a,
    )
    assert up.status_code == 200, up.text
    udata = up.json()
    assert udata["pageCount"] == 1
    assert len(udata["points"]) >= 1
    assert udata["indexedToOfficialDb"] is False

    # Kit scanner: honest VISION_UNAVAILABLE and never auto-completes checklist
    scan = tc.post(
        f"/plans/{pid}/kit-scan",
        data={"lang": "en", "version": "3"},
        files={"file": ("kit.jpg", _make_jpeg_with_exif(), "image/jpeg")},
        headers=h_a,
    )
    assert scan.status_code == 200, scan.text
    sdata = scan.json()
    assert sdata["mode"] == "VISION_UNAVAILABLE"
    assert sdata["autoCompleted"] is False
    assert sdata["metadataStripped"] is True

    # Ownership isolation: User B cannot access User A's plan, inventory, or drills
    tc.post("/auth/logout", headers=h_a)
    h_b = _csrf_headers(tc)
    tc.post(
        "/auth/register",
        json={"name": "User Two", "email": "two@example.com", "password": "SafePassword123"},
        headers=h_b,
    )
    h_b = _csrf_headers(tc)
    assert tc.get(f"/plans/{pid}").status_code == 404
    assert tc.get(f"/plans/{pid}/inventory").status_code == 404
    assert tc.get(f"/plans/{pid}/drills").status_code == 404
