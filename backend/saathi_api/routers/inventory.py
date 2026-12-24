"""Emergency supply inventory management endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from saathi_api.dependencies import get_current_user, get_executor, get_store, require_csrf
from saathi_api.exceptions import ApiError
from saathi_api.schemas.features import InventoryPutRequest
from saathi_api.services.executor import BoundedExecutor
from saathi_api.utils.common import utc_iso

router = APIRouter(prefix="/plans/{plan_id}/inventory", tags=["inventory"])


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
    return {"planId": plan_id, "items": list(items)}


@router.put("/{item_id}", dependencies=[Depends(require_csrf)])
async def put_inventory_item(
    plan_id: str,
    item_id: str,
    payload: InventoryPutRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Create or update an emergency inventory item for an owned plan."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    doc = {
        "itemId": item_id,
        "version": payload.version,
        "ownedUnits": payload.ownedUnits,
        "neededUnits": payload.neededUnits,
        "unitPricePaise": payload.unitPricePaise,
        "priority": payload.priority,
        "expiryDate": payload.expiryDate,
        "updatedAt": utc_iso(),
    }
    saved = await executor.run(store.put_inventory, user["id"], plan_id, item_id, doc)
    if not saved:
        raise ApiError(409, "VERSION_CONFLICT", "Inventory item version conflict.")
    return saved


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
    if not deleted:
        raise ApiError(404, "INVENTORY_NOT_FOUND", "Inventory item not found or version mismatch.")
    return {"status": "deleted", "itemId": item_id}
