"""Document upload and emergency kit image scanner endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, UploadFile

from saathi_api.dependencies import (
    get_catalog,
    get_current_user,
    get_engine,
    get_executor,
    get_settings,
    get_store,
    require_csrf,
)
from saathi_api.exceptions import ApiError
from saathi_api.services.catalog import CatalogService, SUPPORTED_LANGUAGES
from saathi_api.services.executor import BoundedExecutor
from saathi_api.services.uploads import validate_and_extract_pdf, validate_and_strip_image
from saathi_api.settings import Settings

router = APIRouter(tags=["uploads"])


def _map_simplify_result(result: dict[str, Any], fallback_page_count: int, lang: str) -> dict[str, Any]:
    """Normalize saathi_ai.simplify() output into frontend + backend compatible payload."""
    points: list[dict[str, Any]] = []
    uncertain_pages: list[int] = []

    if isinstance(result.get("points"), list) and result["points"]:
        for p in result["points"]:
            if isinstance(p, dict) and p.get("text"):
                points.append({"page": int(p.get("page", 1)), "text": str(p["text"])})
        uncertain_pages = [int(pg) for pg in (result.get("uncertainPages") or [])]
    else:
        for page_obj in result.get("pages") or []:
            if not isinstance(page_obj, dict):
                continue
            page_num = int(page_obj.get("page", 1))
            if page_obj.get("unclear"):
                uncertain_pages.append(page_num)
            for warn in page_obj.get("warnings") or []:
                points.append({"page": page_num, "text": f"Warning: {warn}"})
            for instr in page_obj.get("instructions") or []:
                points.append({"page": page_num, "text": str(instr)})
            if not (page_obj.get("warnings") or page_obj.get("instructions")):
                excerpt = str(page_obj.get("excerpt") or "").strip()
                if excerpt:
                    points.append({"page": page_num, "text": excerpt[:280]})

    raw_mode = str(result.get("mode") or result.get("status") or "extractive")
    mode = "generated" if raw_mode in {"generated", "simplified"} else "extractive"
    return {
        "status": str(result.get("status") or "ok"),
        "mode": mode,
        "contentLang": str(result.get("contentLang") or lang),
        "pageCount": int(result.get("pageCount") or fallback_page_count),
        "summary": str(result.get("summary") or ""),
        "points": points,
        "warnings": list(result.get("warnings") or []),
        "instructions": list(result.get("instructions") or []),
        "dates": list(result.get("dates") or []),
        "quantities": list(result.get("quantities") or []),
        "locations": list(result.get("locations") or []),
        "flags": list(result.get("flags") or []),
        "uncertainPages": uncertain_pages,
        "indexedToOfficialDb": False,
        "notice": str(
            result.get("notice")
            or "User-uploaded document summary; kept separate from official Saathi guidance."
        ),
    }


@router.post("/upload", dependencies=[Depends(require_csrf)])
async def upload_document(
    file: UploadFile = File(...),
    lang: str = Form(default="en"),
    consent: bool = Form(default=False),
    user: dict[str, str] = Depends(get_current_user),
    engine: Any | None = Depends(get_engine),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Upload and simplify a user PDF document without mixing it into official guidance."""
    if not consent:
        raise ApiError(
            400,
            "CONSENT_REQUIRED",
            "Explicit user consent is required to process uploaded documents.",
            {"consent": "Must be true"},
        )

    if lang not in SUPPORTED_LANGUAGES:
        raise ApiError(400, "INVALID_LANGUAGE", f"Unsupported language '{lang}'.", {"lang": "Must be en, hi, or te"})

    pdf_bytes = await file.read()
    try:
        page_count, extracted_text = await executor.run(
            validate_and_extract_pdf,
            pdf_bytes,
            file.filename,
            file.content_type,
            settings.pdf_max_bytes,
            settings.pdf_max_pages,
            settings.pdf_max_chars,
        )

        if engine is not None:
            try:
                result = await executor.run(engine.simplify, pdf_bytes, lang)
                if isinstance(result, dict):
                    return _map_simplify_result(result, page_count, lang)
            except Exception:
                pass

        # Deterministic fallback if AI engine is unavailable
        first_line = extracted_text.splitlines()[0][:240] if extracted_text else ""
        return {
            "status": "ok",
            "mode": "extractive",
            "contentLang": lang,
            "pageCount": page_count,
            "summary": first_line,
            "points": [{"page": 1, "text": first_line}] if first_line else [],
            "uncertainPages": [],
            "indexedToOfficialDb": False,
            "notice": "AI simplifier is unavailable; extracted preview shown. User uploads remain separate from official guidance.",
        }
    finally:
        del pdf_bytes
        await file.close()


@router.post("/plans/{plan_id}/kit-scan", dependencies=[Depends(require_csrf)])
async def scan_emergency_kit(
    plan_id: str,
    file: UploadFile = File(...),
    lang: str = Form(default="en"),
    version: int | None = Form(default=None),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    engine: Any | None = Depends(get_engine),
    catalog: CatalogService = Depends(get_catalog),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Validate and strip metadata from an emergency kit image, then suggest matching supply items."""
    if lang not in SUPPORTED_LANGUAGES:
        raise ApiError(400, "INVALID_LANGUAGE", f"Unsupported language '{lang}'.")

    plan = await executor.run(store.get_plan, user["id"], plan_id)
    if not plan:
        raise ApiError(404, "PLAN_NOT_FOUND", "Preparedness plan not found.")

    raw_bytes = await file.read()
    try:
        clean_bytes, fmt, dimensions = await executor.run(
            validate_and_strip_image,
            raw_bytes,
            file.content_type,
            settings.image_max_bytes,
        )

        # Build allowed list from plan supplies + catalog supplies
        allowed_map: dict[str, str] = {}
        for c in plan.get("checklist") or []:
            if isinstance(c, dict) and c.get("category") == "supply" and c.get("id"):
                allowed_map[str(c["id"])] = str(c.get("label") or c["id"])
        for sid in catalog.get_all_supply_ids():
            allowed_map.setdefault(sid, sid.replace("_", " ").replace("-", " ").title())
        allowed_ids = set(allowed_map.keys())
        allowed_for_ai = [{"id": k, "label": v} for k, v in allowed_map.items()]

        candidates: list[dict[str, Any]] = []
        mode = "VISION_UNAVAILABLE"
        status = "VISION_UNAVAILABLE"
        notice = (
            "Local image recognition model is not configured in this environment. "
            "Suggested items are never automatically marked complete on your checklist."
        )

        if engine is not None:
            try:
                scan_res = await executor.run(engine.scan, clean_bytes, allowed_for_ai, lang)
                if isinstance(scan_res, dict):
                    raw_status = str(scan_res.get("status") or scan_res.get("mode") or "VISION_UNAVAILABLE")
                    if raw_status in {"ok", "vision"}:
                        status = "ok"
                        mode = "vision"
                    else:
                        status = raw_status
                        mode = "VISION_UNAVAILABLE"
                    if scan_res.get("notice"):
                        notice = str(scan_res["notice"])

                    raw_list = (
                        scan_res.get("candidates")
                        if isinstance(scan_res.get("candidates"), list)
                        else scan_res.get("suggestedItems", scan_res.get("items", []))
                    )
                    for item in raw_list or []:
                        if isinstance(item, dict) and item.get("itemId") in allowed_ids:
                            item_id = str(item["itemId"])
                            obs = str(
                                item.get("observation")
                                or item.get("detectedClass")
                                or item.get("label")
                                or item_id
                            )
                            candidates.append(
                                {
                                    "itemId": item_id,
                                    "observation": obs,
                                    "label": str(item.get("label") or allowed_map.get(item_id, item_id)),
                                    "confidence": float(item.get("confidence", 0.5)),
                                    "requiresHumanConfirmation": True,
                                }
                            )
                        elif isinstance(item, str) and item in allowed_ids:
                            candidates.append(
                                {
                                    "itemId": item,
                                    "observation": allowed_map.get(item, item),
                                    "label": allowed_map.get(item, item),
                                    "confidence": 0.5,
                                    "requiresHumanConfirmation": True,
                                }
                            )
            except Exception:
                status = "VISION_UNAVAILABLE"
                mode = "VISION_UNAVAILABLE"

        return {
            "planId": plan_id,
            "status": status,
            "mode": mode,
            "imageFormat": fmt,
            "dimensions": {"width": dimensions[0], "height": dimensions[1]},
            "metadataStripped": True,
            "candidates": candidates,
            "suggestedItems": candidates,
            "autoCompleted": False,
            "notice": notice,
        }
    finally:
        del raw_bytes
        await file.close()
