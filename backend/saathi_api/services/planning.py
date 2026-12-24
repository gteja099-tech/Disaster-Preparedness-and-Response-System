"""Deterministic family preparedness planning, drill simulation, and budget math."""

from __future__ import annotations

from typing import Any

from saathi_api.services.catalog import CatalogService
from saathi_api.utils.common import utc_iso


def compute_required_supplies(
    catalog: CatalogService,
    hazard: str,
    household: dict[str, Any],
) -> list[dict[str, Any]]:
    """Deterministic business rules for household emergency supply selection."""
    adults = int(household.get("adults", 1))
    children = int(household.get("children", 0))
    older_adults = int(household.get("olderAdults", 0))
    people = max(1, adults + children + older_adults)

    mobility_support = bool(household.get("mobilitySupport", False))
    medication_reminder = bool(household.get("medicationReminder", False))
    pets = int(household.get("pets", 0))

    base_supplies = catalog.get_supplies_for_hazard(hazard)
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()

    for item in base_supplies:
        item_id = item["itemId"]
        # Conditional items handled deterministically below
        if item_id in {"infant_supplies", "mobility_aid_kit", "medications_7day", "pet_kit"}:
            continue

        needed_units = 1
        if item_id == "water_potable":
            # 3-day reserve, 1 unit per person per day
            needed_units = people * 3
        elif item_id == "dry_rations":
            needed_units = people
        elif item_id == "dust_masks":
            needed_units = people * 2

        seen.add(item_id)
        selected.append(
            {
                "itemId": item_id,
                "label": item["label"],
                "neededUnits": needed_units,
                "unitPricePaise": int(item["unitPricePaise"]),
                "priority": int(item["priority"]),
            }
        )

    all_catalog = {s["itemId"]: s for s in catalog._data.get("suppliesCatalog", [])}
    conditional_rules: list[tuple[bool, str, int]] = [
        (children > 0, "infant_supplies", children),
        (older_adults > 0 or mobility_support, "mobility_aid_kit", max(1, older_adults if mobility_support else 1)),
        (medication_reminder or older_adults > 0, "medications_7day", max(1, older_adults + (1 if medication_reminder else 0))),
        (pets > 0, "pet_kit", pets),
    ]
    for active, item_id, units in conditional_rules:
        if active and item_id in all_catalog and item_id not in seen:
            spec = all_catalog[item_id]
            seen.add(item_id)
            selected.append(
                {
                    "itemId": item_id,
                    "label": spec["label"],
                    "neededUnits": units,
                    "unitPricePaise": int(spec["unitPricePaise"]),
                    "priority": int(spec["priority"]),
                }
            )

    selected.sort(key=lambda x: (x["priority"], x["itemId"]))
    return selected


def build_essential_checklist(
    guide: dict[str, Any],
    household: dict[str, Any],
    supplies: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build deterministic checklist items that AI organization may never remove."""
    items: list[dict[str, Any]] = []
    source_ids = [s["id"] for s in guide.get("sources", []) if "id" in s]
    default_sources = source_ids[:1] if source_ids else []

    for step in guide.get("before", []):
        items.append(
            {
                "id": f"guide-{step['id']}",
                "title": step["text"],
                "category": "preparedness",
                "essential": True,
                "done": False,
                "sourceIds": step.get("sourceIds", default_sources),
            }
        )

    for step in guide.get("evacuation", []):
        items.append(
            {
                "id": f"evac-{step['id']}",
                "title": step["text"],
                "category": "evacuation",
                "essential": True,
                "done": False,
                "sourceIds": step.get("sourceIds", default_sources),
            }
        )

    if int(household.get("children", 0)) > 0:
        items.append(
            {
                "id": "hh-children",
                "title": "Pack child-specific food, diapers, comfort items, and emergency ID tags.",
                "category": "household",
                "essential": True,
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if int(household.get("olderAdults", 0)) > 0:
        items.append(
            {
                "id": "hh-older-adults",
                "title": "Prepare a 7-day medication list, spare eyeglasses, and assisted evacuation plan for older adults.",
                "category": "household",
                "essential": True,
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if bool(household.get("mobilitySupport", False)):
        items.append(
            {
                "id": "hh-mobility",
                "title": "Confirm accessible evacuation route and pack spare mobility aid batteries or tools.",
                "category": "household",
                "essential": True,
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if bool(household.get("medicationReminder", False)):
        items.append(
            {
                "id": "hh-medication",
                "title": "Store a 7-day supply of essential prescriptions and doctor contacts in a waterproof pouch.",
                "category": "household",
                "essential": True,
                "done": False,
                "sourceIds": default_sources,
            }
        )
    if int(household.get("pets", 0)) > 0:
        items.append(
            {
                "id": "hh-pets",
                "title": "Prepare pet carrier, leash, 3-day pet food/water, and vaccination records.",
                "category": "household",
                "essential": True,
                "done": False,
                "sourceIds": default_sources,
            }
        )

    for supply in supplies:
        items.append(
            {
                "id": f"supply-{supply['itemId']}",
                "title": f"Stock {supply['label']} (Qty: {supply['neededUnits']})",
                "category": "supplies",
                "essential": True,
                "done": False,
                "sourceIds": default_sources,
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
    hazard = plan_input.get("hazard", "disaster")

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


def evaluate_drill_from_plan(plan: dict[str, Any], scenario: str) -> dict[str, Any]:
    """Recompute drill gaps and recommendations from the actual owned plan."""
    plan_input = plan.get("input", {})
    contacts = plan_input.get("contacts") or []
    meeting_point = str(plan_input.get("meetingPoint") or "").strip()
    backup_meeting = str(plan_input.get("backupMeetingPoint") or "").strip()
    check_in = str(plan_input.get("checkIn") or "").strip()
    channel = str(plan_input.get("channel") or "sms").strip()

    gaps: list[dict[str, str]] = []
    recommendations: list[str] = []

    if len(contacts) < 2:
        gaps.append(
            {
                "code": "MISSING_BACKUP_CONTACT",
                "severity": "high",
                "detail": "Fewer than two emergency contacts are configured (no out-of-area backup contact).",
            }
        )
        recommendations.append("Add at least one primary and one out-of-area backup emergency contact.")

    if not meeting_point:
        gaps.append(
            {
                "code": "MISSING_MEETING_POINT",
                "severity": "high",
                "detail": "Primary family meeting point is not specified.",
            }
        )
        recommendations.append("Set a nearby safe primary meeting point accessible to all household members.")

    if not backup_meeting:
        gaps.append(
            {
                "code": "MISSING_BACKUP_MEETING_POINT",
                "severity": "medium",
                "detail": "Backup meeting point is missing if the primary location is inaccessible.",
            }
        )
        recommendations.append("Add a secondary/backup meeting point outside your immediate neighborhood.")

    if scenario == "network":
        if not check_in:
            gaps.append(
                {
                    "code": "MISSING_CHECKIN_CADENCE",
                    "severity": "medium",
                    "detail": "No scheduled check-in interval is set for cellular/network outages.",
                }
            )
            recommendations.append("Define a fixed time-based check-in rule and SMS/offline fallback.")
        recommendations.append(
            f"Current channel is '{channel}'. Keep SMS templates and offline meeting times written on paper."
        )
    elif scenario == "contact":
        if not contacts:
            gaps.append(
                {
                    "code": "NO_CONTACTS",
                    "severity": "critical",
                    "detail": "No family or emergency contacts are listed in this plan.",
                }
            )
        recommendations.append("Designate an out-of-city relay contact so family members can report status.")
    elif scenario == "place":
        recommendations.append("Practice reaching both primary and backup meeting points on foot.")

    score = max(0, 100 - (len(gaps) * 25))
    return {
        "scenario": scenario,
        "readinessScore": score,
        "gaps": gaps,
        "recommendations": recommendations,
        "evaluatedAt": utc_iso(),
    }


def calculate_budget_plan(
    required_supplies: list[dict[str, Any]],
    inventory_items: list[dict[str, Any]],
    budget_paise: int,
) -> dict[str, Any]:
    """Compute shortages and purchase plan using integer paise math."""
    inv_map = {str(item["itemId"]): item for item in inventory_items}

    merged: list[dict[str, Any]] = []
    for req in required_supplies:
        item_id = str(req["itemId"])
        inv = inv_map.get(item_id, {})
        owned_units = max(0, int(inv.get("ownedUnits", 0)))
        needed_units = max(0, int(inv.get("neededUnits", req.get("neededUnits", 1))))
        shortage_units = max(0, needed_units - owned_units)
        raw_price = inv.get("unitPricePaise", req.get("unitPricePaise"))
        unit_price = int(raw_price) if raw_price is not None else None
        priority = int(inv.get("priority", req.get("priority", 3)))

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

    # Include custom inventory items that have a shortage
    req_ids = {m["itemId"] for m in merged}
    for item_id, inv in inv_map.items():
        if item_id in req_ids:
            continue
        owned_units = max(0, int(inv.get("ownedUnits", 0)))
        needed_units = max(0, int(inv.get("neededUnits", 0)))
        shortage_units = max(0, needed_units - owned_units)
        raw_price = inv.get("unitPricePaise")
        unit_price = int(raw_price) if raw_price is not None else None
        priority = int(inv.get("priority", 3))
        merged.append(
            {
                "itemId": item_id,
                "label": item_id.replace("_", " ").title(),
                "priority": priority,
                "neededUnits": needed_units,
                "ownedUnits": owned_units,
                "shortageUnits": shortage_units,
                "unitPricePaise": unit_price,
            }
        )

    # Sort deterministically by priority, then stable itemId
    merged.sort(key=lambda x: (x["priority"], x["itemId"]))

    remaining = budget_paise
    allocations: list[dict[str, Any]] = []
    unfunded: list[dict[str, Any]] = []
    missing_prices: list[str] = []

    for row in merged:
        shortage = row["shortageUnits"]
        unit_price = row["unitPricePaise"]
        if shortage == 0:
            allocations.append(
                {
                    **row,
                    "estimatedPurchaseUnits": 0,
                    "estimatedCostPaise": 0,
                }
            )
            continue

        if unit_price is None or unit_price <= 0:
            missing_prices.append(row["itemId"])
            unfunded.append(
                {
                    "itemId": row["itemId"],
                    "shortageUnits": shortage,
                    "reason": "MISSING_PRICE",
                }
            )
            allocations.append(
                {
                    **row,
                    "estimatedPurchaseUnits": 0,
                    "estimatedCostPaise": 0,
                }
            )
            continue

        affordable_units = min(shortage, remaining // unit_price)
        cost_paise = affordable_units * unit_price
        remaining -= cost_paise

        allocations.append(
            {
                **row,
                "estimatedPurchaseUnits": affordable_units,
                "estimatedCostPaise": cost_paise,
            }
        )

        unfunded_units = shortage - affordable_units
        if unfunded_units > 0:
            unfunded.append(
                {
                    "itemId": row["itemId"],
                    "shortageUnits": unfunded_units,
                    "estimatedCostPaise": unfunded_units * unit_price,
                    "reason": "INSUFFICIENT_BUDGET",
                }
            )

    return {
        "budgetPaise": budget_paise,
        "spentPaise": budget_paise - remaining,
        "remainingBudgetPaise": remaining,
        "items": allocations,
        "unfundedRequirements": unfunded,
        "missingPrices": sorted(missing_prices),
        "autoPurchased": False,
    }
