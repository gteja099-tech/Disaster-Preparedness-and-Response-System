"""Unit tests exercising the full SaathiStore contract via InMemoryClient.

These tests verify repository logic, validation, ownership boundaries,
optimistic concurrency, integer-paise budgeting, and the 50-drill retention
policy without requiring a live MongoDB daemon. Live PyMongo integration
tests reside in ``test_mongodb_integration.py``.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from saathi_db import CONFLICT, DUPLICATE, INVALID, NOT_FOUND, StoreError

from conftest import (
    future_utc,
    make_sample_drill,
    make_sample_inventory_item,
    make_sample_plan,
    past_utc,
)


def test_user_lifecycle_and_duplicate_email(unit_store):
    user = unit_store.create_user("Alice@Example.com", "argon2id$v=19$hash_placeholder_1")
    assert user["emailNormalized"] == "alice@example.com"
    assert user["createdAt"].endswith("Z")
    json.dumps(user)

    with pytest.raises(StoreError) as exc_info:
        unit_store.create_user("alice@example.com", "argon2id$v=19$hash_placeholder_2")
    assert exc_info.value.code == DUPLICATE

    assert unit_store.find_user("  ALICE@example.COM ")["_id"] == user["_id"]
    assert unit_store.get_user(user["_id"])["email"] == "Alice@Example.com"
    assert unit_store.get_user("missing-id") is None


def test_session_lifecycle_and_explicit_expiry(unit_store):
    user = unit_store.create_user("bob@example.com", "argon2id$v=19$hash_placeholder")
    sess = unit_store.put_session(
        "sha256_token_digest_1",
        {"userId": user["_id"], "csrfHash": "sha256_csrf_1", "expiresAt": future_utc(60)},
    )
    assert sess["_id"] == "sha256_token_digest_1"
    assert unit_store.get_session("sha256_token_digest_1")["userId"] == user["_id"]

    with pytest.raises(StoreError) as exc_info:
        unit_store.put_session(
            "sha256_token_digest_1",
            {"userId": user["_id"], "csrfHash": "other", "expiresAt": future_utc(60)},
        )
    assert exc_info.value.code == DUPLICATE

    # Expired session must be rejected explicitly by get_session and removed.
    unit_store.put_session(
        "sha256_expired",
        {"userId": user["_id"], "csrfHash": "sha256_csrf_exp", "expiresAt": past_utc(5)},
    )
    assert unit_store.get_session("sha256_expired") is None
    assert unit_store.delete_session("sha256_expired") is False

    assert unit_store.delete_session("sha256_token_digest_1") is True
    assert unit_store.get_session("sha256_token_digest_1") is None


def test_plan_crud_pagination_and_ownership(unit_store):
    alice = unit_store.create_user("a@example.com", "hash_a_1234567890")
    bob = unit_store.create_user("b@example.com", "hash_b_1234567890")

    p1 = unit_store.create_plan(alice["_id"], make_sample_plan("Plan 1"))
    p2 = unit_store.create_plan(alice["_id"], make_sample_plan("Plan 2", hazard="earthquake"))
    p3 = unit_store.create_plan(alice["_id"], make_sample_plan("Plan 3", hazard="cyclone"))

    assert p1["version"] == 1
    assert p1["doneCount"] == 1
    assert p1["totalCount"] == 3
    json.dumps(p1)

    # Bob cannot read Alice's plan.
    assert unit_store.get_plan(bob["_id"], p1["_id"]) is None

    # Pagination scoped strictly to owner.
    page1 = unit_store.list_plans(alice["_id"], page=1, size=2)
    assert page1["total"] == 3
    assert page1["totalPages"] == 2
    assert page1["hasNext"] is True
    assert len(page1["items"]) == 2
    assert unit_store.list_plans(bob["_id"], page=1, size=10)["total"] == 0

    # Replace plan preserves inventory & drills if omitted, bumps version.
    item = unit_store.put_inventory(alice["_id"], p1["_id"], "water", make_sample_inventory_item())
    updated = unit_store.replace_plan(alice["_id"], p1["_id"], 1, make_sample_plan("Plan 1 Revised"))
    assert updated["version"] == 2
    assert updated["input"]["title"] == "Plan 1 Revised"
    assert len(updated["inventory"]) == 1
    assert updated["inventory"][0]["itemId"] == item["itemId"]

    # Stale version replace raises CONFLICT.
    with pytest.raises(StoreError) as exc_info:
        unit_store.replace_plan(alice["_id"], p1["_id"], 1, make_sample_plan("Stale"))
    assert exc_info.value.code == CONFLICT

    # Unauthorized replace/delete raises NOT_FOUND.
    with pytest.raises(StoreError) as exc_info:
        unit_store.replace_plan(bob["_id"], p1["_id"], 2, make_sample_plan("Hijack"))
    assert exc_info.value.code == NOT_FOUND
    with pytest.raises(StoreError) as exc_info:
        unit_store.delete_plan(bob["_id"], p1["_id"], 2)
    assert exc_info.value.code == NOT_FOUND

    # Versioned delete.
    with pytest.raises(StoreError) as exc_info:
        unit_store.delete_plan(alice["_id"], p2["_id"], 99)
    assert exc_info.value.code == CONFLICT
    assert unit_store.delete_plan(alice["_id"], p2["_id"], 1)["deleted"] is True
    assert unit_store.get_plan(alice["_id"], p2["_id"]) is None
    assert unit_store.get_plan(alice["_id"], p3["_id"]) is not None


def test_checklist_atomic_updates_and_conflicts(unit_store):
    alice = unit_store.create_user("chk@example.com", "hash_chk_1234567")
    bob = unit_store.create_user("chk2@example.com", "hash_chk_7654321")
    plan = unit_store.create_plan(alice["_id"], make_sample_plan())

    after = unit_store.set_done(alice["_id"], plan["_id"], 1, "chk-water", True)
    assert after["version"] == 2
    assert after["doneCount"] == 2
    assert after["totalCount"] == 3

    # Stale device attempting update with version 1 hits CONFLICT.
    with pytest.raises(StoreError) as exc_info:
        unit_store.set_done(alice["_id"], plan["_id"], 1, "chk-evac", True)
    assert exc_info.value.code == CONFLICT

    # Missing item id -> NOT_FOUND.
    with pytest.raises(StoreError) as exc_info:
        unit_store.set_done(alice["_id"], plan["_id"], 2, "chk-missing", True)
    assert exc_info.value.code == NOT_FOUND

    # Non-owner -> NOT_FOUND.
    with pytest.raises(StoreError) as exc_info:
        unit_store.set_done(bob["_id"], plan["_id"], 2, "chk-evac", True)
    assert exc_info.value.code == NOT_FOUND


def test_inventory_versioning_and_budget_snapshot(unit_store):
    alice = unit_store.create_user("inv@example.com", "hash_inv_1234567")
    bob = unit_store.create_user("inv2@example.com", "hash_inv_7654321")
    plan = unit_store.create_plan(alice["_id"], make_sample_plan())

    created = unit_store.put_inventory(
        alice["_id"],
        plan["_id"],
        "water-jug",
        make_sample_inventory_item(owned=2, needed=5, unit_price_paise=4500, priority="critical"),
    )
    assert created["version"] == 1
    assert unit_store.get_plan(alice["_id"], plan["_id"])["version"] == 1  # Independent version

    # Duplicate create without version raises CONFLICT.
    with pytest.raises(StoreError) as exc_info:
        unit_store.put_inventory(alice["_id"], plan["_id"], "water-jug", make_sample_inventory_item())
    assert exc_info.value.code == CONFLICT

    updated = unit_store.put_inventory(
        alice["_id"],
        plan["_id"],
        "water-jug",
        make_sample_inventory_item(owned=4, needed=5, unit_price_paise=4500, priority="critical", version=1),
    )
    assert updated["version"] == 2

    # Stale item version update -> CONFLICT.
    with pytest.raises(StoreError) as exc_info:
        unit_store.put_inventory(
            alice["_id"],
            plan["_id"],
            "water-jug",
            make_sample_inventory_item(owned=5, needed=5, unit_price_paise=4500, version=1),
        )
    assert exc_info.value.code == CONFLICT

    unit_store.put_inventory(
        alice["_id"],
        plan["_id"],
        "first-aid",
        make_sample_inventory_item(owned=2, needed=2, unit_price_paise=12000, priority="high"),
    )

    # Unauthorized inventory access rejected.
    with pytest.raises(StoreError) as exc_info:
        unit_store.list_inventory(bob["_id"], plan["_id"])
    assert exc_info.value.code == NOT_FOUND

    snap = unit_store.budget_snapshot(alice["_id"], plan["_id"])
    assert snap["currency"] == "INR"
    assert snap["unit"] == "paise"
    assert snap["itemCount"] == 2
    assert snap["readyItemCount"] == 1
    assert snap["totalMissingUnits"] == 1
    assert snap["estimatedGapPaise"] == 4500
    assert snap["totalRequiredPaise"] == 5 * 4500 + 2 * 12000
    assert snap["byPriority"]["critical"]["estimatedGapPaise"] == 4500
    assert snap["byPriority"]["high"]["estimatedGapPaise"] == 0
    json.dumps(snap)

    # Delete requires matching item version.
    with pytest.raises(StoreError) as exc_info:
        unit_store.delete_inventory(alice["_id"], plan["_id"], "water-jug", 1)
    assert exc_info.value.code == CONFLICT
    assert unit_store.delete_inventory(alice["_id"], plan["_id"], "water-jug", 2)["deleted"] is True
    assert len(unit_store.list_inventory(alice["_id"], plan["_id"])) == 1


def test_drill_history_and_50_record_retention(unit_store):
    alice = unit_store.create_user("drill@example.com", "hash_drill_12345")
    bob = unit_store.create_user("drill2@example.com", "hash_drill_54321")
    plan = unit_store.create_plan(alice["_id"], make_sample_plan())
    version = plan["version"]

    base = datetime(2026, 6, 1, 0, 0, 0, tzinfo=timezone.utc)
    for i in range(55):
        saved = unit_store.add_drill(
            alice["_id"],
            plan["_id"],
            version,
            make_sample_drill(drill_id=f"drill-{i:02d}", created_at=base + timedelta(minutes=i)),
        )
        assert saved["planVersion"] == version
        version += 1

    all_drills = unit_store.list_drills(alice["_id"], plan["_id"], size=50)
    assert len(all_drills) == 50
    assert all_drills[0]["id"] == "drill-54"
    assert all_drills[-1]["id"] == "drill-05"

    assert unit_store.get_drill(alice["_id"], plan["_id"], "drill-54")["id"] == "drill-54"
    assert unit_store.get_drill(alice["_id"], plan["_id"], "drill-00") is None
    assert unit_store.get_drill(bob["_id"], plan["_id"], "drill-54") is None

    with pytest.raises(StoreError) as exc_info:
        unit_store.add_drill(alice["_id"], plan["_id"], version, make_sample_drill(drill_id="drill-54"))
    assert exc_info.value.code == DUPLICATE

    assert unit_store.delete_drill(alice["_id"], plan["_id"], "drill-54")["deleted"] is True
    assert unit_store.get_drill(alice["_id"], plan["_id"], "drill-54") is None


def test_health_and_validation_guard(unit_store):
    status = unit_store.health()
    assert status["status"] == "ok"
    assert status["database"] == "saathi_unit"
    assert "latencyMs" in status

    user = unit_store.create_user("sec@example.com", "hash_sec_1234567")
    bad_plan = make_sample_plan()
    bad_plan["messages"].append({"role": "user", "rawPrompt": "must not store"})
    with pytest.raises(StoreError) as exc_info:
        unit_store.create_plan(user["_id"], bad_plan)
    assert exc_info.value.code == INVALID
