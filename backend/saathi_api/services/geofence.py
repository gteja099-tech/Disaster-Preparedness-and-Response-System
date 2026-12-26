"""Geospatial warning-area matching using GeoJSON [lon, lat] and Shapely.

Never invents arbitrary danger radii when only district-level metadata exists.
Handles invalid polygons, MultiPolygons, official circles, accuracy uncertainty,
and overlapping warning areas safely.
"""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Point, shape
from shapely.validation import make_valid

EARTH_RADIUS_METERS = 6_371_000.0


def validate_lon_lat(lon: float, lat: float) -> tuple[float, float]:
    flon, flat = float(lon), float(lat)
    if not (-180.0 <= flon <= 180.0) or not (-90.0 <= flat <= 90.0):
        raise ValueError("Coordinates must be valid WGS84 longitude [-180,180] and latitude [-90,90].")
    if math.isnan(flon) or math.isnan(flat) or math.isinf(flon) or math.isinf(flat):
        raise ValueError("Coordinates must be finite numbers.")
    return flon, flat


def haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance in meters between two WGS84 [lon, lat] coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_METERS * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def approximate_lon_lat(lon: float, lat: float) -> tuple[float, float]:
    """Round coordinates to ~1.1 km grid (2 decimals) for approximate family sharing."""
    return round(float(lon), 2), round(float(lat), 2)


def _approx_meters_to_degrees(meters: float, lat: float) -> float:
    lat_deg = meters / 111_320.0
    cos_lat = max(0.15, math.cos(math.radians(lat)))
    lon_deg = meters / (111_320.0 * cos_lat)
    return max(lat_deg, lon_deg)


def _safe_geometry(geojson: dict[str, Any] | None):
    if not geojson or not isinstance(geojson, dict):
        return None
    if geojson.get("type") not in {"Polygon", "MultiPolygon"}:
        return None
    try:
        geom = shape(geojson)
        if not geom.is_valid:
            geom = make_valid(geom)
        if geom.is_empty:
            return None
        return geom
    except Exception:
        return None


def match_point_to_alert(
    lon: float,
    lat: float,
    alert: dict[str, Any],
    *,
    accuracy_meters: float | None = None,
    district_hint: str | None = None,
) -> dict[str, Any] | None:
    """Return match details if ``(lon, lat)`` falls inside or matches ``alert``.

    Returns dict ``{"matchLevel": "polygon"|"circle"|"district"|"uncertain", "distanceMeters": float|None, "uncertain": bool}``
    or ``None`` if no match.
    """
    flon, flat = validate_lon_lat(lon, lat)
    point = Point(flon, flat)
    acc = max(0.0, float(accuracy_meters or 0.0))

    # 1. Exact Polygon / MultiPolygon matching
    geom = _safe_geometry(alert.get("geometry"))
    if geom is not None:
        try:
            if geom.covers(point):
                return {"matchLevel": "polygon", "distanceMeters": 0.0, "uncertain": False}
            if acc > 0:
                deg_buffer = _approx_meters_to_degrees(min(acc, 5000.0), flat)
                if geom.buffer(deg_buffer).covers(point):
                    # Estimate rough meters to boundary
                    dist_m = geom.distance(point) * 111_320.0 * math.cos(math.radians(flat))
                    return {
                        "matchLevel": "uncertain",
                        "distanceMeters": round(max(0.0, dist_m), 1),
                        "uncertain": True,
                    }
        except Exception:
            pass

    # 2. Official circular warning region (only when source explicitly provides center + radiusKm)
    circle = alert.get("circle")
    if isinstance(circle, dict) and circle.get("lon") is not None and circle.get("lat") is not None and circle.get("radiusKm"):
        try:
            clon, clat = validate_lon_lat(circle["lon"], circle["lat"])
            radius_m = float(circle["radiusKm"]) * 1000.0
            if radius_m > 0:
                dist_m = haversine_meters(flon, flat, clon, clat)
                if dist_m <= radius_m:
                    return {
                        "matchLevel": "circle",
                        "distanceMeters": 0.0,
                        "centerDistanceMeters": round(dist_m, 1),
                        "radiusMeters": round(radius_m, 1),
                        "boundaryRule": "inclusive (distance <= radius)",
                        "uncertain": False,
                    }
                if acc > 0 and dist_m <= radius_m + min(acc, 5000.0):
                    return {
                        "matchLevel": "uncertain",
                        "distanceMeters": round(dist_m - radius_m, 1),
                        "centerDistanceMeters": round(dist_m, 1),
                        "radiusMeters": round(radius_m, 1),
                        "boundaryRule": "accuracy buffer (distance <= radius + accuracy)",
                        "uncertain": True,
                    }
        except Exception:
            pass

    # 3. Verified administrative / district text match (only when geometry/circle absent)
    if geom is None and not circle and district_hint:
        hint_norm = district_hint.strip().lower()
        if hint_norm and len(hint_norm) >= 3:
            areas = [str(a).lower() for a in (alert.get("areas") or [])]
            codes = [str(c).lower() for c in (alert.get("areaCodes") or [])]
            if any(hint_norm in a for a in areas) or any(hint_norm == c for c in codes):
                return {"matchLevel": "district", "distanceMeters": None, "uncertain": False}

    return None


def find_matching_alerts(
    lon: float,
    lat: float,
    alerts: list[dict[str, Any]],
    *,
    accuracy_meters: float | None = None,
    district_hint: str | None = None,
) -> list[dict[str, Any]]:
    """Return every active alert matching the coordinate (handles overlapping warnings)."""
    matches: list[dict[str, Any]] = []
    for alert in alerts:
        res = match_point_to_alert(
            lon,
            lat,
            alert,
            accuracy_meters=accuracy_meters,
            district_hint=district_hint,
        )
        if res is not None:
            matches.append({"alert": alert, **res})
    return matches
