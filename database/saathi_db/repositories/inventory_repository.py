"""Repository for embedded emergency kit inventory inside ``plans``."""

from __future__ import annotations

from typing import Any

from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from ..exceptions import CONFLICT, INVALID, NOT_FOUND, StoreError, map_mongo_error
from ..validators import (
    MAX_ID_LEN,
    MAX_INVENTORY_ITEMS,
    require_non_empty_str,
    require_strict_int,
    serialize_doc,
    utc_now,
    validate_inventory_item,
)


class InventoryRepository:
    """Owner-scoped CRUD and budget snapshot calculations for embedded inventory.

    Inventory items carry their own independent ``version`` counter so concurrent
    inventory edits do not conflict unnecessarily with checklist or plan edits.
    All monetary values are stored and aggregated strictly as integer paise.
    """

    def __init__(self, collection: Collection[dict[str, Any]]) -> None:
        self._col = collection

    def list_inventory(self, owner_id: str, plan_id: str) -> list[dict[str, Any]]:
        """Return all embedded inventory items for an owned plan."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        try:
            doc = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"inventory": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="inventory listing") from exc
        if doc is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        return serialize_doc(doc.get("inventory", []))

    def put_inventory(
        self,
        owner_id: str,
        plan_id: str,
        item_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Create or update an inventory item with independent per-item versioning.

        - Omit ``version`` (or pass ``None``) to create a new item (starts at version 1).
        - Provide the current ``version`` (int >= 1) to atomically update an existing item.
        """
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        cleaned_item = require_non_empty_str(item_id, "itemId", max_len=MAX_ID_LEN)
        if not isinstance(payload, dict):
            raise StoreError(INVALID, "inventory payload must be an object.")

        raw_version = payload.get("version")
        now = utc_now()

        if raw_version is None:
            item_doc = validate_inventory_item(cleaned_item, payload, version=1)
            try:
                result = self._col.update_one(
                    {
                        "_id": cleaned_plan,
                        "ownerId": cleaned_owner,
                        "inventory.itemId": {"$ne": cleaned_item},
                        "$expr": {
                            "$lt": [
                                {"$size": {"$ifNull": ["$inventory", []]}},
                                MAX_INVENTORY_ITEMS,
                            ]
                        },
                    },
                    {
                        "$push": {"inventory": item_doc},
                        "$set": {"updatedAt": now},
                    },
                )
                if result.matched_count == 1:
                    return serialize_doc(item_doc)

                existing = self._col.find_one(
                    {"_id": cleaned_plan, "ownerId": cleaned_owner},
                    {"inventory": 1},
                )
            except PyMongoError as exc:
                raise map_mongo_error(exc, context="inventory item creation") from exc

            if existing is None:
                raise StoreError(NOT_FOUND, "Plan not found.")
            items = existing.get("inventory", [])
            for entry in items:
                if entry.get("itemId") == cleaned_item:
                    raise StoreError(
                        CONFLICT,
                        "Inventory item already exists; supply current version to update.",
                        details={"currentVersion": entry.get("version")},
                    )
            if len(items) >= MAX_INVENTORY_ITEMS:
                raise StoreError(
                    INVALID,
                    f"Inventory item limit reached (max {MAX_INVENTORY_ITEMS} items per plan).",
                )
            raise StoreError(CONFLICT, "Inventory item could not be created due to concurrent modification.")

        expected_version = require_strict_int(raw_version, "inventory.version", min_value=1)
        next_version = expected_version + 1
        item_doc = validate_inventory_item(cleaned_item, payload, version=next_version)

        try:
            result = self._col.update_one(
                {
                    "_id": cleaned_plan,
                    "ownerId": cleaned_owner,
                    "inventory": {
                        "$elemMatch": {
                            "itemId": cleaned_item,
                            "version": expected_version,
                        }
                    },
                },
                {
                    "$set": {
                        "inventory.$": item_doc,
                        "updatedAt": now,
                    }
                },
            )
            if result.matched_count == 1:
                return serialize_doc(item_doc)

            existing = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"inventory": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="inventory item update") from exc

        if existing is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        for entry in existing.get("inventory", []):
            if entry.get("itemId") == cleaned_item:
                raise StoreError(
                    CONFLICT,
                    "Inventory item version conflict; reload the latest item before updating.",
                    details={"currentVersion": entry.get("version")},
                )
        raise StoreError(NOT_FOUND, "Inventory item not found.")

    def delete_inventory(
        self,
        owner_id: str,
        plan_id: str,
        item_id: str,
        version: int,
    ) -> dict[str, Any]:
        """Atomically delete an inventory item matching ``item_id`` and ``version``."""
        cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
        cleaned_plan = require_non_empty_str(plan_id, "planId", max_len=MAX_ID_LEN)
        cleaned_item = require_non_empty_str(item_id, "itemId", max_len=MAX_ID_LEN)
        expected_version = require_strict_int(version, "version", min_value=1)

        try:
            result = self._col.update_one(
                {
                    "_id": cleaned_plan,
                    "ownerId": cleaned_owner,
                    "inventory": {
                        "$elemMatch": {
                            "itemId": cleaned_item,
                            "version": expected_version,
                        }
                    },
                },
                {
                    "$pull": {
                        "inventory": {
                            "itemId": cleaned_item,
                            "version": expected_version,
                        }
                    },
                    "$set": {"updatedAt": utc_now()},
                },
            )
            if result.matched_count == 1:
                return {"deleted": True, "itemId": cleaned_item, "version": expected_version}

            existing = self._col.find_one(
                {"_id": cleaned_plan, "ownerId": cleaned_owner},
                {"inventory": 1},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="inventory item deletion") from exc

        if existing is None:
            raise StoreError(NOT_FOUND, "Plan not found.")
        for entry in existing.get("inventory", []):
            if entry.get("itemId") == cleaned_item:
                raise StoreError(
                    CONFLICT,
                    "Inventory item version conflict; reload the latest item before deleting.",
                    details={"currentVersion": entry.get("version")},
                )
        raise StoreError(NOT_FOUND, "Inventory item not found.")

    def budget_snapshot(self, owner_id: str, plan_id: str) -> dict[str, Any]:
        """Compute an integer-paise readiness and budget summary for an owned plan."""
        items = self.list_inventory(owner_id, plan_id)
        total_owned_units = 0
        total_needed_units = 0
        total_missing_units = 0
        total_required_paise = 0
        total_owned_value_paise = 0
        total_owned_inventory_paise = 0
        estimated_gap_paise = 0
        ready_item_count = 0
        missing_price_count = 0
        by_priority: dict[str, dict[str, int]] = {}

        for item in items:
            owned = int(item.get("ownedUnits", 0))
            needed = int(item.get("neededUnits", 0))
            raw_price = item.get("unitPricePaise")
            unit_price = int(raw_price) if raw_price is not None else None
            priority = str(item.get("priority", "medium"))

            missing = max(0, needed - owned)
            if unit_price is None:
                missing_price_count += 1
                required_paise = 0
                owned_capped_paise = 0
                owned_total_paise = 0
                gap_paise = 0
            else:
                required_paise = needed * unit_price
                owned_capped_paise = min(owned, needed) * unit_price
                owned_total_paise = owned * unit_price
                gap_paise = missing * unit_price

            total_owned_units += owned
            total_needed_units += needed
            total_missing_units += missing
            total_required_paise += required_paise
            total_owned_value_paise += owned_capped_paise
            total_owned_inventory_paise += owned_total_paise
            estimated_gap_paise += gap_paise
            if owned >= needed:
                ready_item_count += 1

            bucket = by_priority.setdefault(
                priority,
                {
                    "itemCount": 0,
                    "missingUnits": 0,
                    "requiredPaise": 0,
                    "estimatedGapPaise": 0,
                },
            )
            bucket["itemCount"] += 1
            bucket["missingUnits"] += missing
            bucket["requiredPaise"] += required_paise
            bucket["estimatedGapPaise"] += gap_paise

        return {
            "planId": plan_id,
            "currency": "INR",
            "unit": "paise",
            "itemCount": len(items),
            "readyItemCount": ready_item_count,
            "totalOwnedUnits": total_owned_units,
            "totalNeededUnits": total_needed_units,
            "totalMissingUnits": total_missing_units,
            "totalRequiredPaise": total_required_paise,
            "totalOwnedValuePaise": total_owned_value_paise,
            "totalOwnedInventoryPaise": total_owned_inventory_paise,
            "estimatedGapPaise": estimated_gap_paise,
            "missingPriceCount": missing_price_count,
            "byPriority": by_priority,
        }
