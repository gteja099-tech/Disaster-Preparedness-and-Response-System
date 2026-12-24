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
        raise ApiError(400, "CONSENT_REQUIRED", "Explicit user consent is required to process uploaded documents.", {"consent": "Must be true"})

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
                    points = [
                        {"page": int(p.get("page", 1)), "text": str(p.get("text", ""))}
                        for p in result.get("points", [])
                        if isinstance(p, dict)
                    ]
                    return {
                        "mode": str(result.get("mode") or "simplified"),
                        "contentLang": str(result.get("contentLang") or lang),
                        "pageCount": int(result.get("pageCount") or page_count),
                        "points": points,
                        "uncertainPages": list(result.get("uncertainPages") or []),
                        "notice": str(result.get("notice") or "User-uploaded document summary; kept separate from official Saathi guidance."),
                    }
            except Exception:
                pass

        # Deterministic fallback if AI engine is unavailable
        first_line = extracted_text.splitlines()[0][:240] if extracted_text else ""
        return {
            "mode": "extractive",
            "contentLang": lang,
            "pageCount": page_count,
            "points": [{"page": 1, "text": first_line}] if first_line else [],
            "uncertainPages": [],
            "notice": "AI simplifier is unavailable; extracted preview shown. User uploads remain separate from official guidance.",
        }
    finally:
        # Discard temporary buffers
        del pdf_bytes
        await file.close()


@router.post("/plans/{plan_id}/kit-scan", dependencies=[Depends(require_csrf)])
async def scan_emergency_kit(
    plan_id: str,
    file: UploadFile = File(...),
    lang: str = Form(default="en"),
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

        allowed_items = catalog.get_all_supply_ids()
        suggestions: list[dict[str, Any]] = []
        mode = "unavailable"
        notice = "Suggested items are not automatically marked complete on your checklist."

        if engine is not None:
            try:
                scan_res = await executor.run(engine.scan, clean_bytes, allowed_items, lang)
                if isinstance(scan_res, dict):
                    mode = str(scan_res.get("mode") or "vision")
                    for item in scan_res.get("suggestedItems", scan_res.get("items", [])):
                        if isinstance(item, dict) and item.get("itemId") in allowed_items:
                            suggestions.append(item)
                        elif isinstance(item, str) and item in allowed_items:
                            suggestions.append({"itemId": item, "confidence": 0.5})
            except Exception:
                mode = "unavailable"

        return {
            "planId": plan_id,
            "mode": mode,
            "imageFormat": fmt,
            "dimensions": {"width": dimensions[0], "height": dimensions[1]},
            "metadataStripped": True,
            "suggestedItems": suggestions,
            "autoCompleted": False,
            "notice": notice,
        }
    finally:
        del raw_bytes
        await file.close()
