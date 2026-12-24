"""Repository for embedded family drill history inside ``plans`` (retains latest 50)."""

from __future__ import annotations

from typing import Any

from pymongo import ReturnDocument
from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from ..exceptions import CONFLICT, DUPLICATE, NOT_FOUND, StoreError, map_mongo_error
from ..validators import (
    MAX_DRILL_RUNS,
    MAX_ID_LEN,
    require_non_empty_str,
    require_strict_int,
    serialize_doc,
    utc_now,
    validate_drill_run,
)


class DrillRepository:
    """Owner-scoped drill history management with a strict 50-record retention policy.

    New drills are prepended at index 0 with ``$push`` + ``$position: 0`` + ``$slice: 50``,
    keeping the latest 50 drill records newest-first atomically.
    """

    def __init__(self, collection: Collection[dict[str, Any]]) -> None:
        self._col = collection

    def add_drill(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        run: dict[str, Any],
    ) -> dict[str, Any]:
        """Atomically record a family drill run and retain only the latest 50 entries."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        expected_version = require_strict_int(version, "version", min_value=1)
        drill_doc = validate_drill_run(run, plan_version=expected_version)
        now = utc_now()

        try:
            updated = self._col.find_one_and_update(
                {
                    "_id": cleaned_plan,
                    "ownerId": cleaned_owner,
                    "version": expected_version,
                    "drillRuns.id": {"$ne": drill_doc["id"]},
                },
                {
                    "$push": {
                        "drillRuns": {
                            "$each": [drill_doc],
                            "$position": 0,
                            "$slice": MAX_DRILL_RUNS,
                        }
                    },
                    "$inc": {"version": 1},
                    "$set": {"updatedAt": now},
                },
                return_document=ReturnDocument.AFTER,
            )
            if updated is not None:
                return serialize_doc(drill_doc)

            existing = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"_id": 1, "version": 1, "drillRuns.id": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="drill creation") from exc

        if existing is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        if existing.get("version") != expected_version:
            raise StoreError(
                CONFLICT,
                "Plan version conflict; reload the latest plan before saving drill results.",
                details={"currentVersion": existing.get("version")},
            )
        for entry in existing.get("drillRuns", []):
            if entry.get("id") == drill_doc["id"]:
                raise StoreError(DUPLICATE, "Drill record with this id already exists.")
        raise StoreError(CONFLICT, "Drill record could not be saved due to concurrent modification.")

    def list_drills(self, owner_id: str, plan_id: str, size: int = MAX_DRILL_RUNS) -> list[dict[str, Any]]:
        """Return up to ``size`` (max 50) most recent drill runs for an owned plan."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        limit = require_strict_int(size, "size", min_value=1, max_value=MAX_DRILL_RUNS)

        try:
            doc = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"drillRuns": {"$slice": limit}},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="drill listing") from exc
        if doc is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        return serialize_doc(doc.get("drillRuns", [])[:limit])

    def get_drill(self, owner_id: str, plan_id: str, drill_id: str) -> dict[str, Any] | None:
        """Return a single drill run by id for an owned plan, or ``None`` if absent."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        cleaned_drill = require_non_empty_str(drill_id, "drillId", max_len=MAX_ID_LEN)

        try:
            doc = self._col.find_one(
                {
                    "_id": cleaned_plan,
                    "ownerId": cleaned_owner,
                    "drillRuns.id": cleaned_drill,
                },
                {"drillRuns.$": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="drill lookup") from exc
        if doc is None:
            return None
        runs = doc.get("drillRuns", [])
        if not runs:
            return None
        return serialize_doc(runs[0])

    def delete_drill(self, owner_id: str, plan_id: str, drill_id: str) -> dict[str, Any]:
        """Atomically delete a single drill record from an owned plan."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        cleaned_drill = require_non_empty_str(drill_id, "drillId", max_len=MAX_ID_LEN)

        try:
            result = self._col.update_one(
                {
                    "_id": cleaned_plan,
                    "ownerId": cleaned_owner,
                    "drillRuns.id": cleaned_drill,
                },
                {
                    "$pull": {"drillRuns": {"id": cleaned_drill}},
                    "$set": {"updatedAt": utc_now()},
                },
            )
            if result.matched_count == 1:
                return {"deleted": True, "id": cleaned_drill}

            exists = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"_id": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="drill deletion") from exc

        if exists is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        raise StoreError(NOT_FOUND, "Drill record not found.")
