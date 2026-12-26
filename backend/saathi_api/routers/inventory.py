"""Emergency supply inventory management endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from saathi_api.dependencies import get_current_user, get_executor, get_store, require_csrf
from saathi_api.exceptions import ApiError
from saathi_api.schemas.features import InventoryPutRequest
from saathi_api.services.executor import BoundedExecutor
from saathi_api.services.planning import priority_to_int, priority_to_str
from saathi_api.utils.common import utc_iso

router = APIRouter(prefix="/plans/{plan_id}/inventory", tags=["inventory"])


def _normalize_inventory_out(raw: dict[str, Any]) -> dict[str, Any]:
    raw_price = raw.get("unitPricePaise")
    unit_price: int | None = (
        int(raw_price) if isinstance(raw_price, int) and not isinstance(raw_price, bool) else None
    )
    return {
        "itemId": str(raw.get("itemId") or ""),
        "version": int(raw.get("version", 1)),
        "ownedUnits": int(raw.get("ownedUnits", 0)),
        "neededUnits": int(raw.get("neededUnits", 0)),
        "unitPricePaise": unit_price,
        "priority": priority_to_int(raw.get("priority", 2)),
        "expiryDate": raw.get("expiryDate") or None,
        "updatedAt": str(raw.get("updatedAt") or utc_iso()),
    }


@router.get("")
async def list_inventory(
    plan_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """List emergency inventory items for an owned plan."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    items = await executor.run(store.list_inventory, user["id"], plan_id)
    return {
        "planId": plan_id,
        "items": [_normalize_inventory_out(item) for item in items if isinstance(item, dict)],
    }


@router.put("/{item_id}", dependencies=[Depends(require_csrf)])
async def put_inventory_item(
    plan_id: str,
    item_id: str,
    payload: InventoryPutRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Create (version omitted or 0) or update (version >= 1) an inventory item."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    doc: dict[str, Any] = {
        "itemId": item_id,
        "ownedUnits": payload.ownedUnits,
        "neededUnits": payload.neededUnits,
        "unitPricePaise": payload.unitPricePaise,
        "priority": priority_to_str(payload.priority),
        "expiryDate": payload.expiryDate,
        "updatedAt": utc_iso(),
    }
    # saathi_db expects version omitted (None) when creating a new item (version starts at 1).
    if payload.version is not None and payload.version >= 1:
        doc["version"] = payload.version

    saved = await executor.run(store.put_inventory, user["id"], plan_id, item_id, doc)
    if not saved:
        raise ApiError(409, "VERSION_CONFLICT", "Inventory item version conflict.")
    return _normalize_inventory_out(saved)


@router.delete("/{item_id}", dependencies=[Depends(require_csrf)])
async def delete_inventory_item(
    plan_id: str,
    item_id: str,
    version: int = Query(..., ge=1),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, str]:
    """Delete an inventory item with optimistic version checking."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    deleted = await executor.run(store.delete_inventory, user["id"], plan_id, item_id, version)
    ok = bool(deleted.get("deleted", True)) if isinstance(deleted, dict) else bool(deleted)
    if not ok:
        raise ApiError(404, "INVENTORY_NOT_FOUND", "Inventory item not found or version mismatch.")
    return {"status": "deleted", "itemId": item_id}
