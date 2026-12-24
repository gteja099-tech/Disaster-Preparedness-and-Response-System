"""Tests for family plans, ownership, optimistic concurrency, checklist, inventory, and budget."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def _sample_plan_payload() -> dict:
    return {
        "title": "My Family Plan",
        "hazard": "flood",
        "locationId": "IN-AP-VSKP",
        "lang": "en",
        "household": {
            "adults": 2,
            "children": 1,
            "olderAdults": 1,
            "mobilitySupport": True,
            "medicationReminder": True,
            "pets": 1,
        },
        "contacts": [{"name": "Asha", "relation": "Sister", "phone": "9999999999", "outOfArea": True}],
        "meetingPoint": "Community Hall",
        "backupMeetingPoint": "Railway Station",
        "checkIn": "Every 4 hours",
        "channel": "sms",
    }


def test_plan_crud_pagination_concurrency_and_ownership(client: TestClient) -> None:
    headers_a = register_and_login(client, "owner@example.com")

    created = client.post("/plans", json=_sample_plan_payload(), headers=headers_a)
    assert created.status_code == 201
    plan = created.json()
    assert plan["version"] == 1
    assert plan["totalCount"] == len(plan["checklist"])
    assert plan["doneCount"] == 0
    checklist_ids = {item["id"] for item in plan["checklist"]}
    assert {"hh-children", "hh-older-adults", "hh-mobility", "hh-medication", "hh-pets"} <= checklist_ids

    # Paginated list
    listed = client.get("/plans?page=1&size=10")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Stale version PUT -> 409
    stale_put = client.put(
        f"/plans/{plan['id']}",
        json={"version": 99, "input": {"title": "Updated"}, "confirmReset": False},
        headers=headers_a,
    )
    assert stale_put.status_code == 409

    # Hazard change without confirmReset -> 409
    reset_needed = client.put(
        f"/plans/{plan['id']}",
        json={"version": 1, "input": {"hazard": "cyclone"}, "confirmReset": False},
        headers=headers_a,
    )
    assert reset_needed.status_code == 409
    assert reset_needed.json()["code"] == "RESET_CONFIRMATION_REQUIRED"

    # Valid non-reset update
    ok_put = client.put(
        f"/plans/{plan['id']}",
        json={"version": 1, "input": {"title": "Updated Family Plan"}, "confirmReset": False},
        headers=headers_a,
    )
    assert ok_put.status_code == 200
    assert ok_put.json()["version"] == 2
    assert ok_put.json()["input"]["title"] == "Updated Family Plan"

    # Checklist update increments version and prevents duplicate counting
    first_item_id = plan["checklist"][0]["id"]
    patch1 = client.patch(
        f"/plans/{plan['id']}/checklist/{first_item_id}",
        json={"done": True, "version": 2},
        headers=headers_a,
    )
    assert patch1.status_code == 200
    assert patch1.json()["version"] == 3
    assert patch1.json()["doneCount"] == 1

    # Marking same item done again at new version keeps doneCount == 1
    patch2 = client.patch(
        f"/plans/{plan['id']}/checklist/{first_item_id}",
        json={"done": True, "version": 3},
        headers=headers_a,
    )
    assert patch2.status_code == 200
    assert patch2.json()["doneCount"] == 1

    # Ownership check: user B cannot read or delete user A's plan
    headers_b = register_and_login(client, "other@example.com")
    assert client.get(f"/plans/{plan['id']}").status_code == 404
    assert client.delete(f"/plans/{plan['id']}?version=4", headers=headers_b).status_code == 404


def test_inventory_and_budget_paise_calculations(client: TestClient) -> None:
    headers = register_and_login(client, "budget@example.com")
    plan = client.post("/plans", json=_sample_plan_payload(), headers=headers).json()
    plan_id = plan["id"]

    put_inv = client.put(
        f"/plans/{plan_id}/inventory/water_potable",
        json={
            "version": 1,
            "ownedUnits": 2,
            "neededUnits": 12,
            "unitPricePaise": 2500,
            "priority": 1,
            "expiryDate": "2027-01-01",
        },
        headers=headers,
    )
    assert put_inv.status_code == 200

    inv_list = client.get(f"/plans/{plan_id}/inventory")
    assert inv_list.status_code == 200
    assert len(inv_list.json()["items"]) == 1

    budget = client.post(
        f"/plans/{plan_id}/budget",
        json={"budgetPaise": 50000},
        headers=headers,
    )
    assert budget.status_code == 200
    bdata = budget.json()
    assert bdata["budgetPaise"] == 50000
    assert bdata["spentPaise"] + bdata["remainingBudgetPaise"] == 50000
    assert bdata["autoPurchased"] is False
    # Sorted by priority then itemId
    priorities = [(item["priority"], item["itemId"]) for item in bdata["items"]]
    assert priorities == sorted(priorities)

    del_inv = client.delete(
        f"/plans/{plan_id}/inventory/water_potable?version=1",
        headers=headers,
    )
    assert del_inv.status_code == 200
