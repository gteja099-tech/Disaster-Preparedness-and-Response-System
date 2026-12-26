"""Shared Pytest fixtures and helpers for saathi_db tests."""

from __future__ import annotations

import copy
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from saathi_db import DatabaseSettings, init_database, open_store


def make_sample_plan(title: str = "Monsoon Flood Plan", hazard: str = "flood") -> dict[str, Any]:
    return {
        "input": {
            "title": title,
            "hazard": hazard,
            "locationId": "IN-MH-MUM-001",
            "lang": "en",
            "household": {
                "adults": 2,
                "children": 1,
                "olderAdults": 1,
                "mobilitySupport": True,
                "medicationReminder": True,
                "pets": 1,
            },
            "contacts": [
                {
                    "name": "Asha Rao",
                    "role": "Primary Caregiver",
                    "phone": "+91-9800000001",
                    "isPrimary": True,
                },
                {
                    "name": "Vikram Rao",
                    "role": "Out-of-city Contact",
                    "phone": "+91-9800000002",
                    "isPrimary": False,
                },
            ],
            "meetingPoint": "Community Hall Gate 2",
            "backupMeetingPoint": "Railway Station West Plaza",
            "checkIn": "Every 6 hours",
            "channel": "sms",
        },
        "guide": {"steps": ["Move documents to waterproof pouch", "Charge power banks"]},
        "summary": "Household flood readiness checklist with mobility and medication steps.",
        "summaryMode": "template",
        "checklist": [
            {
                "id": "chk-water",
                "label": "Store 3 days of drinking water",
                "note": "4L per person per day",
                "category": "supplies",
                "done": False,
                "sourceIds": ["ndma-flood-01"],
            },
            {
                "id": "chk-meds",
                "label": "Pack 7-day medication kit",
                "note": "Include prescriptions",
                "category": "health",
                "done": True,
                "sourceIds": ["ndma-health-02"],
            },
            {
                "id": "chk-evac",
                "label": "Verify accessible evacuation route",
                "note": "Step-free path for mobility support",
                "category": "evacuation",
                "done": False,
                "sourceIds": ["ndma-evac-03"],
            },
        ],
        "communication": {"fallback": "SMS to out-of-city contact"},
        "messages": [{"role": "assistant", "content": "Keep go-bag near the front door."}],
    }


def make_sample_inventory_item(
    *,
    owned: int = 2,
    needed: int = 5,
    unit_price_paise: int = 4500,
    priority: str = "critical",
    expiry_date: str | None = "2027-06-30",
    version: int | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ownedUnits": owned,
        "neededUnits": needed,
        "unitPricePaise": unit_price_paise,
        "priority": priority,
        "expiryDate": expiry_date,
    }
    if version is not None:
        payload["version"] = version
    return payload


def make_sample_drill(
    *,
    drill_id: str | None = None,
    created_at: datetime | None = None,
    scenarios: list[str] | None = None,
    checks: list[dict[str, Any]] | None = None,
    gaps: list[str] | None = None,
    total: int = 3,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "scenarios": scenarios if scenarios is not None else ["power_cut", "flood_warning"],
        "checks": checks if checks is not None else [{"id": "c1", "passed": True}],
        "gaps": gaps if gaps is not None else ["Need backup flashlight batteries"],
        "total": total,
    }
    if drill_id is not None:
        payload["id"] = drill_id
    if created_at is not None:
        payload["createdAt"] = created_at
    return payload


# ---------------------------------------------------------------------------
# Live MongoDB disposable database fixture (for integration tests)
# ---------------------------------------------------------------------------


@pytest.fixture()
def mongo_env():
    """Provide an isolated disposable MongoDB database, skipped if unreachable."""
    try:
        from dotenv import load_dotenv
        from pathlib import Path

        root_env = Path(__file__).resolve().parents[2] / ".env"
        if root_env.is_file():
            load_dotenv(dotenv_path=root_env, override=False)
    except Exception:
        pass
    uri = os.getenv("TEST_MONGODB_URI") or os.getenv("MONGODB_URI") or "mongodb://127.0.0.1:27017"
    db_name = f"saathi_test_{uuid.uuid4().hex[:12]}"
    require_mongo = os.getenv("SAATHI_REQUIRE_MONGO", "").strip() == "1"

    probe = MongoClient(
        uri,
        serverSelectionTimeoutMS=8000,
        connectTimeoutMS=8000,
        socketTimeoutMS=15000,
        tz_aware=True,
    )
    try:
        probe.admin.command("ping")
    except PyMongoError as exc:
        probe.close()
        message = f"MongoDB server not reachable at configured URI ({type(exc).__name__})."
        if require_mongo:
            pytest.fail(message)
        pytest.skip(message)

    settings = DatabaseSettings(
        mongodb_uri=uri,
        mongodb_db=db_name,
        app_env="test",
        server_selection_timeout_ms=8000,
        connect_timeout_ms=8000,
        socket_timeout_ms=15000,
    )
    store = open_store(settings)
    init_database(probe[db_name])
    try:
        yield store, probe[db_name], settings
    finally:
        store.close()
        probe.drop_database(db_name)
        probe.close()


# ---------------------------------------------------------------------------
# Minimal in-memory PyMongo-like fake (for fast unit tests without mongod)
# ---------------------------------------------------------------------------


class _DeleteResult:
    def __init__(self, count: int) -> None:
        self.deleted_count = count


class _UpdateResult:
    def __init__(self, matched: int, modified: int) -> None:
        self.matched_count = matched
        self.modified_count = modified


class _FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, keys: list[tuple[str, int]]) -> _FakeCursor:
        # Apply stable sorts from least significant key to most significant.
        for field, direction in reversed(keys):
            self._docs.sort(key=lambda d: d.get(field), reverse=(direction < 0))
        return self

    def skip(self, count: int) -> _FakeCursor:
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> _FakeCursor:
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


def _get_nested(doc: dict[str, Any], path: str) -> Any:
    parts = path.split(".")
    cur: Any = doc
    for i, part in enumerate(parts):
        if isinstance(cur, list):
            return [_get_nested(el, ".".join(parts[i:])) for el in cur if isinstance(el, dict)]
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _matches_filter(doc: dict[str, Any], flt: dict[str, Any]) -> bool:
    for key, expected in flt.items():
        if key == "$expr":
            # Only handles {"$lt": [{"$size": {"$ifNull": ["$field", []]}}, limit]}
            lt = expected["$lt"]
            field = lt[0]["$size"]["$ifNull"][0].lstrip("$")
            limit = lt[1]
            if len(doc.get(field, []) or []) >= limit:
                return False
            continue
        if isinstance(expected, dict) and "$ne" in expected:
            actual = _get_nested(doc, key)
            target = expected["$ne"]
            if isinstance(actual, list):
                if target in actual:
                    return False
            elif actual == target:
                return False
            continue
        if isinstance(expected, dict) and "$elemMatch" in expected:
            arr = doc.get(key, [])
            if not isinstance(arr, list):
                return False
            if not any(
                isinstance(el, dict) and _matches_filter(el, expected["$elemMatch"])
                for el in arr
            ):
                return False
            continue
        actual = _get_nested(doc, key)
        if isinstance(actual, list) and not isinstance(expected, list):
            if expected not in actual:
                return False
        elif actual != expected:
            return False
    return True


def _apply_projection(doc: dict[str, Any], projection: dict[str, Any] | None, flt: dict[str, Any]) -> dict[str, Any]:
    copied = copy.deepcopy(doc)
    if not projection:
        return copied
    out: dict[str, Any] = {"_id": copied["_id"]}
    for key, spec in projection.items():
        if spec == 1:
            if "." in key:
                parts = key.split(".")
                if parts[1] == "$":
                    arr = copied.get(parts[0], [])
                    target_id = flt.get(f"{parts[0]}.id")
                    out[parts[0]] = [el for el in arr if el.get("id") == target_id][:1]
                else:
                    arr = copied.get(parts[0], [])
                    if isinstance(arr, list):
                        out[parts[0]] = [{parts[1]: el.get(parts[1])} for el in arr if isinstance(el, dict)]
            else:
                if key in copied:
                    out[key] = copied[key]
        elif isinstance(spec, dict) and "$slice" in spec:
            out[key] = copied.get(key, [])[: spec["$slice"]]
    return out


class InMemoryCollection:
    def __init__(self, name: str, unique_fields: tuple[str, ...] = ()) -> None:
        self.name = name
        self._unique_fields = unique_fields
        self._docs: list[dict[str, Any]] = []

    def insert_one(self, doc: dict[str, Any]) -> None:
        if any(existing["_id"] == doc["_id"] for existing in self._docs):
            raise DuplicateKeyError("duplicate _id")
        for field in self._unique_fields:
            if any(existing.get(field) == doc.get(field) for existing in self._docs):
                raise DuplicateKeyError(f"duplicate {field}")
        self._docs.append(copy.deepcopy(doc))

    def find_one(self, flt: dict[str, Any], projection: dict[str, Any] | None = None):
        for doc in self._docs:
            if _matches_filter(doc, flt):
                return _apply_projection(doc, projection, flt)
        return None

    def find(self, flt: dict[str, Any]) -> _FakeCursor:
        return _FakeCursor([copy.deepcopy(doc) for doc in self._docs if _matches_filter(doc, flt)])

    def count_documents(self, flt: dict[str, Any]) -> int:
        return sum(1 for doc in self._docs if _matches_filter(doc, flt))

    def delete_one(self, flt: dict[str, Any]) -> _DeleteResult:
        for idx, doc in enumerate(self._docs):
            if _matches_filter(doc, flt):
                del self._docs[idx]
                return _DeleteResult(1)
        return _DeleteResult(0)

    def _apply_update(self, doc: dict[str, Any], flt: dict[str, Any], update: Any) -> None:
        if isinstance(update, list):
            # Handles ChecklistRepository atomic aggregation pipeline update.
            stage0 = update[0]["$set"]
            map_spec = stage0["checklist"]["$map"]
            cond_eq = map_spec["in"]["$cond"][0]["$eq"]
            target_item_id = cond_eq[1]
            new_done = map_spec["in"]["$cond"][1]["$mergeObjects"][1]["done"]
            for item in doc["checklist"]:
                if item["id"] == target_item_id:
                    item["done"] = new_done
            doc["updatedAt"] = stage0["updatedAt"]
            doc["version"] = doc["version"] + 1
            doc["totalCount"] = len(doc["checklist"])
            doc["doneCount"] = sum(1 for item in doc["checklist"] if item.get("done") is True)
            return

        if "$set" in update:
            for key, val in update["$set"].items():
                if key == "inventory.$":
                    match = flt["inventory"]["$elemMatch"]
                    for idx, item in enumerate(doc["inventory"]):
                        if _matches_filter(item, match):
                            doc["inventory"][idx] = copy.deepcopy(val)
                            break
                else:
                    doc[key] = copy.deepcopy(val)
        if "$inc" in update:
            for key, inc in update["$inc"].items():
                doc[key] = doc.get(key, 0) + inc
        if "$push" in update:
            for key, spec in update["$push"].items():
                arr = doc.setdefault(key, [])
                if isinstance(spec, dict) and "$each" in spec:
                    entries = [copy.deepcopy(x) for x in spec["$each"]]
                    pos = spec.get("$position")
                    if pos == 0:
                        arr[0:0] = entries
                    else:
                        arr.extend(entries)
                    if "$slice" in spec:
                        del arr[spec["$slice"] :]
                else:
                    arr.append(copy.deepcopy(spec))
        if "$pull" in update:
            for key, criteria in update["$pull"].items():
                arr = doc.get(key, [])
                doc[key] = [el for el in arr if not _matches_filter(el, criteria)]

    def update_one(self, flt: dict[str, Any], update: Any) -> _UpdateResult:
        for doc in self._docs:
            if _matches_filter(doc, flt):
                self._apply_update(doc, flt, update)
                return _UpdateResult(1, 1)
        return _UpdateResult(0, 0)

    def find_one_and_update(
        self,
        flt: dict[str, Any],
        update: Any,
        *,
        return_document: ReturnDocument = ReturnDocument.BEFORE,
    ):
        for doc in self._docs:
            if _matches_filter(doc, flt):
                before = copy.deepcopy(doc)
                self._apply_update(doc, flt, update)
                return copy.deepcopy(doc) if return_document == ReturnDocument.AFTER else before
        return None


class InMemoryDatabase:
    def __init__(self, name: str = "saathi_unit_test") -> None:
        self.name = name
        self.closed = False
        self._cols: dict[str, InMemoryCollection] = {
            "users": InMemoryCollection("users", unique_fields=("emailNormalized",)),
            "sessions": InMemoryCollection("sessions"),
            "plans": InMemoryCollection("plans"),
        }

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._cols:
            self._cols[name] = InMemoryCollection(name)
        return self._cols[name]

    def command(self, name: str) -> dict[str, Any]:
        if name == "ping":
            return {"ok": 1}
        raise ValueError(f"Unsupported command: {name}")

    def list_collection_names(self) -> list[str]:
        return list(self._cols.keys())


class InMemoryClient:
    def __init__(self) -> None:
        self._dbs: dict[str, InMemoryDatabase] = {}
        self.closed = False

    def __getitem__(self, name: str) -> InMemoryDatabase:
        if name not in self._dbs:
            self._dbs[name] = InMemoryDatabase(name)
        return self._dbs[name]

    def close(self) -> None:
        self.closed = True


@pytest.fixture()
def unit_store():
    """Fast in-memory store fixture for unit testing repository contracts."""
    client = InMemoryClient()
    settings = DatabaseSettings(mongodb_uri="mongodb://127.0.0.1:27017", mongodb_db="saathi_unit")
    store = open_store(settings, client=client)  # type: ignore[arg-type]
    yield store
    store.close()


def future_utc(minutes: int = 30) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def past_utc(minutes: int = 5) -> datetime:
    return datetime.now(timezone.utc) - timedelta(minutes=minutes)
