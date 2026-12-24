"""Repository for household emergency plans (``plans`` collection)."""

from __future__ import annotations

import math
from typing import Any

from pymongo import DESCENDING, ReturnDocument
from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from ..exceptions import CONFLICT, NOT_FOUND, StoreError, map_mongo_error
from ..validators import (
    MAX_ID_LEN,
    new_id,
    require_non_empty_str,
    require_strict_int,
    serialize_doc,
    utc_now,
    validate_plan_payload,
)


class PlanRepository:
    """Owner-scoped CRUD and paginated history for ``plans`` documents."""

    def __init__(self, collection: Collection[dict[str, Any]]) -> None:
        self._col = collection

    def create_plan(self, owner_id: str, plan: dict[str, Any]) -> dict[str, Any]:
        """Create a new emergency plan owned by ``owner_id`` at version 1."""
        fields = validate_plan_payload(owner_id, plan, plan_version=1)
        now = utc_now()
        doc: dict[str, Any] = {
            "_id": new_id(),
            "version": 1,
            "createdAt": now,
            "updatedAt": now,
            **fields,
        }
        try:
            self._col.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="plan creation") from exc
        return serialize_doc(doc)

    def get_plan(self, owner_id: str, plan_id: str) -> dict[str, Any] | None:
        """Fetch a single plan strictly scoped to ``owner_id``."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        try:
            doc = self._col.find_one({"_id": cleaned_plan, "ownerId": cleaned_owner})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="plan lookup") from exc
        return serialize_doc(doc) if doc is not None else None

    def list_plans(self, owner_id: str, page: int = 1, size: int = 20) -> dict[str, Any]:
        """Return paginated plan history for ``owner_id`` ordered by newest update."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        page_num = require_strict_int(page, "page", min_value=1, max_value=100_000)
        page_size = require_strict_int(size, "size", min_value=1, max_value=100)
        skip = (page_num - 1) * page_size
        query = {"ownerId": cleaned_owner}
        try:
            total = self._col.count_documents(query)
            cursor = (
                self._col.find(query)
                .sort([("updatedAt", DESCENDING), ("_id", DESCENDING)])
                .skip(skip)
                .limit(page_size)
            )
            items = [serialize_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="plan listing") from exc

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return {
            "items": items,
            "page": page_num,
            "size": page_size,
            "total": total,
            "totalPages": total_pages,
            "hasNext": page_num < total_pages,
        }

    def replace_plan(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        replacement: dict[str, Any],
    ) -> dict[str, Any]:
        """Atomically replace a plan guarded by owner and optimistic version check.

        Preserves ``inventory`` and ``drillRuns`` if omitted from ``replacement`` so
        plan edits never accidentally erase embedded kit or drill history.
        """
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        expected_version = require_strict_int(version, "version", min_value=1)

        if not isinstance(replacement, dict):
            raise StoreError("INVALID", "replacement must be an object.")

        # Validate content fields without existing collections first; only preserve
        # embedded inventory/drillRuns via targeted $set fields when omitted.
        fields = validate_plan_payload(owner_id, replacement, plan_version=expected_version + 1)
        update_set: dict[str, Any] = {
            "input": fields["input"],
            "guide": fields["guide"],
            "summary": fields["summary"],
            "summaryMode": fields["summaryMode"],
            "checklist": fields["checklist"],
            "communication": fields["communication"],
            "messages": fields["messages"],
            "doneCount": fields["doneCount"],
            "totalCount": fields["totalCount"],
            "updatedAt": utc_now(),
        }
        if "inventory" in replacement and replacement["inventory"] is not None:
            update_set["inventory"] = fields["inventory"]
        if "drillRuns" in replacement and replacement["drillRuns"] is not None:
            update_set["drillRuns"] = fields["drillRuns"]

        try:
            updated = self._col.find_one_and_update(
                {"_id": cleaned_plan, "ownerId": cleaned_owner, "version": expected_version},
                {"$set": update_set, "$inc": {"version": 1}},
                return_document=ReturnDocument.AFTER,
            )
            if updated is not None:
                return serialize_doc(updated)

            exists = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"_id": 1, "version": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="plan replacement") from exc

        if exists is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        raise StoreError(
            CONFLICT,
            "Plan version conflict; reload the latest plan before retrying.",
            details={"currentVersion": exists.get("version")},
        )

    def delete_plan(self, owner_id: str, plan_id: str, version: int) -> dict[str, Any]:
        """Atomically delete a plan guarded by owner and optimistic version check."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        expected_version = require_strict_int(version, "version", min_value=1)

        try:
            result = self._col.delete_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner, "version": expected_version}
            )
            if result.deleted_count == 1:
                return {"deleted": True, "id": cleaned_plan, "version": expected_version}

            exists = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"_id": 1, "version": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="plan deletion") from exc

        if exists is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        raise StoreError(
            CONFLICT,
            "Plan version conflict; reload the latest plan before deleting.",
            details={"currentVersion": exists.get("version")},
        )
