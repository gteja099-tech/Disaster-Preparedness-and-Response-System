"""Family disaster drill simulation and coaching endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from saathi_api.dependencies import (
    get_current_user,
    get_engine,
    get_executor,
    get_store,
    require_csrf,
)
from saathi_api.exceptions import ApiError
from saathi_api.schemas.features import DrillCreateRequest
from saathi_api.services.executor import BoundedExecutor
from saathi_api.services.planning import evaluate_drill_from_plan

router = APIRouter(prefix="/plans/{plan_id}/drills", tags=["drills"])


@router.post("", status_code=201, dependencies=[Depends(require_csrf)])
async def create_drill(
    plan_id: str,
    payload: DrillCreateRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Run and store a disaster simulation drill against the owned plan."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    evaluation = evaluate_drill_from_plan(plan, payload.scenario)
    plan_version = int(plan.get("version", 1))
    saved = await executor.run(store.add_drill, user["id"], plan_id, plan_version, evaluation)
    return saved


@router.get("")
async def list_drills(
    plan_id: str,
    size: int = Query(default=20, ge=1, le=100),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """List simulation drill runs for an owned plan."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    drills = await executor.run(store.list_drills, user["id"], plan_id, size)
    return {"planId": plan_id, "items": list(drills)}


@router.delete("/{drill_id}", dependencies=[Depends(require_csrf)])
async def delete_drill(
    plan_id: str,
    drill_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, str]:
    """Delete a drill run from an owned plan."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    deleted = await executor.run(store.delete_drill, user["id"], plan_id, drill_id)
    if not deleted:
        raise ApiError(404, "DRILL_NOT_FOUND", "Drill run not found.")
    return {"status": "deleted", "drillId": drill_id}


@router.get("/{drill_id}/coach")
async def coach_drill(
    plan_id: str,
    drill_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    engine: Any | None = Depends(get_engine),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Provide actionable coaching for a drill run, recomputed from the current plan."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    drill = await executor.run(store.get_drill, user["id"], plan_id, drill_id)
    if not drill:
        raise ApiError(404, "DRILL_NOT_FOUND", "Drill run not found.")

    scenario = str(drill.get("scenario", "network"))
    recomputed = evaluate_drill_from_plan(plan, scenario)

    coaching_tips = list(recomputed["recommendations"])
    mode = "deterministic"

    if engine is not None:
        try:
            coach_res = await executor.run(
                engine.coach,
                {
                    "plan": plan.get("input", {}),
                    "drill": recomputed,
                },
            )
            if isinstance(coach_res, dict) and coach_res.get("tips"):
                coaching_tips = [str(t) for t in coach_res["tips"]]
                mode = str(coach_res.get("mode") or "ai")
        except Exception:
            pass

    return {
        "planId": plan_id,
        "drillId": drill_id,
        "scenario": scenario,
        "readinessScore": recomputed["readinessScore"],
        "gaps": recomputed["gaps"],
        "tips": coaching_tips,
        "mode": mode,
    }
