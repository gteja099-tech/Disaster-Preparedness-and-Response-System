"""Tests for public disaster guidance, helplines, and official alerts adapter."""

from __future__ import annotations

import json
from fastapi.testclient import TestClient
import httpx
import pytest

from saathi_api.services.alerts import AlertsService
from saathi_api.services.catalog import CatalogService


def test_locations_guides_and_helplines(client: TestClient) -> None:
    locs = client.get("/locations")
    assert locs.status_code == 200
    loc_ids = {item["locationId"] for item in locs.json()["items"]}
    assert {"IN-AP-VSKP", "IN-TS-HYD", "IN-GENERAL"} <= loc_ids

    guide = client.get("/guides?hazard=flood&locationId=IN-AP-VSKP&lang=en")
    assert guide.status_code == 200
    data = guide.json()
    for field in (
        "hazard",
        "locationId",
        "requestedLang",
        "contentLang",
        "revision",
        "title",
        "before",
        "during",
        "after",
        "evacuation",
        "firstAid",
        "supplies",
        "sources",
        "notice",
    ):
        assert field in data
    assert len(data["before"]) > 0
    assert len(data["before"][0]["sourceIds"]) > 0
    assert len(data["sources"]) > 0

    # Multilingual fallback or native (release catalog has approved en; drafts stay excluded)
    hi_guide = client.get("/guides?hazard=flood&locationId=IN-GENERAL&lang=hi")
    assert hi_guide.status_code == 200
    hi_data = hi_guide.json()
    assert hi_data["requestedLang"] == "hi"
    assert hi_data["contentLang"] in {"hi", "en"}
    if hi_data["contentLang"] != "hi":
        assert hi_data["verifiedTranslation"] is False
        assert "translation is not yet published" in hi_data["notice"].lower()

    # Helplines
    helplines = client.get("/helplines?locationId=IN-AP-VSKP")
    assert helplines.status_code == 200
    numbers = {item["number"] for item in helplines.json()["items"]}
    assert "112" in numbers


def test_guides_available_without_ai_or_db(test_settings) -> None:  # type: ignore[no-untyped-def]
    from saathi_api.main import create_app

    app = create_app(store=None, engine=None, settings=test_settings)
    with TestClient(app) as tc:
        res = tc.get("/guides?hazard=cyclone&locationId=IN-AP-VSKP&lang=en")
        assert res.status_code == 200
        assert res.json()["hazard"] == "cyclone"


def test_alerts_unconfigured_and_unsupported(client: TestClient) -> None:
    unconf = client.get("/alerts?locationId=IN-AP-VSKP")
    assert unconf.status_code == 200
    assert unconf.json()["status"] == "unavailable"
    assert unconf.json()["items"] == []

    unsup = client.get("/alerts?locationId=XX-UNKNOWN")
    assert unsup.status_code == 200
    assert unsup.json()["status"] == "unsupported"


@pytest.mark.anyio
async def test_alerts_live_dedup_expiry_cancel_and_stale() -> None:
    catalog = CatalogService()
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            payload = {
                "items": [
                    {
                        "id": "alert-1",
                        "hazard": "flood",
                        "locationId": "IN-AP-VSKP",
                        "severity": "orange",
                        "headline": "Heavy Rain Warning",
                        "issuer": "IMD",
                        "expiresAt": "2099-01-01T00:00:00Z",
                    },
                    {
                        "id": "alert-1",
                        "hazard": "flood",
                        "locationId": "IN-AP-VSKP",
                        "severity": "orange",
                        "headline": "Duplicate Heavy Rain Warning",
                        "issuer": "IMD",
                        "expiresAt": "2099-01-01T00:00:00Z",
                    },
                    {
                        "id": "alert-expired",
                        "hazard": "flood",
                        "locationId": "IN-AP-VSKP",
                        "headline": "Old Warning",
                        "expiresAt": "2020-01-01T00:00:00Z",
                    },
                    {
                        "id": "alert-to-cancel",
                        "hazard": "flood",
                        "locationId": "IN-AP-VSKP",
                        "headline": "Cancelled Warning",
                        "expiresAt": "2099-01-01T00:00:00Z",
                    },
                    {
                        "id": "cancel-1",
                        "status": "cancelled",
                        "cancelsAlertId": "alert-to-cancel",
                    },
                ]
            }
            return httpx.Response(200, content=json.dumps(payload))
        raise httpx.ReadTimeout("Simulated timeout")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http_client:
        svc = AlertsService(
            catalog=catalog,
            provider_url="https://alerts.example.gov.in/feed",
            http_client=http_client,
        )
        live = await svc.get_alerts("IN-AP-VSKP", "flood")
        assert live["status"] == "live"
        assert len(live["items"]) == 1
        assert live["items"][0]["id"] == "alert-1"
        assert live["lastSuccessAt"] is not None

        stale = await svc.get_alerts("IN-AP-VSKP", "flood")
        assert stale["status"] == "stale"
        assert len(stale["items"]) == 1
