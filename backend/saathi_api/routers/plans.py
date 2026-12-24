"""Family preparedness plans and budget planner endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from saathi_api.dependencies import (
    get_catalog,
    get_current_user,
    get_engine,
    get_executor,
    get_store,
    require_csrf,
)
from saathi_api.exceptions import ApiError
from saathi_api.schemas.features import BudgetRequest
from saathi_api.schemas.plans import (
    PlanCreateRequest,
    PlanListResponse,
    PlanResponse,
    PlanUpdateRequest,
)
from saathi_api.services.catalog import CatalogService
from saathi_api.services.executor import BoundedExecutor
from saathi_api.services.planning import (
    build_communication_and_messages,
    build_essential_checklist,
    calculate_budget_plan,
    compute_required_supplies,
    recount_checklist,
)
from saathi_api.utils.common import utc_iso

router = APIRouter(prefix="/plans", tags=["plans"])


def _normalize_plan(raw: dict[str, Any]) -> dict[str, Any]:
    checklist = list(raw.get("checklist") or [])
    done_count, total_count = recount_checklist(checklist)
    return {
        "id": str(raw.get("id") or raw.get("_id")),
        "version": int(raw.get("version", 1)),
        "createdAt": str(raw.get("createdAt") or utc_iso()),
        "updatedAt": str(raw.get("updatedAt") or utc_iso()),
        "input": dict(raw.get("input") or {}),
        "guide": dict(raw.get("guide") or {}),
        "summary": str(raw.get("summary") or ""),
        "summaryMode": str(raw.get("summaryMode") or "deterministic"),
        "checklist": checklist,
        "communication": dict(raw.get("communication") or {}),
        "messages": list(raw.get("messages") or []),
        "doneCount": done_count,
        "totalCount": total_count,
    }


async def _build_plan_payload(
    plan_input: dict[str, Any],
    catalog: CatalogService,
    engine: Any | None,
    executor: BoundedExecutor,
) -> dict[str, Any]:
    hazard = str(plan_input["hazard"])
    location_id = str(plan_input.get("locationId", "IN-GENERAL"))
    lang = str(plan_input.get("lang", "en"))
    household = dict(plan_input.get("household") or {})

    guide = catalog.get_guide(hazard=hazard, location_id=location_id, lang=lang)
    supplies = compute_required_supplies(catalog=catalog, hazard=hazard, household=household)
    essential_checklist = build_essential_checklist(guide=guide, household=household, supplies=supplies)
    communication, messages = build_communication_and_messages(plan_input)

    summary = (
        f"Preparedness plan for {plan_input.get('title', 'Family')} covering {hazard} "
        f"in {location_id} with {len(essential_checklist)} essential safety tasks."
    )
    summary_mode = "deterministic"

    if engine is not None:
        try:
            organized = await executor.run(
                engine.organize,
                {
                    "input": plan_input,
                    "guide": guide,
                    "supplies": supplies,
                    "checklist": essential_checklist,
                },
            )
            if isinstance(organized, dict):
                if organized.get("summary"):
                    summary = str(organized["summary"])
                    summary_mode = str(organized.get("summaryMode") or "ai")
                # Allow AI to suggest extra tasks, never removing essential approved tasks
                extra_tasks = organized.get("extraChecklist") or []
                existing_ids = {item["id"] for item in essential_checklist}
                for idx, task in enumerate(extra_tasks):
                    if isinstance(task, dict) and task.get("title"):
                        tid = str(task.get("id") or f"ai-extra-{idx}")
                        if tid not in existing_ids:
                            existing_ids.add(tid)
                            essential_checklist.append(
                                {
                                    "id": tid,
                                    "title": str(task["title"]),
                                    "category": str(task.get("category") or "guidance"),
                                    "essential": False,
                                    "done": False,
                                    "sourceIds": [s["id"] for s in guide.get("sources", [])[:1]],
                                }
                            )
        except Exception:
            # Never expose raw model errors; deterministic plan remains intact
            pass

    done_count, total_count = recount_checklist(essential_checklist)
    now = utc_iso()
    return {
        "version": 1,
        "createdAt": now,
        "updatedAt": now,
        "input": plan_input,
        "guide": guide,
        "summary": summary,
        "summaryMode": summary_mode,
        "checklist": essential_checklist,
        "communication": communication,
        "messages": messages,
        "doneCount": done_count,
        "totalCount": total_count,
    }


@router.post("", response_model=PlanResponse, status_code=201, dependencies=[Depends(require_csrf)])
async def create_plan(
    payload: PlanCreateRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    engine: Any | None = Depends(get_engine),
    catalog: CatalogService = Depends(get_catalog),
    executor: BoundedExecutor = Depends(get_executor),
) -> PlanResponse:
    """Generate and persist a personalized family disaster preparedness plan."""
    plan_doc = await _build_plan_payload(
        plan_input=payload.model_dump(),
        catalog=catalog,
        engine=engine,
        executor=executor,
    )
    created = await executor.run(store.create_plan, user["id"], plan_doc)
    return PlanResponse(**_normalize_plan(created))


@router.get("", response_model=PlanListResponse)
async def list_plans(
    page: int = Query(default=1, ge=1, le=1000),
    size: int = Query(default=10, ge=1, le=50),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> PlanListResponse:
    """List paginated preparedness plans owned by the authenticated user."""
    result = await executor.run(store.list_plans, user["id"], page, size)
    if isinstance(result, dict):
        raw_items = result.get("items", [])
        total = int(result.get("total", len(raw_items)))
    else:
        raw_items = list(result)
        total = len(raw_items)
    return PlanListResponse(
        items=[PlanResponse(**_normalize_plan(item)) for item in raw_items],
        page=page,
        size=size,
        total=total,
    )


@router.get("/{plan_id}", response_model=PlanResponse)
async def get_plan(
    plan_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> PlanResponse:
    """Fetch a single preparedness plan owned by the authenticated user."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")
    return PlanResponse(**_normalize_plan(plan))


@router.put("/{plan_id}", response_model=PlanResponse, dependencies=[Depends(require_csrf)])
async def update_plan(
    plan_id: str,
    payload: PlanUpdateRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    engine: Any | None = Depends(get_engine),
    catalog: CatalogService = Depends(get_catalog),
    executor: BoundedExecutor = Depends(get_executor),
) -> PlanResponse:
    """Update a plan with optimistic concurrency and reset confirmation checks."""
    existing = await executor.run(store.get_plan, user["id"], plan_id)
    if not existing:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    if int(existing.get("version", 1)) != payload.version:
        raise ApiError(409, "VERSION_CONFLICT", "Plan has been modified; refresh and retry.")

    merged_input = {**existing.get("input", {}), **payload.input}
    try:
        validated = PlanCreateRequest(**merged_input).model_dump()
    except Exception as exc:
        raise ApiError(400, "INVALID_INPUT", f"Invalid plan input: {exc}") from exc

    old_input = existing.get("input", {})
    requires_reset = (
        validated["hazard"] != old_input.get("hazard")
        or validated["locationId"] != old_input.get("locationId")
        or validated["lang"] != old_input.get("lang")
        or validated["household"] != old_input.get("household")
    )

    if requires_reset and not payload.confirmReset:
        raise ApiError(
            409,
            "RESET_CONFIRMATION_REQUIRED",
            "Changing hazard, location, language, or household resets the checklist; set confirmReset=true to proceed.",
        )

    if requires_reset:
        replacement = await _build_plan_payload(
            plan_input=validated,
            catalog=catalog,
            engine=engine,
            executor=executor,
        )
        replacement["createdAt"] = existing.get("createdAt", utc_iso())
        replacement["version"] = payload.version + 1
    else:
        communication, messages = build_communication_and_messages(validated)
        replacement = {
            **existing,
            "input": validated,
            "communication": communication,
            "messages": messages,
            "updatedAt": utc_iso(),
            "version": payload.version + 1,
        }

    updated = await executor.run(
        store.replace_plan,
        user["id"],
        plan_id,
        payload.version,
        replacement,
    )
    if not updated:
        raise ApiError(409, "VERSION_CONFLICT", "Plan version conflict occurred during update.")
    return PlanResponse(**_normalize_plan(updated))


@router.delete("/{plan_id}", dependencies=[Depends(require_csrf)])
async def delete_plan(
    plan_id: str,
    version: int | None = Query(default=None, ge=1),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, str]:
    """Delete an owned preparedness plan."""
    existing = await executor.run(store.get_plan, user["id"], plan_id)
    if not existing:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    target_version = version if version is not None else int(existing.get("version", 1))
    if int(existing.get("version", 1)) != target_version:
        raise ApiError(409, "VERSION_CONFLICT", "Plan version conflict on delete.")

    deleted = await executor.run(store.delete_plan, user["id"], plan_id, target_version)
    if not deleted:
        raise ApiError(409, "VERSION_CONFLICT", "Could not delete plan due to version conflict.")
    return {"status": "deleted", "id": plan_id}


@router.post("/{plan_id}/budget", dependencies=[Depends(require_csrf)])
async def plan_budget(
    plan_id: str,
    payload: BudgetRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    catalog: CatalogService = Depends(get_catalog),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Calculate prioritized supply shortages and purchase plan in integer paise."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    plan_input = plan.get("input", {})
    required_supplies = compute_required_supplies(
        catalog=catalog,
        hazard=str(plan_input.get("hazard", "flood")),
        household=dict(plan_input.get("household") or {}),
    )
    snapshot = await executor.run(store.budget_snapshot, user["id"], plan_id)
    inventory_items = list(snapshot) if isinstance(snapshot, list) else list(snapshot.get("items", []))

    result = calculate_budget_plan(
        required_supplies=required_supplies,
        inventory_items=inventory_items,
        budget_paise=payload.budgetPaise,
    )
    return {
        "planId": plan_id,
        **result,
    }
