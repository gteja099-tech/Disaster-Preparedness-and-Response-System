"""Public disaster guidance, locations, and verified helplines endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from saathi_api.dependencies import get_catalog
from saathi_api.exceptions import ApiError
from saathi_api.services.catalog import (
    CatalogService,
    SUPPORTED_HAZARDS,
    SUPPORTED_LANGUAGES,
    SUPPORTED_LOCATIONS,
)

router = APIRouter(tags=["guidance"])


@router.get("/locations")
async def list_locations(catalog: CatalogService = Depends(get_catalog)) -> dict[str, Any]:
    """List supported locations for disaster guidance and alerts."""
    return {"items": catalog.get_locations()}


@router.get("/guides")
async def get_guide(
    hazard: str = Query(..., description="Hazard type"),
    locationId: str = Query(default="IN-GENERAL", description="Location identifier"),
    lang: str = Query(default="en", description="Requested language code"),
    catalog: CatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    """Return structured, source-cited official disaster preparedness guidance."""
    if hazard not in SUPPORTED_HAZARDS:
        raise ApiError(
            400,
            "INVALID_HAZARD",
            f"Unsupported hazard '{hazard}'.",
            {"hazard": f"Must be one of: {', '.join(SUPPORTED_HAZARDS)}"},
        )
    if locationId not in SUPPORTED_LOCATIONS:
        raise ApiError(
            400,
            "INVALID_LOCATION",
            f"Unsupported locationId '{locationId}'.",
            {"locationId": f"Must be one of: {', '.join(SUPPORTED_LOCATIONS)}"},
        )
    if lang not in SUPPORTED_LANGUAGES:
        raise ApiError(
            400,
            "INVALID_LANGUAGE",
            f"Unsupported lang '{lang}'.",
            {"lang": f"Must be one of: {', '.join(SUPPORTED_LANGUAGES)}"},
        )
    return catalog.get_guide(hazard=hazard, location_id=locationId, lang=lang)


@router.get("/helplines")
async def get_helplines(
    locationId: str = Query(default="IN-GENERAL"),
    hazard: str | None = Query(default=None),
    catalog: CatalogService = Depends(get_catalog),
) -> dict[str, Any]:
    """Return verified official emergency helpline numbers from the approved catalog."""
    if locationId not in SUPPORTED_LOCATIONS:
        raise ApiError(
            400,
            "INVALID_LOCATION",
            f"Unsupported locationId '{locationId}'.",
            {"locationId": f"Must be one of: {', '.join(SUPPORTED_LOCATIONS)}"},
        )
    if hazard is not None and hazard not in SUPPORTED_HAZARDS:
        raise ApiError(
            400,
            "INVALID_HAZARD",
            f"Unsupported hazard '{hazard}'.",
            {"hazard": f"Must be one of: {', '.join(SUPPORTED_HAZARDS)}"},
        )
    return catalog.get_helplines(location_id=locationId, hazard=hazard)
