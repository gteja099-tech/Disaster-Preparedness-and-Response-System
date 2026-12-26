"""Deterministic family preparedness planning, drill simulation, and budget math."""

from __future__ import annotations

import re
from typing import Any
import unicodedata

from saathi_api.services.catalog import CatalogService
from saathi_api.utils.common import utc_iso

PRIORITY_INT_TO_STR: dict[int, str] = {
    1: "high",
    2: "medium",
    3: "low",
    4: "low",
    5: "optional",
}

PRIORITY_STR_TO_INT: dict[str, int] = {
    "critical": 1,
    "essential": 1,
    "high": 1,
    "medium": 2,
    "recommended": 2,
    "low": 3,
    "optional": 3,
}

CANONICAL_SCENARIOS: tuple[str, ...] = ("network", "contact", "place")


def priority_to_str(value: int | str | None) -> str:
    if isinstance(value, str):
        low = value.strip().lower()
        if low in PRIORITY_STR_TO_INT:
            return low
        if low.isdigit():
            return PRIORITY_INT_TO_STR.get(int(low), "medium")
        return "medium"
    if isinstance(value, int) and not isinstance(value, bool):
        return PRIORITY_INT_TO_STR.get(value, "medium")
    return "medium"


def priority_to_int(value: int | str | None) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        if value <= 1:
            return 1
        if value == 2:
            return 2
        return 3
    if isinstance(value, str):
        low = value.strip().lower()
        if low in PRIORITY_STR_TO_INT:
            return PRIORITY_STR_TO_INT[low]
        if low.isdigit():
            return priority_to_int(int(low))
    return 2


def compute_required_supplies(
    catalog: CatalogService,
    hazard: str,
    household: dict[str, Any],
    guide: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Deterministic business rules for household emergency supply selection."""
    adults = int(household.get("adults", 1))
    children = int(household.get("children", 0))
    older_adults = int(household.get("olderAdults", 0))
    people = max(1, adults + children + older_adults)

    mobility_support = bool(household.get("mobilitySupport", False))
    medication_reminder = bool(household.get("medicationReminder", False))
    pets = int(household.get("pets", 0))

    # Prefer the exact guide's approved supplies when present (location-specific release catalog).
    base_supplies = list(guide.get("supplies") or []) if guide else []
    if not base_supplies:
        base_supplies = catalog.get_supplies_for_hazard(hazard)

    selected: list[dict[str, Any]] = []
    seen: set[str] = set()

    for item in base_supplies:
        item_id = str(item.get("itemId") or item.get("id") or "")
        if not item_id or item_id in seen:
            continue

        # Handle conditional items explicitly
        applies_to = {str(t) for t in (item.get("appliesTo") or [])}
        is_conditional = item_id in {
            "infant_supplies",
            "mobility_aid_kit",
            "medications_7day",
            "pet_kit",
            "sup-meds",
            "sup-mobility-aid",
            "sup-pet-care",
        }
        if is_conditional:
            if item_id in {"infant_supplies"} and children <= 0:
                continue
            if item_id in {"mobility_aid_kit", "sup-mobility-aid"} and not (mobility_support or older_adults > 0):
                continue
            if item_id in {"medications_7day", "sup-meds"} and not (medication_reminder or older_adults > 0):
                continue
            if item_id in {"pet_kit", "sup-pet-care"} and pets <= 0:
                continue
        elif applies_to and "all" not in applies_to:
            # Keep only if at least one household need matches
            active_tags: set[str] = set()
            if children > 0:
                active_tags.add("child")
            if older_adults > 0:
                active_tags.add("olderAdult")
            if mobility_support:
                active_tags.add("mobility")
            if medication_reminder or older_adults > 0:
                active_tags.add("medication")
            if pets > 0:
                active_tags.add("pet")
            if not (applies_to & active_tags):
                continue

        needed_units = 1
        if item_id in {"water_potable", "sup-water"}:
            needed_units = people * 3
        elif item_id in {"dry_rations", "sup-dry-food"}:
            needed_units = people
        elif item_id in {"dust_masks"}:
            needed_units = people * 2
        elif item_id in {"infant_supplies"}:
            needed_units = max(1, children)
        elif item_id in {"pet_kit", "sup-pet-care"}:
            needed_units = max(1, pets)
        elif item_id in {"medications_7day", "sup-meds"}:
            needed_units = max(1, older_adults + (1 if medication_reminder else 0))

        raw_price = item.get("unitPricePaise")
        unit_price: int | None = int(raw_price) if isinstance(raw_price, int) and not isinstance(raw_price, bool) else None
        priority = priority_to_int(item.get("priority", 2))

        seen.add(item_id)
        selected.append(
            {
                "itemId": item_id,
                "label": str(item.get("label") or item_id),
                "note": str(item.get("note") or ""),
                "neededUnits": needed_units,
                "unitPricePaise": unit_price,
                "priority": priority,
                "sourceIds": [str(s) for s in (item.get("sourceIds") or []) if str(s)],
            }
        )

    # For legacy catalogs where conditional items aren't inside base_supplies
    all_catalog = {str(s.get("itemId") or s.get("id")): s for s in catalog._data.get("suppliesCatalog", [])}
    legacy_conditionals: list[tuple[bool, str, int]] = [
        (children > 0, "infant_supplies", children),
        (older_adults > 0 or mobility_support, "mobility_aid_kit", max(1, older_adults if mobility_support else 1)),
        (medication_reminder or older_adults > 0, "medications_7day", max(1, older_adults + (1 if medication_reminder else 0))),
        (pets > 0, "pet_kit", pets),
    ]
    for active, item_id, units in legacy_conditionals:
        if active and item_id in all_catalog and item_id not in seen:
            spec = all_catalog[item_id]
            raw_p = spec.get("unitPricePaise")
            seen.add(item_id)
            selected.append(
                {
                    "itemId": item_id,
                    "label": str(spec.get("label") or item_id),
                    "note": str(spec.get("note") or ""),
                    "neededUnits": units,
                    "unitPricePaise": int(raw_p) if isinstance(raw_p, int) and not isinstance(raw_p, bool) else None,
                    "priority": priority_to_int(spec.get("priority", 2)),
                    "sourceIds": [str(s) for s in (spec.get("sourceIds") or []) if str(s)],
                }
            )

    selected.sort(key=lambda x: (x["priority"], x["itemId"]))
    return selected


def build_essential_checklist(
    guide: dict[str, Any],
    household: dict[str, Any],
    supplies: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build deterministic checklist items conforming to both saathi_db and frontend schemas."""
    items: list[dict[str, Any]] = []
    source_ids = [str(s["id"]) for s in guide.get("sources", []) if isinstance(s, dict) and s.get("id")]
    default_sources = source_ids[:1] if source_ids else []

    for step in guide.get("before", []):
        if not isinstance(step, dict):
            continue
        text = str(step.get("text") or "").strip()
        if not text:
            continue
        items.append(
            {
                "id": f"guide-{step['id']}",
                "label": text,
                "note": "Before the disaster",
                "category": "task",
                "done": False,
                "sourceIds": [str(s) for s in (step.get("sourceIds") or default_sources) if str(s)],
            }
        )

    for step in guide.get("evacuation", []):
        if not isinstance(step, dict):
            continue
        text = str(step.get("text") or "").strip()
        if not text:
            continue
        items.append(
            {
                "id": f"evac-{step['id']}",
                "label": text,
                "note": "Evacuation readiness",
                "category": "task",
                "done": False,
                "sourceIds": [str(s) for s in (step.get("sourceIds") or default_sources) if str(s)],
            }
        )

    if int(household.get("children", 0)) > 0:
        items.append(
            {
                "id": "hh-children",
                "label": "Pack child-specific food, diapers, comfort items, and emergency ID tags.",
                "note": f"Household includes {int(household['children'])} child(ren).",
                "category": "task",
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if int(household.get("olderAdults", 0)) > 0:
        items.append(
            {
                "id": "hh-older-adults",
                "label": "Prepare a 7-day medication list, spare eyeglasses, and assisted evacuation plan for older adults.",
                "note": f"Household includes {int(household['olderAdults'])} older adult(s).",
                "category": "task",
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if bool(household.get("mobilitySupport", False)):
        items.append(
            {
                "id": "hh-mobility",
                "label": "Confirm accessible evacuation route and pack spare mobility aid batteries or tools.",
                "note": "Mobility support flagged.",
                "category": "task",
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if bool(household.get("medicationReminder", False)):
        items.append(
            {
                "id": "hh-medication",
                "label": "Store a 7-day supply of essential prescriptions and doctor contacts in a waterproof pouch.",
                "note": "Medication reminder flagged.",
                "category": "task",
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if int(household.get("pets", 0)) > 0:
        items.append(
            {
                "id": "hh-pets",
                "label": "Prepare pet carrier, leash, 3-day pet food/water, and vaccination records.",
                "note": f"Household includes {int(household['pets'])} pet(s).",
                "category": "task",
                "done": False,
                "sourceIds": default_sources,
            }
        )

    for supply in supplies:
        item_id = str(supply["itemId"])
        qty = int(supply.get("neededUnits", 1))
        note = str(supply.get("note") or f"Suggested quantity: {qty}").strip()
        if f"Qty" not in note and qty > 1:
            note = f"{note} (Qty: {qty})"
        items.append(
            {
                "id": item_id,
                "label": f"{supply['label']} (Qty: {qty})",
                "note": note,
                "category": "supply",
                "done": False,
                "sourceIds": [str(s) for s in (supply.get("sourceIds") or default_sources) if str(s)],
            }
        )

    return items


def build_communication_and_messages(plan_input: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Generate family communication arrangement and editable emergency templates."""
    meeting_point = plan_input.get("meetingPoint") or "Not yet set"
    backup_meeting = plan_input.get("backupMeetingPoint") or "Not yet set"
    check_in = plan_input.get("checkIn") or "Every 4 hours during an active alert"
    channel = plan_input.get("channel") or "sms"
    contacts = plan_input.get("contacts") or []
    hazard = str(plan_input.get("hazard", "disaster")).replace("_", " ")

    communication = {
        "primaryChannel": channel,
        "meetingPoint": meeting_point,
        "backupMeetingPoint": backup_meeting,
        "checkInSchedule": check_in,
        "contactCount": len(contacts),
        "contacts": contacts,
    }

    messages = [
        {
            "id": "msg-safe",
            "label": "Safe Check-In",
            "channel": channel,
            "body": (
                f"SAATHI CHECK-IN ({hazard.upper()}): We are safe. "
                f"Heading to/at meeting point: {meeting_point}. Next check-in: {check_in}."
            ),
            "editable": True,
        },
        {
            "id": "msg-evacuate",
            "label": "Evacuation Alert",
            "channel": channel,
            "body": (
                f"SAATHI EVACUATION ({hazard.upper()}): Moving to backup meeting point: "
                f"{backup_meeting}. Please reply when you receive this."
            ),
            "editable": True,
        },
    ]
    return communication, messages


def recount_checklist(checklist: list[dict[str, Any]]) -> tuple[int, int]:
    """Count unique completed and total checklist items without duplicate counting."""
    seen_ids: set[str] = set()
    done_count = 0
    total_count = 0
    for item in checklist:
        item_id = str(item.get("id", ""))
        if not item_id or item_id in seen_ids:
            continue
        seen_ids.add(item_id)
        total_count += 1
        if item.get("done") is True:
            done_count += 1
    return done_count, total_count


def _norm_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value).strip()).lower()


def _norm_phone(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    digits = re.sub(r"\D+", "", unicodedata.normalize("NFKC", value))
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]
    return digits


def evaluate_drill_from_plan(
    plan: dict[str, Any],
    scenarios: list[str] | str,
    offline_agreed: bool = False,
) -> dict[str, Any]:
    """Deterministically evaluate family drill checks matching frontend engine.ts codes."""
    if isinstance(scenarios, str):
        selected = [scenarios] if scenarios in CANONICAL_SCENARIOS else ["network"]
    else:
        chosen = {str(s) for s in scenarios}
        selected = [s for s in CANONICAL_SCENARIOS if s in chosen] or ["network"]

    plan_input = plan.get("input", {})
    contacts = list(plan_input.get("contacts") or [])
    meeting_point = str(plan_input.get("meetingPoint") or "")
    backup_meeting = str(plan_input.get("backupMeetingPoint") or "")

    checks: list[dict[str, Any]] = []
    gaps: list[dict[str, str]] = []
    recommendations: list[str] = []

    for key in selected:
        if key == "network":
            code = "offline_confirmed" if offline_agreed else "offline_unconfirmed"
            recorded = bool(offline_agreed)
            checks.append({"key": "network", "code": code, "recorded": recorded})
            if not recorded:
                gaps.append(
                    {
                        "code": "offline_unconfirmed",
                        "key": "network",
                        "severity": "medium",
                        "detail": "Offline check-in agreement was not confirmed for cellular/network outages.",
                    }
                )
                recommendations.append("Agree on a fixed offline check-in time and location with your household.")
        elif key == "contact":
            primaries = [c for c in contacts if c.get("isPrimary") and _norm_text(c.get("name"))]
            if len(primaries) != 1 or not _norm_phone(primaries[0].get("phone")):
                code = "primary_missing"
                recorded = False
                gaps.append(
                    {
                        "code": "primary_missing",
                        "key": "contact",
                        "severity": "high",
                        "detail": "Single named primary contact with phone number is missing.",
                    }
                )
                recommendations.append("Add exactly one primary emergency contact with a valid phone number.")
            else:
                p_name = _norm_text(primaries[0].get("name"))
                p_phone = _norm_phone(primaries[0].get("phone"))
                has_backup = any(
                    not c.get("isPrimary")
                    and _norm_text(c.get("name"))
                    and _norm_phone(c.get("phone"))
                    and _norm_text(c.get("name")) != p_name
                    and _norm_phone(c.get("phone")) != p_phone
                    for c in contacts
                )
                if has_backup:
                    code = "backup_recorded"
                    recorded = True
                else:
                    code = "backup_missing"
                    recorded = False
                    gaps.append(
                        {
                            "code": "backup_missing",
                            "key": "contact",
                            "severity": "high",
                            "detail": "Distinct backup emergency contact with a separate phone number is missing.",
                        }
                    )
                    recommendations.append("Add a distinct out-of-area backup contact with a separate phone number.")
            checks.append({"key": "contact", "code": code, "recorded": recorded})
        elif key == "place":
            p_place = _norm_text(meeting_point)
            b_place = _norm_text(backup_meeting)
            if not p_place:
                code = "place_missing"
                recorded = False
                gaps.append(
                    {
                        "code": "place_missing",
                        "key": "place",
                        "severity": "high",
                        "detail": "Primary family meeting point is not specified.",
                    }
                )
                recommendations.append("Set a nearby safe primary meeting point accessible to everyone.")
            elif not b_place:
                code = "alternate_missing"
                recorded = False
                gaps.append(
                    {
                        "code": "alternate_missing",
                        "key": "place",
                        "severity": "medium",
                        "detail": "Backup meeting point is missing if the primary site is unreachable.",
                    }
                )
                recommendations.append("Record a distinct alternate meeting point outside your immediate street.")
            elif b_place == p_place:
                code = "alternate_repeated"
                recorded = False
                gaps.append(
                    {
                        "code": "alternate_repeated",
                        "key": "place",
                        "severity": "medium",
                        "detail": "Backup meeting point matches the primary meeting point.",
                    }
                )
                recommendations.append("Choose a backup meeting point distinct from the primary location.")
            else:
                code = "alternate_recorded"
                recorded = True
            checks.append({"key": "place", "code": code, "recorded": recorded})

    total = len(checks)
    gap_count = len(gaps)
    score = int(round(((total - gap_count) / total) * 100)) if total else 0
    return {
        "scenario": selected[0],
        "scenarios": selected,
        "checks": checks,
        "gaps": gaps,
        "gapCount": gap_count,
        "total": total,
        "readinessScore": score,
        "recommendations": recommendations,
        "createdAt": utc_iso(),
        "evaluatedAt": utc_iso(),
    }


def calculate_budget_plan(
    required_supplies: list[dict[str, Any]],
    inventory_items: list[dict[str, Any]],
    budget_paise: int,
) -> dict[str, Any]:
    """Compute shortages and purchase plan using strict integer paise arithmetic."""
    inv_map = {str(item["itemId"]): item for item in inventory_items}
    unconfigured_ids: list[str] = []

    merged: list[dict[str, Any]] = []
    for req in required_supplies:
        item_id = str(req["itemId"])
        inv = inv_map.get(item_id)
        if inv is None:
            unconfigured_ids.append(item_id)
            inv = {}
        owned_units = max(0, int(inv.get("ownedUnits", 0)))
        needed_units = max(0, int(inv.get("neededUnits", req.get("neededUnits", 1))))
        shortage_units = max(0, needed_units - owned_units)
        raw_price = inv["unitPricePaise"] if "unitPricePaise" in inv else req.get("unitPricePaise")
        unit_price = int(raw_price) if isinstance(raw_price, int) and not isinstance(raw_price, bool) else None
        priority = priority_to_int(inv.get("priority", req.get("priority", 2)))

        merged.append(
            {
                "itemId": item_id,
                "label": req.get("label", item_id),
                "priority": priority,
                "neededUnits": needed_units,
                "ownedUnits": owned_units,
                "shortageUnits": shortage_units,
                "unitPricePaise": unit_price,
            }
        )

    # Include custom inventory items that aren't in required_supplies
    req_ids = {m["itemId"] for m in merged}
    for item_id, inv in inv_map.items():
        if item_id in req_ids:
            continue
        owned_units = max(0, int(inv.get("ownedUnits", 0)))
        needed_units = max(0, int(inv.get("neededUnits", 0)))
        shortage_units = max(0, needed_units - owned_units)
        raw_price = inv.get("unitPricePaise")
        unit_price = int(raw_price) if isinstance(raw_price, int) and not isinstance(raw_price, bool) else None
        priority = priority_to_int(inv.get("priority", 2))
        merged.append(
            {
                "itemId": item_id,
                "label": item_id.replace("_", " ").replace("-", " ").title(),
                "priority": priority,
                "neededUnits": needed_units,
                "ownedUnits": owned_units,
                "shortageUnits": shortage_units,
                "unitPricePaise": unit_price,
            }
        )

    merged.sort(key=lambda x: (x["priority"], x["itemId"]))

    remaining = budget_paise
    allocations: list[dict[str, Any]] = []
    lines: list[dict[str, Any]] = []
    unfunded: list[dict[str, Any]] = []
    missing_prices: list[str] = []

    for row in merged:
        shortage = row["shortageUnits"]
        unit_price = row["unitPricePaise"]
        if shortage == 0:
            allocations.append({**row, "estimatedPurchaseUnits": 0, "estimatedCostPaise": 0})
            lines.append(
                {
                    "itemId": row["itemId"],
                    "shortfall": 0,
                    "buyUnits": 0,
                    "costPaise": 0,
                    "unfundedUnits": 0,
                    "reason": "covered",
                }
            )
            continue

        # Unknown price (None) is strictly distinct from explicit 0 paise!
        if unit_price is None:
            missing_prices.append(row["itemId"])
            unfunded.append({"itemId": row["itemId"], "shortageUnits": shortage, "reason": "MISSING_PRICE"})
            allocations.append({**row, "estimatedPurchaseUnits": 0, "estimatedCostPaise": 0})
            lines.append(
                {
                    "itemId": row["itemId"],
                    "shortfall": shortage,
                    "buyUnits": 0,
                    "costPaise": 0,
                    "unfundedUnits": shortage,
                    "reason": "missing_price",
                }
            )
            continue

        if unit_price == 0:
            affordable_units = shortage
            cost_paise = 0
        else:
            affordable_units = min(shortage, remaining // unit_price)
            cost_paise = affordable_units * unit_price
            remaining -= cost_paise

        unfunded_units = shortage - affordable_units
        if unfunded_units == 0:
            reason = "funded"
        elif affordable_units > 0:
            reason = "partial"
        else:
            reason = "over_budget"

        allocations.append(
            {
                **row,
                "estimatedPurchaseUnits": affordable_units,
                "estimatedCostPaise": cost_paise,
            }
        )
        lines.append(
            {
                "itemId": row["itemId"],
                "shortfall": shortage,
                "buyUnits": affordable_units,
                "costPaise": cost_paise,
                "unfundedUnits": unfunded_units,
                "reason": reason,
            }
        )
        if unfunded_units > 0:
            unfunded.append(
                {
                    "itemId": row["itemId"],
                    "shortageUnits": unfunded_units,
                    "estimatedCostPaise": unfunded_units * unit_price,
                    "reason": "INSUFFICIENT_BUDGET",
                }
            )

    spent = budget_paise - remaining
    return {
        "budgetPaise": budget_paise,
        "spentPaise": spent,
        "remainingPaise": remaining,
        "remainingBudgetPaise": remaining,
        "lines": lines,
        "unconfiguredItemIds": sorted(unconfigured_ids),
        "items": allocations,
        "unfundedRequirements": unfunded,
        "missingPrices": sorted(missing_prices),
        "autoPurchased": False,
    }
