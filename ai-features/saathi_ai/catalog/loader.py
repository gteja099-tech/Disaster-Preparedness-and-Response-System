"""Catalog loader, registry verifier, and deterministic fallback resolution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from saathi_ai.catalog.models import (
    ALLOWED_HAZARDS,
    ALLOWED_LANGS,
    ALLOWED_LOCATIONS,
    Catalog,
    Guide,
    LocationDirectory,
    SafetyFact,
    SourceRecord,
    SourceRef,
    SupplyItem,
)


class CatalogStore:
    """In-memory accessor over the verified release catalog and source registry."""

    def __init__(
        self,
        catalog: Catalog,
        registry: dict[str, SourceRecord] | None = None,
    ) -> None:
        self.catalog = catalog
        self.registry: dict[str, SourceRecord] = registry or {}
        self._guide_index: dict[tuple[str, str, str], Guide] = {}
        self._dir_index: dict[str, LocationDirectory] = {}
        self._fact_index: dict[str, tuple[Guide, str, SafetyFact]] = {}
        self._supply_index: dict[str, tuple[Guide, SupplyItem]] = {}
        self._source_index: dict[str, SourceRef] = {}
        self._build_indexes()

    def _build_indexes(self) -> None:
        for guide in self.catalog.guides:
            key = (guide.hazard, guide.locationId, guide.requestedLang)
            self._guide_index[key] = guide
            for src in guide.sources:
                self._source_index.setdefault(src.id, src)
            for stage, fact in guide.iter_facts():
                self._fact_index[fact.id] = (guide, stage, fact)
            for item in guide.supplies:
                self._supply_index.setdefault(item.id, (guide, item))

        for directory in self.catalog.directories:
            self._dir_index[directory.locationId] = directory
            for src in directory.sources:
                self._source_index.setdefault(src.id, src)

    @property
    def revision(self) -> str:
        return self.catalog.revision

    def get_source(self, source_id: str) -> SourceRef | None:
        return self._source_index.get(source_id)

    def is_source_approved(self, source_id: str) -> bool:
        if source_id not in self._source_index:
            return False
        if not self.registry:
            return True
        record = self.registry.get(source_id)
        return record is not None and record.reviewState == "approved"

    def get_fact(self, fact_id: str) -> tuple[Guide, str, SafetyFact] | None:
        return self._fact_index.get(fact_id)

    def get_supply(self, supply_id: str) -> tuple[Guide, SupplyItem] | None:
        return self._supply_index.get(supply_id)

    def get_directory(self, location_id: str) -> LocationDirectory:
        loc = location_id if location_id in ALLOWED_LOCATIONS else "IN-GENERAL"
        return self._dir_index.get(loc) or self._dir_index["IN-GENERAL"]

    def resolve_guide(
        self,
        hazard: str,
        location_id: str = "IN-GENERAL",
        requested_lang: str = "en",
    ) -> tuple[Guide, dict[str, Any]]:
        """Resolve the best approved guide with explicit location/language fallback.

        Returns:
            (guide_copy, fallback_metadata)
        """
        norm_hazard = hazard if hazard in ALLOWED_HAZARDS else "flood"
        norm_loc = location_id if location_id in ALLOWED_LOCATIONS else "IN-GENERAL"
        norm_lang = requested_lang if requested_lang in ALLOWED_LANGS else "en"

        location_fallback = False
        lang_fallback = False
        invalid_location = location_id not in ALLOWED_LOCATIONS

        guide = self._guide_index.get((norm_hazard, norm_loc, norm_lang))
        if guide is None and norm_lang != "en":
            guide = self._guide_index.get((norm_hazard, norm_loc, "en"))
            if guide is not None:
                lang_fallback = True
        if guide is None and norm_loc != "IN-GENERAL":
            guide = self._guide_index.get((norm_hazard, "IN-GENERAL", norm_lang))
            if guide is not None:
                location_fallback = True
        if guide is None:
            guide = self._guide_index.get((norm_hazard, "IN-GENERAL", "en"))
            if guide is not None:
                location_fallback = norm_loc != "IN-GENERAL"
                lang_fallback = norm_lang != "en"

        if guide is None:
            raise KeyError(f"No approved guide available for hazard={norm_hazard}")

        from saathi_ai.generation.templates import get_fallback_notice

        notice_parts: list[str] = []
        if guide.notice:
            notice_parts.append(guide.notice)
        if invalid_location:
            notice_parts.append(get_fallback_notice("invalid_location", norm_lang))
        elif location_fallback:
            notice_parts.append(get_fallback_notice("national_fallback", norm_lang))
        if lang_fallback:
            notice_parts.append(get_fallback_notice("english_fallback", norm_lang))

        resolved = guide.model_copy(
            update={
                "locationId": norm_loc,
                "requestedLang": norm_lang,
                "notice": " ".join(p.strip() for p in notice_parts if p.strip()),
            }
        )
        meta = {
            "locationFallback": location_fallback or invalid_location,
            "invalidLocation": invalid_location,
            "langFallback": lang_fallback,
            "sourceGuideLocation": guide.locationId,
            "contentLang": guide.contentLang,
        }
        return resolved, meta

    def list_supplies_for_hazard(
        self,
        hazard: str,
        location_id: str = "IN-GENERAL",
        requested_lang: str = "en",
    ) -> list[SupplyItem]:
        guide, _ = self.resolve_guide(hazard, location_id, requested_lang)
        return list(guide.supplies)

    def build_sources_list(self, source_ids: list[str]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        results: list[dict[str, Any]] = []
        for sid in source_ids:
            if sid in seen:
                continue
            src = self._source_index.get(sid)
            if src is None or not self.is_source_approved(sid):
                continue
            seen.add(sid)
            results.append(src.model_dump())
        return results

    def all_approved_source_ids(self) -> set[str]:
        if not self.registry:
            return set(self._source_index.keys())
        return {
            sid
            for sid, rec in self.registry.items()
            if rec.reviewState == "approved"
        }

    def coverage_summary(self) -> dict[str, Any]:
        hazards_present = sorted({g.hazard for g in self.catalog.guides})
        locations_present = sorted({g.locationId for g in self.catalog.guides})
        directory_locations = sorted({d.locationId for d in self.catalog.directories})
        langs_present = sorted({g.contentLang for g in self.catalog.guides})
        fact_count = sum(len(g.iter_facts()) for g in self.catalog.guides)
        supply_count = sum(len(g.supplies) for g in self.catalog.guides)
        return {
            "revision": self.revision,
            "guideCount": len(self.catalog.guides),
            "factCount": fact_count,
            "supplyCount": supply_count,
            "hazards": hazards_present,
            "guideLocations": locations_present,
            "directoryLocations": directory_locations,
            "approvedContentLanguages": langs_present,
            "approvedSourceCount": len(self.all_approved_source_ids()),
            "registryCount": len(self.registry),
        }


def load_source_registry(path: Path) -> dict[str, SourceRecord]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = raw.get("sources", []) if isinstance(raw, dict) else raw
    records: dict[str, SourceRecord] = {}
    for entry in entries:
        record = SourceRecord.model_validate(entry)
        records[record.sourceId] = record
    return records


def load_catalog(
    catalog_path: Path,
    registry_path: Path | None = None,
) -> CatalogStore:
    if not catalog_path.exists():
        raise FileNotFoundError(f"Release catalog not found: {catalog_path}")
    raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog = Catalog.model_validate(raw)
    registry = load_source_registry(registry_path) if registry_path else {}
    return CatalogStore(catalog=catalog, registry=registry)
