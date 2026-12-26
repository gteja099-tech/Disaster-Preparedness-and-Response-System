"""Official weather and disaster alerts endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from saathi_api.dependencies import get_alerts_service
from saathi_api.exceptions import ApiError
from saathi_api.services.alerts import AlertsService
from saathi_api.services.catalog import SUPPORTED_HAZARDS

router = APIRouter(tags=["alerts"])


@router.get("/alerts")
async def get_alerts(
    locationId: str = Query(default="IN-GENERAL"),
    hazard: str | None = Query(default=None),
    alerts_service: AlertsService = Depends(get_alerts_service),
) -> dict[str, Any]:
    """Fetch official alerts for a location without fabricating missing advisories."""
    if hazard is not None and hazard not in SUPPORTED_HAZARDS:
        raise ApiError(
            400,
            "INVALID_HAZARD",
            f"Unsupported hazard '{hazard}'.",
            {"hazard": f"Must be one of: {', '.join(SUPPORTED_HAZARDS)}"},
        )
    return await alerts_service.get_alerts(location_id=locationId, hazard=hazard)
