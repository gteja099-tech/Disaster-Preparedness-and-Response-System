"""Live MongoDB integration tests executed against an isolated disposable database.

Set ``MONGODB_URI`` or ``TEST_MONGODB_URI`` to target local MongoDB or Atlas.
Set ``SAATHI_REQUIRE_MONGO=1`` in CI to fail instead of skip if MongoDB is unreachable.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from pymongo.errors import WriteError

from saathi_db import CONFLICT, DUPLICATE, NOT_FOUND, StoreError, init_database, open_store

from conftest import (
    future_utc,
    make_sample_drill,
    make_sample_inventory_item,
    make_sample_plan,
    past_utc,
)

pytestmark = pytest.mark.mongodb


def test_connection_health_and_idempotent_init(mongo_env):
    store, db, _ = mongo_env
    health = store.health()
    assert health["status"] == "ok"
    assert set(["users", "sessions", "plans"]).issubset(set(health["collections"]))

    # Re-running init_database must succeed without dropping data.
    second = init_database(db)
    assert second["collectionsCreated"] == []
    assert set(second["collectionsUpdated"]) == {"users", "sessions", "plans"}


def test_json_schema_validator_enforced_in_mongodb(mongo_env):
    _, db, _ = mongo_env
    with pytest.raises(WriteError) as exc_info:
        db["users"].insert_one({"_id": "bad", "email": "missing-fields@example.com"})
    assert exc_info.value.code == 121


def test_duplicate_email_and_user_creation(mongo_env):
    store, db, _ = mongo_env
    indexes = db["users"].index_information()
    assert indexes["uniq_users_email_normalized"]["unique"] is True

    alice = store.create_user("Alice@Saathi.org", "argon2id$v=19$hashed")
    with pytest.raises(StoreError) as exc_info:
        store.create_user("alice@saathi.org", "argon2id$v=19$other")
    assert exc_info.value.code == DUPLICATE

    assert store.find_user("ALICE@SAATHI.ORG")["_id"] == alice["_id"]
    assert store.get_user(alice["_id"])["email"] == "Alice@Saathi.org"


def test_session_ttl_index_and_expiration(mongo_env):
    store, db, _ = mongo_env
    indexes = db["sessions"].index_information()
    assert indexes["ttl_sessions_expires_at"]["expireAfterSeconds"] == 0

    user = store.create_user("sess@saathi.org", "argon2id$v=19$hashed")
    store.put_session(
        "tok_valid",
        {"userId": user["_id"], "csrfHash": "csrf_1", "expiresAt": future_utc(15)},
    )
    store.put_session(
        "tok_expired",
        {"userId": user["_id"], "csrfHash": "csrf_2", "expiresAt": past_utc(1)},
    )

    assert store.get_session("tok_valid")["userId"] == user["_id"]
    assert store.get_session("tok_expired") is None
    assert store.delete_session("tok_valid") is True
    assert store.get_session("tok_valid") is None


def test_plan_crud_checklist_and_concurrent_updates(mongo_env):
    store, _, _ = mongo_env
    owner = store.create_user("plan@saathi.org", "argon2id$v=19$hashed")
    other = store.create_user("other@saathi.org", "argon2id$v=19$hashed")

    plan = store.create_plan(owner["_id"], make_sample_plan())
    assert plan["version"] == 1
    assert plan["doneCount"] == 1
    assert plan["totalCount"] == 3
    assert store.get_plan(other["_id"], plan["_id"]) is None

    # Simulate two devices concurrently updating different checklist items at version 1.
    def toggle(item_id: str) -> str:
        try:
            store.set_done(owner["_id"], plan["_id"], 1, item_id, True)
            return "ok"
        except StoreError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(toggle, ["chk-water", "chk-evac"]))

    assert sorted(outcomes) == [CONFLICT, "ok"]
    reloaded = store.get_plan(owner["_id"], plan["_id"])
    assert reloaded["version"] == 2
    assert reloaded["doneCount"] == 2
    assert reloaded["totalCount"] == 3

    replaced = store.replace_plan(owner["_id"], plan["_id"], 2, make_sample_plan("Updated Plan"))
    assert replaced["version"] == 3
    assert replaced["input"]["title"] == "Updated Plan"

    history = store.list_plans(owner["_id"], page=1, size=10)
    assert history["total"] == 1

    with pytest.raises(StoreError) as exc_info:
        store.delete_plan(other["_id"], plan["_id"], 3)
    assert exc_info.value.code == NOT_FOUND

    assert store.delete_plan(owner["_id"], plan["_id"], 3)["deleted"] is True


def test_inventory_and_drill_retention_in_mongodb(mongo_env):
    store, _, _ = mongo_env
    owner = store.create_user("kit@saathi.org", "argon2id$v=19$hashed")
    other = store.create_user("kit2@saathi.org", "argon2id$v=19$hashed")
    plan = store.create_plan(owner["_id"], make_sample_plan())

    item = store.put_inventory(
        owner["_id"],
        plan["_id"],
        "water-pack",
        make_sample_inventory_item(owned=1, needed=4, unit_price_paise=3000, priority="critical"),
    )
    assert item["version"] == 1

    updated = store.put_inventory(
        owner["_id"],
        plan["_id"],
        "water-pack",
        make_sample_inventory_item(owned=2, needed=4, unit_price_paise=3000, priority="critical", version=1),
    )
    assert updated["version"] == 2

    snap = store.budget_snapshot(owner["_id"], plan["_id"])
    assert snap["estimatedGapPaise"] == 6000

    with pytest.raises(StoreError) as exc_info:
        store.list_inventory(other["_id"], plan["_id"])
    assert exc_info.value.code == NOT_FOUND

    # Retention policy: keep latest 50 drill records newest-first.
    version = store.get_plan(owner["_id"], plan["_id"])["version"]
    base = datetime(2026, 7, 1, 0, 0, 0, tzinfo=timezone.utc)
    for idx in range(55):
        store.add_drill(
            owner["_id"],
            plan["_id"],
            version,
            make_sample_drill(drill_id=f"d-{idx:02d}", created_at=base + timedelta(seconds=idx)),
        )
        version += 1

    drills = store.list_drills(owner["_id"], plan["_id"], size=50)
    assert len(drills) == 50
    assert drills[0]["id"] == "d-54"
    assert drills[-1]["id"] == "d-05"
    assert store.get_drill(other["_id"], plan["_id"], "d-54") is None
    assert store.delete_drill(owner["_id"], plan["_id"], "d-54")["deleted"] is True
    assert store.delete_inventory(owner["_id"], plan["_id"], "water-pack", 2)["deleted"] is True


def test_data_persistence_across_reconnect(mongo_env):
    store, _, settings = mongo_env
    user = store.create_user("persist@saathi.org", "argon2id$v=19$hashed")
    plan = store.create_plan(user["_id"], make_sample_plan("Persistence Check"))
    store.put_inventory(user["_id"], plan["_id"], "torch", make_sample_inventory_item())
    store.add_drill(user["_id"], plan["_id"], 1, make_sample_drill(drill_id="persist-drill"))
    store.close()

    reopened = open_store(settings)
    try:
        loaded_user = reopened.find_user("persist@saathi.org")
        loaded_plan = reopened.get_plan(user["_id"], plan["_id"])
        assert loaded_user["_id"] == user["_id"]
        assert loaded_plan["input"]["title"] == "Persistence Check"
        assert loaded_plan["inventory"][0]["itemId"] == "torch"
        assert loaded_plan["drillRuns"][0]["id"] == "persist-drill"
    finally:
        reopened.close()
