"""Configurable adapter for authorized government weather and disaster alert providers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

from saathi_api.services.catalog import CatalogService, SUPPORTED_LOCATIONS
from saathi_api.utils.common import utc_iso, utc_now


@dataclass
class _LocationCache:
    items: list[dict[str, Any]] = field(default_factory=list)
    last_success_at: datetime | None = None
    last_checked_at: datetime | None = None


class AlertsService:
    """Fetches, validates, deduplicates, and caches official alerts."""

    def __init__(
        self,
        catalog: CatalogService,
        provider_url: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float = 5.0,
        stale_after_seconds: int = 900,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.catalog = catalog
        self.provider_url = provider_url.rstrip("/") if provider_url else None
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.stale_after_seconds = stale_after_seconds
        self._http_client = http_client
        self._cache: dict[str, _LocationCache] = {}
        self._last_status: str = "unavailable" if not self.provider_url else "ok"

    def health(self) -> str:
        if not self.provider_url:
            return "unavailable"
        return self._last_status

    async def get_alerts(
        self,
        location_id: str,
        hazard: str | None = None,
    ) -> dict[str, Any]:
        checked_at = utc_now()
        location = self.catalog.get_location(location_id)
        official_url = (
            location.get("officialAlertsUrl", "https://mausam.imd.gov.in/")
            if location
            else "https://mausam.imd.gov.in/"
        )

        if location_id not in SUPPORTED_LOCATIONS or location is None:
            return {
                "locationId": location_id,
                "status": "unsupported",
                "lastCheckedAt": utc_iso(checked_at),
                "lastSuccessAt": None,
                "items": [],
                "officialUrl": official_url,
                "notice": "Location is not mapped to an authorized alert feed.",
            }

        cache = self._cache.setdefault(location_id, _LocationCache())
        cache.last_checked_at = checked_at

        if not self.provider_url:
            self._last_status = "unavailable"
            return {
                "locationId": location_id,
                "status": "unavailable",
                "lastCheckedAt": utc_iso(checked_at),
                "lastSuccessAt": utc_iso(cache.last_success_at) if cache.last_success_at else None,
                "items": [],
                "officialUrl": official_url,
                "notice": (
                    "Official live alert feed is not configured. Do not assume safety from "
                    "missing alerts; check the official government portal directly."
                ),
            }

        try:
            raw_items = await self._fetch_provider(location_id)
            normalized = self._normalize_items(raw_items, location_id, hazard, checked_at)
            cache.items = normalized
            cache.last_success_at = checked_at
            self._last_status = "ok"

            status = "live" if normalized else "empty"
            notice = (
                "Active official advisories from authorized provider."
                if normalized
                else "No active alerts returned by the provider at this check. Missing alerts do not guarantee safety; monitor local authorities."
            )
            return {
                "locationId": location_id,
                "status": status,
                "lastCheckedAt": utc_iso(checked_at),
                "lastSuccessAt": utc_iso(cache.last_success_at),
                "items": normalized,
                "officialUrl": official_url,
                "notice": notice,
            }
        except (httpx.HTTPError, httpx.TimeoutException, ValueError):
            # Fall back to cached items only if available; mark stale/unavailable
            if cache.last_success_at is not None:
                self._last_status = "degraded"
                active_cached = self._filter_unexpired(cache.items, checked_at)
                return {
                    "locationId": location_id,
                    "status": "stale",
                    "lastCheckedAt": utc_iso(checked_at),
                    "lastSuccessAt": utc_iso(cache.last_success_at),
                    "items": active_cached,
                    "officialUrl": official_url,
                    "notice": (
                        "Official alert provider could not be reached; showing last cached "
                        "advisories. Verify directly with official sources."
                    ),
                }

            self._last_status = "unavailable"
            return {
                "locationId": location_id,
                "status": "unavailable",
                "lastCheckedAt": utc_iso(checked_at),
                "lastSuccessAt": None,
                "items": [],
                "officialUrl": official_url,
                "notice": (
                    "Official alert provider is currently unavailable. Absence of alerts does "
                    "not indicate safety; consult official portals directly."
                ),
            }

    async def _fetch_provider(self, location_id: str) -> list[dict[str, Any]]:
        headers: dict[str, str] = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        params = {"locationId": location_id}
        if self._http_client is not None:
            resp = await self._http_client.get(
                self.provider_url,
                params=params,
                headers=headers,
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
        else:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(self.provider_url, params=params, headers=headers)
                resp.raise_for_status()
                data = resp.json()

        if isinstance(data, dict):
            items = data.get("items", data.get("alerts", []))
            return list(items) if isinstance(items, list) else []
        if isinstance(data, list):
            return data
        raise ValueError("Unexpected alert provider payload")

    def _normalize_items(
        self,
        raw_items: list[dict[str, Any]],
        location_id: str,
        hazard: str | None,
        now: datetime,
    ) -> list[dict[str, Any]]:
        seen_ids: set[str] = set()
        cancelled_ids: set[str] = set()
        valid: list[dict[str, Any]] = []

        # Collect cancellations first
        for item in raw_items:
            status_val = str(item.get("status", "")).lower()
            if status_val in {"cancel", "cancelled", "expired"} or item.get("cancelled") is True:
                ref_id = str(item.get("cancelsAlertId") or item.get("id") or "")
                if ref_id:
                    cancelled_ids.add(ref_id)

        for item in raw_items:
            alert_id = str(item.get("id") or item.get("alertId") or "").strip()
            if not alert_id or alert_id in seen_ids or alert_id in cancelled_ids:
                continue
            status_val = str(item.get("status", "actual")).lower()
            if status_val in {"cancel", "cancelled", "expired"} or item.get("cancelled") is True:
                continue

            item_loc = item.get("locationId")
            if item_loc and item_loc not in (location_id, "IN-GENERAL"):
                continue

            item_hazard = item.get("hazard")
            if hazard and item_hazard and item_hazard != hazard:
                continue

            expires_raw = item.get("expiresAt")
            if expires_raw and self._is_expired(str(expires_raw), now):
                continue

            headline = str(item.get("headline") or item.get("title") or "Official Advisory")
            description = str(item.get("description") or item.get("summary") or "")
            issuer = str(item.get("issuer") or item.get("sourceName") or "Official Disaster Authority")
            official_url = str(item.get("officialUrl") or item.get("sourceUrl") or "")
            issued_at = str(item.get("issuedAt") or utc_iso(now))
            seen_ids.add(alert_id)
            valid.append(
                {
                    "id": alert_id,
                    "hazard": item_hazard or hazard or "severe_storm",
                    "locationId": item_loc or location_id,
                    "severity": str(item.get("severity", "advisory")),
                    "headline": headline,
                    "title": headline,
                    "description": description,
                    "summary": description,
                    "issuer": issuer,
                    "sourceName": issuer,
                    "issuedAt": issued_at,
                    "expiresAt": str(expires_raw) if expires_raw else None,
                    "officialUrl": official_url,
                    "sourceUrl": official_url,
                }
            )
        return valid

    def _filter_unexpired(
        self,
        items: list[dict[str, Any]],
        now: datetime,
    ) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for item in items:
            exp = item.get("expiresAt")
            if exp and self._is_expired(str(exp), now):
                continue
            result.append(item)
        return result

    @staticmethod
    def _is_expired(iso_str: str, now: datetime) -> bool:
        try:
            parsed = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed <= now
        except ValueError:
            return False
