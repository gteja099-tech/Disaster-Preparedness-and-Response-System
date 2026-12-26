"""Official disaster guidance catalog loader and query service.

Supports both:
- The merged AI release catalog format (``guides`` as an array, ``directories``
  as an array, plus optional separate ``sources/registry.json``).
- The legacy bundled backend catalog format (``guides`` as a dict keyed by
  hazard, ``locations``, ``sources``, ``suppliesCatalog``).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("saathi_api.catalog")

SUPPORTED_HAZARDS = ("flood", "cyclone", "earthquake", "fire", "landslide", "severe_storm")
SUPPORTED_LANGUAGES = ("en", "hi", "te")
SUPPORTED_LOCATIONS = ("IN-AP-VSKP", "IN-TS-HYD", "IN-GENERAL")

_FALLBACK_CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog.v1.json"
_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_REGISTRY_PATH = _REPO_ROOT / "ai-features" / "content" / "sources" / "registry.json"

_LOCATION_META: dict[str, dict[str, str]] = {
    "IN-AP-VSKP": {
        "name": "Visakhapatnam, Andhra Pradesh",
        "state": "Andhra Pradesh",
        "officialAlertsUrl": "https://apsdma.ap.gov.in/",
    },
    "IN-TS-HYD": {
        "name": "Hyderabad, Telangana",
        "state": "Telangana",
        "officialAlertsUrl": "https://mausam.imd.gov.in/",
    },
    "IN-GENERAL": {
        "name": "India (National General Guidance)",
        "state": "National",
        "officialAlertsUrl": "https://mausam.imd.gov.in/",
    },
}

_PHASE_META: tuple[tuple[str, str, str], ...] = (
    ("before", "before", "Before the disaster"),
    ("during", "during", "During the disaster"),
    ("after", "after", "After the disaster"),
    ("evacuation", "evacuation", "Evacuation guidance"),
    ("firstAid", "first_aid", "First-aid awareness"),
)


def _infer_supply_priority(item: dict[str, Any]) -> int:
    """Assign deterministic priority 1 (highest) to 3 (lowest) from appliesTo tags."""
    if isinstance(item.get("priority"), int) and 1 <= item["priority"] <= 3:
        return int(item["priority"])
    applies = {str(x) for x in (item.get("appliesTo") or [])}
    item_id = str(item.get("id") or item.get("itemId") or "").lower()
    if any(k in item_id for k in ("water", "first-aid", "first_aid", "meds", "medication", "torch", "fire")):
        return 1
    if "all" in applies:
        return 1 if any(k in item_id for k in ("food", "doc")) else 2
    if applies & {"medication", "mobility", "child", "olderAdult"}:
        return 1
    return 3


def _normalize_source_entry(raw: dict[str, Any], fallback_id: str = "") -> dict[str, Any]:
    sid = str(raw.get("id") or raw.get("sourceId") or fallback_id).strip()
    return {
        "id": sid,
        "publisher": str(raw.get("publisher") or ""),
        "title": str(raw.get("title") or sid),
        "url": str(raw.get("url") or ""),
        "section": str(raw.get("section") or ""),
        "checkedOn": str(raw.get("checkedOn") or "2026-12-24"),
        "language": str(raw.get("language") or "en"),
    }


def _build_sections_from_phases(localized: dict[str, Any]) -> list[dict[str, Any]]:
    """Build frontend-compatible ``sections`` list alongside phase arrays."""
    sections: list[dict[str, Any]] = []
    for phase_key, ui_phase, default_title in _PHASE_META:
        steps = localized.get(phase_key) or []
        if not steps:
            continue
        texts: list[str] = []
        source_ids: list[str] = []
        seen_sids: set[str] = set()
        for step in steps:
            if not isinstance(step, dict):
                continue
            text = str(step.get("text") or "").strip()
            if text:
                texts.append(text)
            for sid in step.get("sourceIds") or []:
                s = str(sid)
                if s and s not in seen_sids:
                    seen_sids.add(s)
                    source_ids.append(s)
        if texts:
            sections.append(
                {
                    "id": f"sec-{ui_phase}",
                    "phase": ui_phase,
                    "title": default_title,
                    "body": " ".join(texts),
                    "sourceIds": source_ids,
                }
            )
    return sections


class CatalogService:
    """Loads and serves verified disaster guidance independently of AI availability."""

    def __init__(
        self,
        catalog_path: str | Path | None = None,
        source_registry_path: str | Path | None = None,
    ) -> None:
        self._requested_path = Path(catalog_path) if catalog_path else None
        self._registry_path = Path(source_registry_path) if source_registry_path else _DEFAULT_REGISTRY_PATH
        self._using_fallback = False
        self._format = "empty"
        self._load_error: str | None = None
        self._data: dict[str, Any] = {}
        self._sources: dict[str, dict[str, Any]] = {}
        self._locations: list[dict[str, Any]] = []
        self._supplies: list[dict[str, Any]] = []
        self._guides_index: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.reload()

    def _load_registry_sources(self, catalog_path: Path | None) -> dict[str, dict[str, Any]]:
        candidates: list[Path] = []
        if self._registry_path:
            candidates.append(self._registry_path)
        if catalog_path:
            candidates.append(catalog_path.parent.parent / "sources" / "registry.json")
        candidates.append(_DEFAULT_REGISTRY_PATH)

        sources: dict[str, dict[str, Any]] = {}
        for path in candidates:
            if not path or not path.is_file():
                continue
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                for item in raw.get("sources", []):
                    if isinstance(item, dict):
                        norm = _normalize_source_entry(item)
                        if norm["id"] and item.get("reviewState", "approved") == "approved":
                            sources[norm["id"]] = norm
                if sources:
                    break
            except Exception as exc:
                logger.warning("Failed to load source registry %s: %s", path, exc)
        return sources

    def _normalize_release_catalog(self, raw: dict[str, Any], catalog_path: Path | None) -> None:
        """Normalize AI-features release catalog (guides list + directories list)."""
        sources = self._load_registry_sources(catalog_path)
        revision = str(raw.get("revision") or "2026.12.24-v1")
        guides_list = raw.get("guides")
        if not isinstance(guides_list, list) or not guides_list:
            raise ValueError("Release catalog 'guides' must be a non-empty list.")

        guides_index: dict[tuple[str, str, str], dict[str, Any]] = {}
        supplies_map: dict[str, dict[str, Any]] = {}
        hazards_by_loc: dict[str, set[str]] = {}

        for entry in guides_list:
            if not isinstance(entry, dict):
                continue
            hazard = str(entry.get("hazard") or "").strip().lower()
            loc_id = str(entry.get("locationId") or "IN-GENERAL").strip()
            lang = str(entry.get("contentLang") or entry.get("requestedLang") or "en").strip().lower()
            if not hazard:
                continue

            for src in entry.get("sources") or []:
                if isinstance(src, dict):
                    norm_src = _normalize_source_entry(src)
                    if norm_src["id"] and norm_src["id"] not in sources:
                        sources[norm_src["id"]] = norm_src

            guide_supplies: list[dict[str, Any]] = []
            for sup in entry.get("supplies") or []:
                if not isinstance(sup, dict):
                    continue
                item_id = str(sup.get("id") or sup.get("itemId") or "").strip()
                if not item_id:
                    continue
                priority = _infer_supply_priority(sup)
                raw_price = sup.get("unitPricePaise")
                price: int | None = int(raw_price) if isinstance(raw_price, int) and not isinstance(raw_price, bool) else None
                sup_sources = [str(s) for s in (sup.get("sourceIds") or []) if str(s)]
                applies_to = [str(a) for a in (sup.get("appliesTo") or ["all"])]
                norm_sup = {
                    "id": item_id,
                    "itemId": item_id,
                    "label": str(sup.get("label") or item_id),
                    "note": str(sup.get("note") or ""),
                    "appliesTo": applies_to,
                    "priority": priority,
                    "unitPricePaise": price,
                    "sourceIds": sup_sources,
                }
                guide_supplies.append(norm_sup)

                if item_id not in supplies_map:
                    supplies_map[item_id] = {
                        **norm_sup,
                        "hazards": [hazard],
                    }
                else:
                    if hazard not in supplies_map[item_id]["hazards"]:
                        supplies_map[item_id]["hazards"].append(hazard)
                    for sid in sup_sources:
                        if sid not in supplies_map[item_id]["sourceIds"]:
                            supplies_map[item_id]["sourceIds"].append(sid)

            guide_source_ids = sorted(
                {
                    str(s.get("id") or s.get("sourceId"))
                    for s in (entry.get("sources") or [])
                    if isinstance(s, dict) and (s.get("id") or s.get("sourceId"))
                }
            )
            for phase_key in ("before", "during", "after", "evacuation", "firstAid"):
                for step in entry.get(phase_key) or []:
                    if isinstance(step, dict):
                        for sid in step.get("sourceIds") or []:
                            guide_source_ids.append(str(sid))
            guide_source_ids = sorted(set(guide_source_ids))

            normalized_guide = {
                "hazard": hazard,
                "locationId": loc_id,
                "contentLang": lang,
                "revision": str(entry.get("revision") or revision),
                "title": str(entry.get("title") or f"{hazard.title()} Preparedness Guide"),
                "before": list(entry.get("before") or []),
                "during": list(entry.get("during") or []),
                "after": list(entry.get("after") or []),
                "evacuation": list(entry.get("evacuation") or []),
                "firstAid": list(entry.get("firstAid") or []),
                "supplies": guide_supplies,
                "sourceIds": guide_source_ids,
                "notice": str(entry.get("notice") or ""),
            }
            guides_index[(hazard, loc_id, lang)] = normalized_guide
            hazards_by_loc.setdefault(loc_id, set()).add(hazard)

        if not guides_index:
            raise ValueError("No valid guide entries found in release catalog.")

        directories_list = raw.get("directories") or []
        locations: list[dict[str, Any]] = []
        seen_locs: set[str] = set()
        if isinstance(directories_list, list):
            for directory in directories_list:
                if not isinstance(directory, dict):
                    continue
                loc_id = str(directory.get("locationId") or "").strip()
                if not loc_id:
                    continue
                seen_locs.add(loc_id)
                for src in directory.get("sources") or []:
                    if isinstance(src, dict):
                        norm_src = _normalize_source_entry(src)
                        if norm_src["id"] and norm_src["id"] not in sources:
                            sources[norm_src["id"]] = norm_src
                meta = _LOCATION_META.get(loc_id, {})
                helplines: list[dict[str, Any]] = []
                for contact in directory.get("contacts") or []:
                    if not isinstance(contact, dict):
                        continue
                    c_sids = [str(s) for s in (contact.get("sourceIds") or []) if str(s)]
                    helplines.append(
                        {
                            "id": str(contact.get("id") or f"dir-{loc_id}-{contact.get('number', '')}"),
                            "name": str(contact.get("label") or contact.get("name") or "Emergency Helpline"),
                            "label": str(contact.get("label") or contact.get("name") or "Emergency Helpline"),
                            "number": str(contact.get("number") or ""),
                            "description": str(contact.get("scope") or "Official emergency helpline").title() + " helpline",
                            "category": str(contact.get("scope") or "general"),
                            "url": str(contact.get("url") or ""),
                            "locationId": loc_id,
                            "language": "en",
                            "reviewedOn": "2026-12-24",
                            "revision": revision,
                            "sourceId": c_sids[0] if c_sids else "",
                            "sourceIds": c_sids,
                        }
                    )
                supported = sorted(hazards_by_loc.get(loc_id, set()) | set(SUPPORTED_HAZARDS))
                locations.append(
                    {
                        "id": loc_id,
                        "locationId": loc_id,
                        "name": meta.get("name") or str(directory.get("displayName") or loc_id),
                        "state": meta.get("state") or loc_id,
                        "officialAlertsUrl": meta.get("officialAlertsUrl") or "https://mausam.imd.gov.in/",
                        "supportedHazards": supported,
                        "helplines": helplines,
                    }
                )

        # Ensure all canonical locations are present
        for loc_id in SUPPORTED_LOCATIONS:
            if loc_id not in seen_locs:
                meta = _LOCATION_META[loc_id]
                locations.append(
                    {
                        "id": loc_id,
                        "locationId": loc_id,
                        "name": meta["name"],
                        "state": meta["state"],
                        "officialAlertsUrl": meta["officialAlertsUrl"],
                        "supportedHazards": list(SUPPORTED_HAZARDS),
                        "helplines": [],
                    }
                )

        self._format = "release"
        self._sources = sources
        self._locations = locations
        self._supplies = list(supplies_map.values())
        self._guides_index = guides_index
        self._data = {
            "revision": revision,
            "sources": sources,
            "locations": locations,
            "suppliesCatalog": self._supplies,
            "guides": raw["guides"],
        }

    def _normalize_legacy_catalog(self, raw: dict[str, Any]) -> None:
        """Normalize legacy dict-keyed catalog (backend/saathi_api/data/catalog.v1.json)."""
        guides_dict = raw.get("guides")
        if not isinstance(guides_dict, dict) or not guides_dict:
            raise ValueError("Legacy catalog 'guides' must be a non-empty object.")

        revision = str(raw.get("revision") or "v1")
        sources: dict[str, dict[str, Any]] = {}
        for sid, sdata in (raw.get("sources") or {}).items():
            if isinstance(sdata, dict):
                sources[sid] = _normalize_source_entry(sdata, fallback_id=sid)

        supplies_list: list[dict[str, Any]] = []
        for s in raw.get("suppliesCatalog") or []:
            if not isinstance(s, dict):
                continue
            item_id = str(s.get("itemId") or s.get("id") or "")
            if not item_id:
                continue
            supplies_list.append(
                {
                    **s,
                    "id": item_id,
                    "itemId": item_id,
                    "label": str(s.get("label") or item_id),
                    "note": str(s.get("note") or ""),
                    "priority": int(s.get("priority", 2)),
                    "unitPricePaise": s.get("unitPricePaise"),
                    "hazards": list(s.get("hazards") or []),
                    "sourceIds": list(s.get("sourceIds") or []),
                }
            )

        locations: list[dict[str, Any]] = []
        for loc in raw.get("locations") or []:
            if not isinstance(loc, dict):
                continue
            loc_id = str(loc.get("locationId") or loc.get("id") or "")
            helplines = []
            for h in loc.get("helplines") or []:
                if not isinstance(h, dict):
                    continue
                sid = str(h.get("sourceId") or "")
                helplines.append(
                    {
                        "id": str(h.get("id") or f"hl-{loc_id}-{h.get('number', '')}"),
                        "name": str(h.get("name") or ""),
                        "label": str(h.get("name") or ""),
                        "number": str(h.get("number") or ""),
                        "description": str(h.get("category") or "Emergency") + " helpline",
                        "category": str(h.get("category") or "general"),
                        "locationId": loc_id,
                        "language": "en",
                        "reviewedOn": "2026-12-24",
                        "revision": revision,
                        "sourceId": sid,
                        "sourceIds": [sid] if sid else [],
                        "url": "",
                    }
                )
            locations.append(
                {
                    "id": loc_id,
                    "locationId": loc_id,
                    "name": str(loc.get("name") or loc_id),
                    "state": str(loc.get("state") or ""),
                    "officialAlertsUrl": str(loc.get("officialAlertsUrl") or "https://mausam.imd.gov.in/"),
                    "supportedHazards": list(loc.get("supportedHazards") or SUPPORTED_HAZARDS),
                    "helplines": helplines,
                }
            )

        guides_index: dict[tuple[str, str, str], dict[str, Any]] = {}
        for hazard, entry in guides_dict.items():
            if not isinstance(entry, dict):
                continue
            base_sids = list(entry.get("sourceIds") or [])
            for lang, localized in (entry.get("translations") or {}).items():
                if not isinstance(localized, dict):
                    continue
                all_sids = set(base_sids)
                for phase_key in ("before", "during", "after", "evacuation", "firstAid"):
                    for step in localized.get(phase_key) or []:
                        if isinstance(step, dict):
                            all_sids.update(str(s) for s in (step.get("sourceIds") or []))
                guides_index[(hazard, "IN-GENERAL", lang)] = {
                    "hazard": hazard,
                    "locationId": "IN-GENERAL",
                    "contentLang": lang,
                    "revision": revision,
                    "title": str(localized.get("title") or f"{hazard.title()} Preparedness Guide"),
                    "before": list(localized.get("before") or []),
                    "during": list(localized.get("during") or []),
                    "after": list(localized.get("after") or []),
                    "evacuation": list(localized.get("evacuation") or []),
                    "firstAid": list(localized.get("firstAid") or []),
                    "supplies": [
                        {
                            "id": s["itemId"],
                            "itemId": s["itemId"],
                            "label": s["label"],
                            "note": s.get("note", ""),
                            "priority": s["priority"],
                            "unitPricePaise": s["unitPricePaise"],
                            "sourceIds": list(base_sids),
                        }
                        for s in supplies_list
                        if hazard in s.get("hazards", [])
                    ],
                    "sourceIds": sorted(all_sids),
                    "notice": "",
                }

        self._format = "legacy"
        self._sources = sources
        self._locations = locations
        self._supplies = supplies_list
        self._guides_index = guides_index
        self._data = {
            **raw,
            "revision": revision,
            "sources": sources,
            "locations": locations,
            "suppliesCatalog": supplies_list,
        }

    def _load_file(self, path: Path) -> None:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Catalog JSON root must be an object.")
        guides = raw.get("guides")
        if isinstance(guides, list):
            self._normalize_release_catalog(raw, path)
        elif isinstance(guides, dict):
            self._normalize_legacy_catalog(raw)
        else:
            raise ValueError("Catalog 'guides' must be a list (release) or dict (legacy).")

    def reload(self) -> None:
        self._load_error = None
        self._format = "empty"
        self._data = {}
        self._sources = {}
        self._locations = []
        self._supplies = []
        self._guides_index = {}

        if self._requested_path and self._requested_path.is_file():
            try:
                self._load_file(self._requested_path)
                self._using_fallback = False
                return
            except Exception as exc:
                self._load_error = str(exc)
                logger.warning("Failed to load requested catalog %s: %s", self._requested_path, exc)

        if _FALLBACK_CATALOG_PATH.is_file():
            try:
                self._load_file(_FALLBACK_CATALOG_PATH)
                self._using_fallback = True
                return
            except Exception as exc:
                self._load_error = str(exc)
                logger.error("Failed to load fallback catalog %s: %s", _FALLBACK_CATALOG_PATH, exc)

        self._using_fallback = True

    def health(self) -> str:
        if not self._guides_index or not self._locations:
            return "unavailable"
        return "ok"

    @property
    def revision(self) -> str:
        return str(self._data.get("revision", "v1"))

    @property
    def format_name(self) -> str:
        return self._format

    def get_locations(self) -> list[dict[str, Any]]:
        return [
            {
                "id": loc["locationId"],
                "locationId": loc["locationId"],
                "name": loc["name"],
                "state": loc["state"],
                "officialAlertsUrl": loc.get("officialAlertsUrl", ""),
                "supportedHazards": loc.get("supportedHazards", list(SUPPORTED_HAZARDS)),
            }
            for loc in self._locations
        ]

    def get_location(self, location_id: str) -> dict[str, Any] | None:
        for loc in self._locations:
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
        if not items and location_id != "IN-GENERAL":
            fallback_loc = self.get_location("IN-GENERAL")
            if fallback_loc:
                items = list(fallback_loc.get("helplines", []))
        source_ids: set[str] = set()
        for item in items:
            if item.get("sourceId"):
                source_ids.add(str(item["sourceId"]))
            for sid in item.get("sourceIds") or []:
                source_ids.add(str(sid))
        return {
            "locationId": loc["locationId"],
            "locationName": loc["name"],
            "hazard": hazard,
            "items": items,
            "sources": self.resolve_sources(sorted(source_ids)),
            "notice": "Verified official emergency numbers from the approved catalog.",
        }

    def resolve_sources(self, source_ids: list[str]) -> list[dict[str, Any]]:
        resolved: list[dict[str, Any]] = []
        seen: set[str] = set()
        for sid in source_ids:
            if sid in self._sources and sid not in seen:
                seen.add(sid)
                resolved.append(self._sources[sid])
        return resolved

    def filter_valid_source_ids(self, source_ids: list[str]) -> list[str]:
        return [sid for sid in source_ids if sid in self._sources]

    def get_supplies_for_hazard(self, hazard: str) -> list[dict[str, Any]]:
        return [
            dict(item)
            for item in self._supplies
            if hazard in item.get("hazards", [])
        ]

    def get_all_supply_ids(self) -> list[str]:
        return [item["itemId"] for item in self._supplies]

    def _lookup_guide_entry(self, hazard: str, location_id: str, lang: str) -> tuple[dict[str, Any], bool, bool]:
        """Resolve exact (hazard, location, lang) with transparent fallbacks."""
        candidates = [
            (hazard, location_id, lang, False, False),
            (hazard, location_id, "en", False, lang != "en"),
            (hazard, "IN-GENERAL", lang, location_id != "IN-GENERAL", False),
            (hazard, "IN-GENERAL", "en", location_id != "IN-GENERAL", lang != "en"),
        ]
        for h, loc, l, loc_fb, lang_fb in candidates:
            entry = self._guides_index.get((h, loc, l))
            if entry is not None:
                return entry, loc_fb, lang_fb
        raise KeyError(f"Unsupported hazard: {hazard}")

    def get_guide(
        self,
        hazard: str,
        location_id: str = "IN-GENERAL",
        lang: str = "en",
    ) -> dict[str, Any]:
        entry, location_fallback, lang_fallback = self._lookup_guide_entry(hazard, location_id, lang)
        content_lang = entry["contentLang"]

        notices: list[str] = []
        if entry.get("notice"):
            notices.append(entry["notice"])
        if location_fallback:
            notices.append(
                f"Showing national approved guidance because a '{location_id}'-specific guide is not published for '{hazard}'."
            )
        if lang_fallback:
            notices.append(
                f"Verified guidance is currently shown in '{content_lang}' because "
                f"'{lang}' translation is not yet published for this hazard."
            )
        if self._using_fallback and self._requested_path:
            notices.append("Using bundled approved catalog while external release file is absent or invalid.")

        all_source_ids = set(entry.get("sourceIds", []))
        for phase_key in ("before", "during", "after", "evacuation", "firstAid"):
            for step in entry.get(phase_key, []):
                if isinstance(step, dict):
                    all_source_ids.update(step.get("sourceIds", []))

        resolved_sources = self.resolve_sources(sorted(all_source_ids))
        checked_on = max(
            (s.get("checkedOn", "2026-12-24") for s in resolved_sources),
            default="2026-12-24",
        )
        sections = _build_sections_from_phases(entry)
        before_texts = [str(s.get("text", "")).strip() for s in (entry.get("before") or []) if isinstance(s, dict)]
        summary = before_texts[0] if before_texts else f"Verified preparedness guidance for {hazard.replace('_', ' ')}."

        supplies = list(entry.get("supplies") or [])
        if not supplies:
            supplies = [
                {
                    "id": s["itemId"],
                    "itemId": s["itemId"],
                    "label": s["label"],
                    "note": s.get("note", ""),
                    "priority": s["priority"],
                    "unitPricePaise": s["unitPricePaise"],
                    "sourceIds": list(entry.get("sourceIds", [])),
                }
                for s in self.get_supplies_for_hazard(hazard)
            ]

        return {
            "hazard": hazard,
            "locationId": location_id,
            "requestedLang": lang,
            "lang": content_lang,
            "contentLang": content_lang,
            "revision": entry["revision"],
            "reviewedOn": checked_on,
            "verifiedTranslation": content_lang == lang,
            "withdrawn": False,
            "title": entry["title"],
            "summary": summary,
            "sections": sections,
            "before": entry["before"],
            "during": entry["during"],
            "after": entry["after"],
            "evacuation": entry["evacuation"],
            "firstAid": entry["firstAid"],
            "supplies": supplies,
            "sources": resolved_sources,
            "notice": " ".join(notices).strip(),
        }
