"""Repository for atomic checklist completion updates inside ``plans``."""

from __future__ import annotations

from typing import Any

from pymongo import ReturnDocument
from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from ..exceptions import CONFLICT, NOT_FOUND, StoreError, map_mongo_error
from ..validators import (
    MAX_ID_LEN,
    require_non_empty_str,
    require_strict_bool,
    require_strict_int,
    serialize_doc,
    utc_now,
)


class ChecklistRepository:
    """Atomic checklist progress updates guarded by owner and plan version."""

    def __init__(self, collection: Collection[dict[str, Any]]) -> None:
        self._col = collection

    def set_done(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        item_id: str,
        done: bool,
    ) -> dict[str, Any]:
        """Atomically toggle a checklist item and recalculate ``doneCount``/``totalCount``."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        expected_version = require_strict_int(version, "version", min_value=1)
        cleaned_item = require_non_empty_str(item_id, "itemId", max_len=MAX_ID_LEN)
        done_flag = require_strict_bool(done, "done")
        now = utc_now()

        # Single atomic aggregation-pipeline update prevents race conditions across devices.
        pipeline: list[dict[str, Any]] = [
            {
                "$set": {
                    "checklist": {
                        "$map": {
                            "input": "$checklist",
                            "as": "item",
                            "in": {
                                "$cond": [
                                    {"$eq": ["$$item.id", cleaned_item]},
                                    {"$mergeObjects": ["$$item", {"done": done_flag}]},
                                    "$$item",
                                ]
                            },
                        }
                    },
                    "updatedAt": now,
                    "version": {"$add": ["$version", 1]},
                }
            },
            {
                "$set": {
                    "totalCount": {"$size": "$checklist"},
                    "doneCount": {
                        "$size": {
                            "$filter": {
                                "input": "$checklist",
                                "as": "item",
                                "cond": {"$eq": ["$$item.done", True]},
                            }
                        }
                    },
                }
            },
        ]

        try:
            updated = self._col.find_one_and_update(
                {
                    "_id": cleaned_plan,
                    "ownerId": cleaned_owner,
                    "version": expected_version,
                    "checklist.id": cleaned_item,
                },
                pipeline,
                return_document=ReturnDocument.AFTER,
            )
            if updated is not None:
                return serialize_doc(updated)

            existing = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"_id": 1, "version": 1, "checklist.id": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="checklist update") from exc

        if existing is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        if existing.get("version") != expected_version:
            raise StoreError(
                CONFLICT,
                "Plan version conflict; reload the latest plan before updating checklist.",
                details={"currentVersion": existing.get("version")},
            )
        raise StoreError(NOT_FOUND, "Checklist item not found.")
