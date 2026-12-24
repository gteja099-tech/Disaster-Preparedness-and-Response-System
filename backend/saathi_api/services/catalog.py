"""Official disaster guidance catalog loader and query service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SUPPORTED_HAZARDS = ("flood", "cyclone", "earthquake", "fire", "landslide", "severe_storm")
SUPPORTED_LANGUAGES = ("en", "hi", "te")
SUPPORTED_LOCATIONS = ("IN-AP-VSKP", "IN-TS-HYD", "IN-GENERAL")

_FALLBACK_CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog.v1.json"


class CatalogService:
    """Loads and serves verified disaster guidance independently of AI availability."""

    def __init__(self, catalog_path: str | Path | None = None) -> None:
        self._requested_path = Path(catalog_path) if catalog_path else None
        self._using_fallback = False
        self._data: dict[str, Any] = {}
        self.reload()

    def reload(self) -> None:
        if self._requested_path and self._requested_path.is_file():
            raw = self._requested_path.read_text(encoding="utf-8")
            self._data = json.loads(raw)
            self._using_fallback = False
        elif _FALLBACK_CATALOG_PATH.is_file():
            raw = _FALLBACK_CATALOG_PATH.read_text(encoding="utf-8")
            self._data = json.loads(raw)
            self._using_fallback = True
        else:
            self._data = {}
            self._using_fallback = True

    def health(self) -> str:
        if not self._data or "guides" not in self._data:
            return "unavailable"
        return "ok"

    @property
    def revision(self) -> str:
        return str(self._data.get("revision", "v1"))

    def get_locations(self) -> list[dict[str, Any]]:
        locations = self._data.get("locations", [])
        return [
            {
                "locationId": loc["locationId"],
                "name": loc["name"],
                "state": loc["state"],
                "officialAlertsUrl": loc.get("officialAlertsUrl", ""),
                "supportedHazards": loc.get("supportedHazards", list(SUPPORTED_HAZARDS)),
            }
            for loc in locations
        ]

    def get_location(self, location_id: str) -> dict[str, Any] | None:
        for loc in self._data.get("locations", []):
            if loc.get("locationId") == location_id:
                return loc
        return None

    def get_helplines(
        self,
        location_id: str = "IN-GENERAL",
        hazard: str | None = None,
    ) -> dict[str, Any]:
        loc = self.get_location(location_id) or self.get_location("IN-GENERAL")
        if not loc:
            return {
                "locationId": location_id,
                "items": [],
                "sources": [],
                "notice": "No verified helplines are available in the catalog.",
            }
        items = list(loc.get("helplines", []))
        source_ids = sorted({item.get("sourceId", "") for item in items if item.get("sourceId")})
        return {
            "locationId": loc["locationId"],
            "locationName": loc["name"],
            "hazard": hazard,
            "items": items,
            "sources": self.resolve_sources(source_ids),
            "notice": "Verified official emergency numbers from the approved catalog.",
        }

    def resolve_sources(self, source_ids: list[str]) -> list[dict[str, Any]]:
        all_sources = self._data.get("sources", {})
        resolved: list[dict[str, Any]] = []
        seen: set[str] = set()
        for sid in source_ids:
            if sid in all_sources and sid not in seen:
                seen.add(sid)
                resolved.append(all_sources[sid])
        return resolved

    def filter_valid_source_ids(self, source_ids: list[str]) -> list[str]:
        all_sources = self._data.get("sources", {})
        return [sid for sid in source_ids if sid in all_sources]

    def get_supplies_for_hazard(self, hazard: str) -> list[dict[str, Any]]:
        items = self._data.get("suppliesCatalog", [])
        return [
            dict(item)
            for item in items
            if hazard in item.get("hazards", [])
        ]

    def get_all_supply_ids(self) -> list[str]:
        return [item["itemId"] for item in self._data.get("suppliesCatalog", [])]

    def get_guide(
        self,
        hazard: str,
        location_id: str = "IN-GENERAL",
        lang: str = "en",
    ) -> dict[str, Any]:
        guides = self._data.get("guides", {})
        hazard_entry = guides.get(hazard)
        if not hazard_entry:
            raise KeyError(f"Unsupported hazard: {hazard}")

        translations = hazard_entry.get("translations", {})
        content_lang = lang if lang in translations else "en"
        localized = translations.get(content_lang) or next(iter(translations.values()), {})

        notice = ""
        if content_lang != lang:
            notice = (
                f"Verified guidance is currently shown in '{content_lang}' because "
                f"'{lang}' translation is not yet published for this hazard."
            )
        if self._using_fallback and self._requested_path:
            fallback_note = "Using bundled approved catalog while external release file is absent."
            notice = f"{notice} {fallback_note}".strip()

        supplies = [
            {
                "itemId": s["itemId"],
                "label": s["label"],
                "priority": s["priority"],
                "unitPricePaise": s["unitPricePaise"],
                "sourceIds": list(hazard_entry.get("sourceIds", [])),
            }
            for s in self.get_supplies_for_hazard(hazard)
        ]

        all_source_ids = set(hazard_entry.get("sourceIds", []))
        for section in ("before", "during", "after", "evacuation", "firstAid"):
            for step in localized.get(section, []):
                all_source_ids.update(step.get("sourceIds", []))

        return {
            "hazard": hazard,
            "locationId": location_id,
            "requestedLang": lang,
            "contentLang": content_lang,
            "revision": self.revision,
            "title": localized.get("title", f"{hazard.title()} Preparedness Guide"),
            "before": localized.get("before", []),
            "during": localized.get("during", []),
            "after": localized.get("after", []),
            "evacuation": localized.get("evacuation", []),
            "firstAid": localized.get("firstAid", []),
            "supplies": supplies,
            "sources": self.resolve_sources(sorted(all_source_ids)),
            "notice": notice,
        }
