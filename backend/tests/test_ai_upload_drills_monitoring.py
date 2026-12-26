"""Tests for AI chat, PDF upload, kit scan, drills, claims check, health, and metrics."""

from __future__ import annotations

import io
from fastapi.testclient import TestClient
from PIL import Image

from tests.conftest import make_jpeg_with_exif, make_minimal_pdf, register_and_login
from tests.doubles import FakeAIEngine


def test_chat_urgent_pii_and_error_isolation(client: TestClient, engine: FakeAIEngine) -> None:
    headers = register_and_login(client, "chat@example.com")

    # Urgent danger bypasses AI inference
    urgent = client.post(
        "/chat",
        json={
            "question": "Water is rising fast and we are trapped on the roof!",
            "hazard": "flood",
            "locationId": "IN-AP-VSKP",
            "lang": "en",
            "allowCloud": True,
        },
        headers=headers,
    )
    assert urgent.status_code == 200
    assert urgent.json()["mode"] == "urgent"
    assert "112" in urgent.json()["answer"]

    # Normal question redacts PII and filters unapproved source IDs
    normal = client.post(
        "/chat",
        json={
            "question": "My phone is 9876543210 and email is test@example.com. How to prepare?",
            "hazard": "flood",
            "locationId": "IN-AP-VSKP",
            "lang": "en",
            "allowCloud": False,
        },
        headers=headers,
    )
    assert normal.status_code == 200
    assert normal.json()["mode"] == "extractive"
    assert engine.last_answer_payload is not None
    assert "9876543210" not in engine.last_answer_payload["question"]
    assert "test@example.com" not in engine.last_answer_payload["question"]
    source_ids = {s["id"] for s in normal.json()["sources"]}
    assert "UNTRUSTED-FAKE-SOURCE" not in source_ids

    # Model errors never leak raw exception text
    engine.fail_calls = True
    fallback = client.post(
        "/chat",
        json={"question": "How to store water?", "hazard": "flood", "locationId": "IN-GENERAL", "lang": "en"},
        headers=headers,
    )
    assert fallback.status_code == 200
    assert "stacktrace" not in fallback.json()["answer"].lower()


def test_pdf_upload_validation_and_simplification(client: TestClient) -> None:
    headers = register_and_login(client, "upload@example.com")
    pdf_bytes = make_minimal_pdf("Boil drinking water after floods.", pages=1)

    # Consent false rejected
    no_consent = client.post(
        "/upload",
        data={"lang": "en", "consent": "false"},
        files={"file": ("guide.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert no_consent.status_code == 400

    # Non-PDF signature rejected with 415
    fake_pdf = client.post(
        "/upload",
        data={"lang": "en", "consent": "true"},
        files={"file": ("guide.pdf", b"NOT_A_PDF_FILE", "application/pdf")},
        headers=headers,
    )
    assert fake_pdf.status_code == 415

    # Too many pages (>12) rejected with 422
    big_pdf = make_minimal_pdf("Page text", pages=13)
    too_many = client.post(
        "/upload",
        data={"lang": "en", "consent": "true"},
        files={"file": ("big.pdf", big_pdf, "application/pdf")},
        headers=headers,
    )
    assert too_many.status_code == 422

    # Valid upload succeeds
    ok = client.post(
        "/upload",
        data={"lang": "en", "consent": "true"},
        files={"file": ("guide.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["pageCount"] == 1
    assert body["points"][0]["page"] == 1


def test_kit_scan_strips_exif_and_never_autocompletes(client: TestClient, engine: FakeAIEngine) -> None:
    headers = register_and_login(client, "kit@example.com")
    plan = client.post(
        "/plans",
        json={"title": "Kit Plan", "hazard": "flood", "locationId": "IN-GENERAL", "lang": "en"},
        headers=headers,
    ).json()

    jpeg_bytes = make_jpeg_with_exif()
    res = client.post(
        f"/plans/{plan['id']}/kit-scan",
        data={"lang": "en"},
        files={"file": ("kit.jpg", jpeg_bytes, "image/jpeg")},
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["metadataStripped"] is True
    assert body["autoCompleted"] is False
    assert engine.last_scan_bytes is not None
    with Image.open(io.BytesIO(engine.last_scan_bytes)) as stripped:
        assert len(stripped.getexif()) == 0

    # Plan checklist remains untouched
    refetched = client.get(f"/plans/{plan['id']}").json()
    assert refetched["doneCount"] == 0


def test_drills_and_claim_checker(client: TestClient) -> None:
    headers = register_and_login(client, "drills@example.com")
    plan = client.post(
        "/plans",
        json={"title": "Drill Plan", "hazard": "earthquake", "locationId": "IN-TS-HYD", "lang": "en"},
        headers=headers,
    ).json()
    pid = plan["id"]

    drill = client.post(f"/plans/{pid}/drills", json={"scenario": "network"}, headers=headers)
    assert drill.status_code == 201
    did = drill.json()["id"]
    assert drill.json()["gaps"] >= 1
    assert len(drill.json()["gapItems"]) >= 1

    listed = client.get(f"/plans/{pid}/drills")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1

    coach = client.get(f"/plans/{pid}/drills/{did}/coach")
    assert coach.status_code == 200
    assert len(coach.json()["tips"]) >= 1

    deleted = client.delete(f"/plans/{pid}/drills/{did}", headers=headers)
    assert deleted.status_code == 200

    claim = client.post(
        "/claims/check",
        json={
            "claim": "You can drink floodwater directly without boiling.",
            "hazard": "flood",
            "locationId": "IN-GENERAL",
            "lang": "en",
        },
        headers=headers,
    )
    assert claim.status_code == 200
    assert claim.json()["verdict"] == "contradicted"


def test_health_metrics_protection_and_docs(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {
        "status": "ok",
        "database": "ok",
        "ai": "ok",
        "content": "ok",
        "alerts": "unavailable",
    }

    # Unauthenticated /metrics is blocked
    assert client.get("/metrics").status_code == 401

    # Valid Bearer token exposes Prometheus metrics
    metrics = client.get("/metrics", headers={"Authorization": "Bearer test-metrics-token"})
    assert metrics.status_code == 200
    text = metrics.text
    assert "saathi_http_requests_total" in text
    assert "saathi_http_request_duration_seconds" in text
    assert "saathi_dependency_up" in text

    # Swagger UI
    assert client.get("/docs").status_code == 200
