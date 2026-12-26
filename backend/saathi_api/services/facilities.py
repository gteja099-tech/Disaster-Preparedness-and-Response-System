"""Nearby emergency facilities lookup via OpenStreetMap Overpass API.

Never fabricates operating hours, shelter capacity, or phone numbers.
Clearly distinguishes ordinary mapped facilities from verified operating
disaster shelters.
"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import time
from typing import Any

import httpx

from saathi_api.services.geofence import haversine_meters, validate_lon_lat

logger = logging.getLogger("saathi_api.facilities")

FACILITY_TYPES = {
    "hospital": '["amenity"="hospital"]',
    "police": '["amenity"="police"]',
    "fire_station": '["amenity"="fire_station"]',
    "shelter": '["amenity"="shelter"]',
    "community_centre": '["amenity"="community_centre"]',
}


class EmergencyFacilitiesService:
    """Cached Overpass API adapter with honest unavailability handling."""

    def __init__(
        self,
        overpass_url: str = "https://overpass-api.de/api/interpreter",
        *,
        timeout_seconds: float = 8.0,
        cache_ttl_seconds: int = 300,
    ) -> None:
        self.overpass_url = overpass_url
        self.timeout_seconds = timeout_seconds
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

    async def find_nearby(
        self,
        *,
        lon: float,
        lat: float,
        radius_meters: int = 5000,
        facility_type: str | None = None,
        limit: int = 30,
    ) -> dict[str, Any]:
        flon, flat = validate_lon_lat(lon, lat)
        radius = max(500, min(int(radius_meters), 15000))
        types = [facility_type] if facility_type in FACILITY_TYPES else list(FACILITY_TYPES.keys())
        cache_key = f"{round(flon, 3)}:{round(flat, 3)}:{radius}:{','.join(sorted(types))}"
        now_mono = time.monotonic()
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        cached = self._cache.get(cache_key)
        if cached and (now_mono - cached[0]) < self.cache_ttl_seconds:
            return {
                "status": "ok",
                "items": cached[1][:limit],
                "source": "OpenStreetMap (Overpass API)",
                "attribution": "© OpenStreetMap contributors",
                "retrievedAt": now_iso,
                "notice": "Mapped locations only — operating status and emergency shelter readiness must be confirmed with local authorities.",
            }

        clauses = "\n".join(
            f'  nwr{FACILITY_TYPES[t]}(around:{radius},{flat},{flon});' for t in types
        )
        query = f"[out:json][timeout:6];(\n{clauses}\n);out center {min(limit * 2, 60)};"

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.post(
                    self.overpass_url,
                    data={"data": query},
                    headers={"User-Agent": "Saathi-Preparedness-Assistant/1.0"},
                )
            if res.status_code >= 400:
                return {
                    "status": "unavailable",
                    "items": [],
                    "source": "OpenStreetMap (Overpass API)",
                    "attribution": "© OpenStreetMap contributors",
                    "retrievedAt": now_iso,
                    "notice": "Nearby facility service is currently unavailable. Call 112 (emergency) or 108 (ambulance) directly.",
                }

            elements = res.json().get("elements") or []
            items: list[dict[str, Any]] = []
            for el in elements:
                tags = el.get("tags") or {}
                name = (tags.get("name") or "").strip()
                if not name:
                    continue
                el_lat = el.get("lat") or (el.get("center") or {}).get("lat")
                el_lon = el.get("lon") or (el.get("center") or {}).get("lon")
                if el_lat is None or el_lon is None:
                    continue
                amenity = tags.get("amenity", "facility")
                dist_m = round(haversine_meters(flon, flat, float(el_lon), float(el_lat)))
                address_parts = [
                    tags.get("addr:street"),
                    tags.get("addr:suburb"),
                    tags.get("addr:city"),
                ]
                address = ", ".join(p for p in address_parts if p) or None
                items.append(
                    {
                        "id": f"{el.get('type', 'node')}-{el.get('id')}",
                        "name": name,
                        "type": amenity,
                        "lat": float(el_lat),
                        "lon": float(el_lon),
                        "distanceMeters": dist_m,
                        "address": address,
                        "phone": tags.get("phone") or tags.get("contact:phone") or None,
                        "verifiedOperatingShelter": False,
                        "source": "OpenStreetMap",
                        "externalMapUrl": f"https://www.openstreetmap.org/?mlat={el_lat}&mlon={el_lon}#map=16/{el_lat}/{el_lon}",
                    }
                )
            items.sort(key=lambda x: x["distanceMeters"])
            self._cache[cache_key] = (now_mono, items)
            return {
                "status": "ok",
                "items": items[:limit],
                "source": "OpenStreetMap (Overpass API)",
                "attribution": "© OpenStreetMap contributors",
                "retrievedAt": now_iso,
                "notice": "Mapped locations only — operating status and emergency shelter readiness must be confirmed with local authorities.",
            }
        except Exception as exc:
            logger.info("Overpass API unavailable: %s", exc)
            return {
                "status": "unavailable",
                "items": [],
                "source": "OpenStreetMap (Overpass API)",
                "attribution": "© OpenStreetMap contributors",
                "retrievedAt": now_iso,
                "notice": "Nearby facility service is currently unavailable. Call 112 (emergency) or 108 (ambulance) directly.",
            }
