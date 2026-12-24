"""Automated integrity and provenance audit checks for the release catalog."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from saathi_ai.catalog.loader import load_catalog, load_source_registry
from saathi_ai.catalog.models import ALLOWED_APPLIES_TO, ALLOWED_HAZARDS, ALLOWED_LOCATIONS

_SUSPICIOUS_PATTERNS = (
    re.compile(r"\bTODO\b", re.IGNORECASE),
    re.compile(r"\bTBD\b", re.IGNORECASE),
    re.compile(r"\bFIXME\b", re.IGNORECASE),
    re.compile(r"example\.com", re.IGNORECASE),
    re.compile(r"placeholder", re.IGNORECASE),
)

_PHONE_PATTERN = re.compile(r"\b(?:\d{3,4}-\d{6,8}|1800-\d{4}-\d{4}|1\d{2,3}|155333)\b")


def audit_catalog(
    catalog_path: Path,
    registry_path: Path,
    drafts_dir: Path | None = None,
) -> dict[str, Any]:
    """Run strict schema, provenance, coverage, and draft-separation checks."""
    errors: list[str] = []
    warnings: list[str] = []

    if not catalog_path.exists():
        return {
            "passed": False,
            "errors": [f"Missing release catalog: {catalog_path}"],
            "warnings": [],
            "summary": {},
        }

    if not registry_path.exists():
        return {
            "passed": False,
            "errors": [f"Missing source registry: {registry_path}"],
            "warnings": [],
            "summary": {},
        }

    try:
        store = load_catalog(catalog_path, registry_path)
    except Exception as exc:  # noqa: BLE001
        return {
            "passed": False,
            "errors": [f"Schema validation failed: {exc}"],
            "warnings": [],
            "summary": {},
        }

    registry = store.registry
    catalog = store.catalog

    # 1. Verify required hazards exist at national level.
    national_hazards = {
        g.hazard for g in catalog.guides if g.locationId == "IN-GENERAL" and g.contentLang == "en"
    }
    for hazard in ALLOWED_HAZARDS:
        if hazard not in national_hazards:
            errors.append(f"Missing approved national (IN-GENERAL, en) guide for hazard: {hazard}")

    # 2. Verify all required locations have directories.
    dir_locations = {d.locationId for d in catalog.directories}
    for loc in ALLOWED_LOCATIONS:
        if loc not in dir_locations:
            errors.append(f"Missing emergency directory for location: {loc}")

    # 3. Verify every fact, supply, and contact cites approved sources inside the guide/directory and registry.
    seen_fact_ids: set[str] = set()
    for guide in catalog.guides:
        guide_src_ids = {s.id for s in guide.sources}
        prefix = f"[{guide.hazard}/{guide.locationId}/{guide.requestedLang}]"

        if guide.revision != catalog.revision:
            errors.append(f"{prefix} guide revision '{guide.revision}' != catalog revision '{catalog.revision}'")

        for src in guide.sources:
            rec = registry.get(src.id)
            if rec is None:
                errors.append(f"{prefix} source '{src.id}' missing from source registry")
            elif rec.reviewState != "approved":
                errors.append(
                    f"{prefix} source '{src.id}' has non-approved reviewState='{rec.reviewState}'"
                )
            elif rec.url != src.url:
                warnings.append(f"{prefix} source '{src.id}' URL differs from registry")

        for stage, fact in guide.iter_facts():
            if fact.id in seen_fact_ids:
                errors.append(f"{prefix} duplicate fact ID: {fact.id}")
            seen_fact_ids.add(fact.id)
            for sid in fact.sourceIds:
                if sid not in guide_src_ids:
                    errors.append(f"{prefix} fact '{fact.id}' cites '{sid}' not listed in guide.sources")
                elif sid not in registry or registry[sid].reviewState != "approved":
                    errors.append(f"{prefix} fact '{fact.id}' cites unapproved source '{sid}'")
            for pat in _SUSPICIOUS_PATTERNS:
                if pat.search(fact.text):
                    errors.append(f"{prefix} fact '{fact.id}' contains placeholder text matching {pat.pattern}")

        seen_supply_ids: set[str] = set()
        for item in guide.supplies:
            if item.id in seen_supply_ids:
                errors.append(f"{prefix} duplicate supply ID inside guide: {item.id}")
            seen_supply_ids.add(item.id)
            for tag in item.appliesTo:
                if tag not in ALLOWED_APPLIES_TO:
                    errors.append(f"{prefix} supply '{item.id}' has invalid appliesTo tag: {tag}")
            for sid in item.sourceIds:
                if sid not in guide_src_ids:
                    errors.append(f"{prefix} supply '{item.id}' cites '{sid}' not listed in guide.sources")

        if guide.locationId != "IN-GENERAL" and not guide.notice:
            warnings.append(f"{prefix} regional guide has no notice distinguishing national fallback guidance")

    for directory in catalog.directories:
        dir_src_ids = {s.id for s in directory.sources}
        prefix = f"[directory/{directory.locationId}]"
        for src in directory.sources:
            rec = registry.get(src.id)
            if rec is None or rec.reviewState != "approved":
                errors.append(f"{prefix} source '{src.id}' is missing or not approved in registry")
        for contact in directory.contacts:
            if not contact.number and not contact.url:
                errors.append(f"{prefix} contact '{contact.id}' has neither number nor url")
            for sid in contact.sourceIds:
                if sid not in dir_src_ids:
                    errors.append(f"{prefix} contact '{contact.id}' cites '{sid}' not in directory.sources")

    # 4. Verify draft files do not leak into release catalog.
    if drafts_dir and drafts_dir.exists():
        for draft_file in sorted(drafts_dir.glob("*.json")):
            try:
                draft_data = json.loads(draft_file.read_text(encoding="utf-8"))
                draft_state = draft_data.get("reviewState") if isinstance(draft_data, dict) else None
                if draft_state == "approved":
                    warnings.append(
                        f"Draft file '{draft_file.name}' is marked approved; promote to release or re-mark draft_unreviewed"
                    )
                for item in draft_data.get("items", []) if isinstance(draft_data, dict) else []:
                    item_id = item.get("id")
                    if item_id and item_id in seen_fact_ids:
                        errors.append(f"Draft item ID '{item_id}' collides with release fact ID")
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"Could not parse draft file '{draft_file.name}': {exc}")

    # 5. Registry hygiene check.
    for sid, rec in registry.items():
        if rec.reviewState == "approved" and not rec.checkedOn:
            errors.append(f"Approved registry source '{sid}' is missing checkedOn verification date")
        for pat in _SUSPICIOUS_PATTERNS:
            if pat.search(rec.url) or pat.search(rec.title):
                errors.append(f"Registry source '{sid}' contains placeholder content")

    # 6. Flag embedded phone numbers inside guide facts for manual verification awareness.
    embedded_numbers: list[str] = []
    for guide in catalog.guides:
        for _, fact in guide.iter_facts():
            found = _PHONE_PATTERN.findall(fact.text)
            for num in found:
                if num not in {"112", "101", "108", "100", "1070", "1077", "1078", "1902", "155333", "1800-4250-0009"}:
                    warnings.append(
                        f"Unlisted phone-like number '{num}' in fact '{fact.id}' — confirm against official directory"
                    )
                else:
                    embedded_numbers.append(num)

    # Check source registry freshness of unused approved sources.
    used_sources: set[str] = set()
    for guide in catalog.guides:
        used_sources.update(s.id for s in guide.sources)
    for directory in catalog.directories:
        used_sources.update(s.id for s in directory.sources)
    unused_approved = sorted(
        sid for sid, rec in registry.items() if rec.reviewState == "approved" and sid not in used_sources
    )
    if unused_approved:
        warnings.append(f"Unused approved registry sources: {', '.join(unused_approved)}")

    summary = store.coverage_summary()
    summary["uniqueFacts"] = len(seen_fact_ids)
    summary["embeddedVerifiedNumbers"] = sorted(set(embedded_numbers))
    summary["errorCount"] = len(errors)
    summary["warningCount"] = len(warnings)

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": summary,
    }


def load_draft_translations(drafts_path: Path) -> list[dict[str, Any]]:
    """Load unreviewed draft translations (never used in official release answers)."""
    if not drafts_path.exists():
        return []
    data = json.loads(drafts_path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return list(data.get("entries", []))
    return []
