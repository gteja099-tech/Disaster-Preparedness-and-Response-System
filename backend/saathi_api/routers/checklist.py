"""Checklist item progress endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from saathi_api.dependencies import get_current_user, get_executor, get_store, require_csrf
from saathi_api.exceptions import ApiError
from saathi_api.routers.plans import _normalize_plan
from saathi_api.schemas.plans import ChecklistPatchRequest, PlanResponse
from saathi_api.services.executor import BoundedExecutor

router = APIRouter(prefix="/plans", tags=["checklist"])


@router.patch(
    "/{plan_id}/checklist/{item_id}",
    response_model=PlanResponse,
    dependencies=[Depends(require_csrf)],
)
async def update_checklist_item(
    plan_id: str,
    item_id: str,
    payload: ChecklistPatchRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> PlanResponse:
    """Toggle a checklist item's completion state with optimistic concurrency."""
    existing = await executor.run(store.get_plan, user["id"], plan_id)
    if not existing:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    if int(existing.get("version", 1)) != payload.version:
        raise ApiError(409, "VERSION_CONFLICT", "Plan version conflict; refresh and retry.")

    checklist_ids = {str(item.get("id")) for item in existing.get("checklist", [])}
    if item_id not in checklist_ids:
        raise ApiError(404, "CHECKLIST_ITEM_NOT_FOUND", "Checklist item not found in this plan.")

    updated = await executor.run(
        store.set_done,
        user["id"],
        plan_id,
        payload.version,
        item_id,
        payload.done,
    )
    if not updated:
        raise ApiError(409, "VERSION_CONFLICT", "Plan version conflict occurred while updating checklist.")

    return PlanResponse(**_normalize_plan(updated))
