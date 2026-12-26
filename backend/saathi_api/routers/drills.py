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


def _normalize_drill_out(raw: dict[str, Any], plan_version_fallback: int = 1) -> dict[str, Any]:
    raw_gaps = raw.get("gaps", [])
    if isinstance(raw_gaps, list):
        gap_items = list(raw_gaps)
        gap_count = len(raw_gaps)
    elif isinstance(raw_gaps, int):
        gap_items = []
        gap_count = raw_gaps
    else:
        gap_items = []
        gap_count = 0
    scenarios = list(raw.get("scenarios") or ([raw["scenario"]] if raw.get("scenario") else []))
    checks = list(raw.get("checks") or []) if isinstance(raw.get("checks"), list) else []
    total = int(raw.get("total", len(checks) or len(scenarios)))
    return {
        "id": str(raw.get("id") or ""),
        "planVersion": int(raw.get("planVersion", plan_version_fallback)),
        "createdAt": str(raw.get("createdAt") or raw.get("evaluatedAt") or ""),
        "scenario": str(raw.get("scenario") or (scenarios[0] if scenarios else "network")),
        "scenarios": scenarios,
        "checks": checks,
        "gaps": gap_count,
        "gapItems": gap_items,
        "total": total,
        "readinessScore": int(raw.get("readinessScore", int(round(((total - gap_count) / total) * 100)) if total else 0)),
        "recommendations": list(raw.get("recommendations") or []),
    }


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

    plan_version = int(plan.get("version", 1))
    if payload.version is not None and payload.version != plan_version:
        raise ApiError(409, "VERSION_CONFLICT", "Plan has changed; reload before saving the drill run.")

    evaluation = evaluate_drill_from_plan(
        plan,
        scenarios=payload.scenarios or [payload.scenario or "network"],
        offline_agreed=payload.offlineAgreed,
    )
    saved = await executor.run(store.add_drill, user["id"], plan_id, plan_version, evaluation)
    return _normalize_drill_out(saved, plan_version_fallback=plan_version)


@router.get("")
async def list_drills(
    plan_id: str,
    size: int = Query(default=20, ge=1, le=50),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """List simulation drill runs for an owned plan."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    drills = await executor.run(store.list_drills, user["id"], plan_id, size)
    return {
        "planId": plan_id,
        "items": [_normalize_drill_out(d, int(plan.get("version", 1))) for d in drills if isinstance(d, dict)],
    }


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
    ok = bool(deleted.get("deleted", True)) if isinstance(deleted, dict) else bool(deleted)
    if not ok:
        raise ApiError(404, "DRILL_NOT_FOUND", "Drill run not found.")
    return {"status": "deleted", "drillId": drill_id}


@router.get("/{drill_id}/coach")
async def coach_drill(
    plan_id: str,
    drill_id: str,
    lang: str = Query(default="en"),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    engine: Any | None = Depends(get_engine),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Provide educational coaching questions using gap codes ONLY (never private plan data)."""
    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    drill = await executor.run(store.get_drill, user["id"], plan_id, drill_id)
    if not drill:
        raise ApiError(404, "DRILL_NOT_FOUND", "Drill run not found.")

    norm_lang = lang if lang in {"en", "hi", "te"} else str(plan.get("input", {}).get("lang", "en"))
    scenarios = list(drill.get("scenarios") or ([drill["scenario"]] if drill.get("scenario") else ["network"]))
    stored_checks = list(drill.get("checks") or []) if isinstance(drill.get("checks"), list) else []
    offline_confirmed = any(
        isinstance(c, dict) and c.get("key") == "network" and c.get("code") == "offline_confirmed"
        for c in stored_checks
    )
    recomputed = evaluate_drill_from_plan(plan, scenarios, offline_agreed=offline_confirmed)
    gap_codes = [str(g.get("code")) for g in recomputed["gaps"] if isinstance(g, dict) and g.get("code")]

    questions: list[dict[str, str]] = [
        {"key": str(g.get("key") or "network"), "text": str(g.get("detail") or "")}
        for g in recomputed["gaps"]
    ]
    tips = list(recomputed["recommendations"])
    mode = "template"
    content_lang = norm_lang

    if engine is not None:
        try:
            # Privacy: pass ONLY gapCodes and lang to AI coach.
            coach_res = await executor.run(
                engine.coach,
                {"gapCodes": gap_codes, "lang": norm_lang},
            )
            if isinstance(coach_res, dict):
                if isinstance(coach_res.get("questions"), list) and coach_res["questions"]:
                    mapped_q: list[dict[str, str]] = []
                    for q in coach_res["questions"]:
                        if isinstance(q, dict) and q.get("text"):
                            mapped_q.append({"key": str(q.get("key") or "network"), "text": str(q["text"])})
                    if mapped_q:
                        questions = mapped_q
                        tips = [q["text"] for q in mapped_q]
                elif isinstance(coach_res.get("tips"), list) and coach_res["tips"]:
                    tips = [str(t) for t in coach_res["tips"]]
                    questions = [{"key": scenarios[0], "text": t} for t in tips]
                mode = str(coach_res.get("mode") or "template")
                content_lang = str(coach_res.get("contentLang") or norm_lang)
        except Exception:
            pass

    return {
        "planId": plan_id,
        "drillId": drill_id,
        "scenario": scenarios[0],
        "scenarios": scenarios,
        "readinessScore": recomputed["readinessScore"],
        "gaps": len(recomputed["gaps"]),
        "gapItems": recomputed["gaps"],
        "questions": questions,
        "tips": tips,
        "contentLang": content_lang,
        "mode": mode,
    }
