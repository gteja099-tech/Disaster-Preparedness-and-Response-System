"""Validation, normalization, serialization, and MongoDB $jsonSchema definitions."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Final

from .exceptions import INVALID, StoreError

# ---------------------------------------------------------------------------
# Limits & constants
# ---------------------------------------------------------------------------

MAX_INVENTORY_ITEMS: Final[int] = 200
MAX_DRILL_RUNS: Final[int] = 50
MAX_CHECKLIST_ITEMS: Final[int] = 500
MAX_CONTACTS: Final[int] = 25
MAX_MESSAGES: Final[int] = 500
MAX_STRING_LEN: Final[int] = 4000
MAX_EMAIL_LEN: Final[int] = 254
MAX_ID_LEN: Final[int] = 128

ALLOWED_PRIORITIES: Final[frozenset[str]] = frozenset(
    {"critical", "high", "medium", "low", "essential", "recommended", "optional"}
)

_EMAIL_RE: Final[re.Pattern[str]] = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)
_ISO_DATE_RE: Final[re.Pattern[str]] = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Normalized lowercase keys that must never be persisted in MongoDB.
_FORBIDDEN_KEYS_LOWER: Final[frozenset[str]] = frozenset(
    {
        "password",
        "plaintextpassword",
        "rawpassword",
        "apikey",
        "api_key",
        "groqapikey",
        "groq_api_key",
        "langfusesecretkey",
        "rawupload",
        "rawdocument",
        "uploadedfile",
        "photograph",
        "photo",
        "imagebytes",
        "voicerecording",
        "audiobytes",
        "qrcontent",
        "qrcard",
        "qrcardcontent",
        "rawprompt",
        "privateprompt",
        "systemprompt",
    }
)


# ---------------------------------------------------------------------------
# Identifiers & UTC timestamps
# ---------------------------------------------------------------------------


def new_id() -> str:
    """Generate a new application document identifier (string UUIDv4)."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return current UTC datetime truncated to millisecond precision (BSON parity)."""
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=(now.microsecond // 1000) * 1000)


def parse_utc_datetime(value: Any, field_name: str) -> datetime:
    """Parse a datetime or ISO-8601 string into a UTC millisecond-precision datetime."""
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
        return dt.replace(microsecond=(dt.microsecond // 1000) * 1000)
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            raise StoreError(INVALID, f"{field_name} must be a valid ISO-8601 timestamp.")
        if raw.endswith("Z"):
            raw = f"{raw[:-1]}+00:00"
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise StoreError(INVALID, f"{field_name} must be a valid ISO-8601 timestamp.") from exc
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
        return dt.replace(microsecond=(dt.microsecond // 1000) * 1000)
    raise StoreError(INVALID, f"{field_name} must be a datetime or ISO-8601 string.")


def to_iso_utc(value: datetime) -> str:
    """Format a datetime as an ISO-8601 UTC string ending in ``Z``."""
    dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def serialize_doc(value: Any) -> Any:
    """Recursively convert MongoDB document values into JSON-compatible Python types."""
    if isinstance(value, datetime):
        return to_iso_utc(value)
    if isinstance(value, dict):
        return {str(k): serialize_doc(v) for k, v in value.items()}
    if isinstance(value, list):
        return [serialize_doc(item) for item in value]
    if isinstance(value, tuple):
        return [serialize_doc(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


# ---------------------------------------------------------------------------
# Primitive validators & forbidden-content guard
# ---------------------------------------------------------------------------


def reject_forbidden_keys(value: Any, *, path: str = "payload", _depth: int = 0) -> None:
    """Recursively reject keys associated with prohibited private/binary/secret data."""
    if _depth > 10:
        raise StoreError(INVALID, f"{path} exceeds maximum nesting depth.")
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise StoreError(INVALID, f"Binary data is not allowed at {path}.")
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise StoreError(INVALID, f"All object keys must be strings at {path}.")
            if key.strip().lower() in _FORBIDDEN_KEYS_LOWER:
                raise StoreError(
                    INVALID,
                    f"Field {key!r} is prohibited from database storage.",
                )
            reject_forbidden_keys(child, path=f"{path}.{key}", _depth=_depth + 1)
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            reject_forbidden_keys(item, path=f"{path}[{idx}]", _depth=_depth + 1)


def require_non_empty_str(
    value: Any,
    field_name: str,
    *,
    max_len: int = MAX_STRING_LEN,
    strip: bool = True,
) -> str:
    if not isinstance(value, str):
        raise StoreError(INVALID, f"{field_name} must be a string.")
    result = value.strip() if strip else value
    if not result:
        raise StoreError(INVALID, f"{field_name} must not be empty.")
    if len(result) > max_len:
        raise StoreError(INVALID, f"{field_name} exceeds maximum length of {max_len}.")
    return result


def optional_str(
    value: Any,
    field_name: str,
    *,
    max_len: int = MAX_STRING_LEN,
    default: str = "",
) -> str:
    if value is None:
        return default
    if not isinstance(value, str):
        raise StoreError(INVALID, f"{field_name} must be a string.")
    result = value.strip()
    if len(result) > max_len:
        raise StoreError(INVALID, f"{field_name} exceeds maximum length of {max_len}.")
    return result


def require_strict_int(
    value: Any,
    field_name: str,
    *,
    min_value: int = 0,
    max_value: int | None = None,
) -> int:
    """Validate strict integer values, rejecting booleans and floats."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise StoreError(INVALID, f"{field_name} must be an integer.")
    if value < min_value:
        raise StoreError(INVALID, f"{field_name} must be >= {min_value}.")
    if max_value is not None and value > max_value:
        raise StoreError(INVALID, f"{field_name} must be <= {max_value}.")
    return value


def require_strict_bool(value: Any, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise StoreError(INVALID, f"{field_name} must be a boolean.")
    return value


def normalize_email(email: Any) -> tuple[str, str]:
    """Validate email and return ``(trimmed_email, normalized_lowercase_email)``."""
    cleaned = require_non_empty_str(email, "email", max_len=MAX_EMAIL_LEN)
    if not _EMAIL_RE.match(cleaned):
        raise StoreError(INVALID, "email must be a valid email address.")
    return cleaned, cleaned.lower()


def validate_expiry_date(value: Any) -> str | None:
    """Validate optional inventory expiry date as ISO ``YYYY-MM-DD`` or ``None``."""
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise StoreError(INVALID, "expiryDate must be an ISO date string (YYYY-MM-DD) or null.")
    cleaned = value.strip()
    if not _ISO_DATE_RE.match(cleaned):
        raise StoreError(INVALID, "expiryDate must use YYYY-MM-DD format.")
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise StoreError(INVALID, "expiryDate is not a valid calendar date.") from exc
    return cleaned


# ---------------------------------------------------------------------------
# Entity validators
# ---------------------------------------------------------------------------


def validate_user_input(email: Any, password_hash: Any) -> tuple[str, str, str]:
    """Validate user registration parameters."""
    cleaned_email, email_normalized = normalize_email(email)
    pw_hash = require_non_empty_str(password_hash, "passwordHash", max_len=1024)
    return cleaned_email, email_normalized, pw_hash


def validate_session_payload(token_hash: Any, session: Any) -> dict[str, Any]:
    """Validate and build a session document ready for MongoDB insertion."""
    digest = require_non_empty_str(token_hash, "tokenHash", max_len=256)
    if not isinstance(session, dict):
        raise StoreError(INVALID, "session must be a dictionary.")
    reject_forbidden_keys(session, path="session")

    user_id = require_non_empty_str(session.get("userId"), "session.userId", max_len=MAX_ID_LEN)
    csrf_hash = require_non_empty_str(session.get("csrfHash"), "session.csrfHash", max_len=256)
    created_at = (
        parse_utc_datetime(session["createdAt"], "session.createdAt")
        if session.get("createdAt") is not None
        else utc_now()
    )
    if "expiresAt" not in session or session["expiresAt"] is None:
        raise StoreError(INVALID, "session.expiresAt is required.")
    expires_at = parse_utc_datetime(session["expiresAt"], "session.expiresAt")

    return {
        "_id": digest,
        "userId": user_id,
        "csrfHash": csrf_hash,
        "createdAt": created_at,
        "expiresAt": expires_at,
    }


def validate_household(household: Any) -> dict[str, Any]:
    if household is None:
        household = {}
    if not isinstance(household, dict):
        raise StoreError(INVALID, "input.household must be an object.")
    reject_forbidden_keys(household, path="input.household")

    return {
        "adults": require_strict_int(household.get("adults", 1), "input.household.adults", min_value=0, max_value=100),
        "children": require_strict_int(household.get("children", 0), "input.household.children", min_value=0, max_value=100),
        "olderAdults": require_strict_int(household.get("olderAdults", 0), "input.household.olderAdults", min_value=0, max_value=100),
        "mobilitySupport": require_strict_bool(household.get("mobilitySupport", False), "input.household.mobilitySupport"),
        "medicationReminder": require_strict_bool(household.get("medicationReminder", False), "input.household.medicationReminder"),
        "pets": require_strict_int(household.get("pets", 0), "input.household.pets", min_value=0, max_value=100),
    }


def validate_contact(contact: Any, index: int = 0) -> dict[str, Any]:
    if not isinstance(contact, dict):
        raise StoreError(INVALID, f"input.contacts[{index}] must be an object.")
    reject_forbidden_keys(contact, path=f"input.contacts[{index}]")

    return {
        "name": require_non_empty_str(contact.get("name"), f"input.contacts[{index}].name", max_len=160),
        "role": optional_str(contact.get("role"), f"input.contacts[{index}].role", max_len=120),
        "phone": require_non_empty_str(contact.get("phone"), f"input.contacts[{index}].phone", max_len=40),
        "isPrimary": require_strict_bool(contact.get("isPrimary", False), f"input.contacts[{index}].isPrimary"),
    }


def validate_plan_input(plan_input: Any) -> dict[str, Any]:
    if not isinstance(plan_input, dict):
        raise StoreError(INVALID, "plan.input must be an object.")
    reject_forbidden_keys(plan_input, path="plan.input")

    contacts_raw = plan_input.get("contacts", [])
    if not isinstance(contacts_raw, list):
        raise StoreError(INVALID, "input.contacts must be a list.")
    if len(contacts_raw) > MAX_CONTACTS:
        raise StoreError(INVALID, f"input.contacts cannot exceed {MAX_CONTACTS} entries.")
    contacts = [validate_contact(c, idx) for idx, c in enumerate(contacts_raw)]

    return {
        "title": require_non_empty_str(plan_input.get("title"), "input.title", max_len=200),
        "hazard": require_non_empty_str(plan_input.get("hazard"), "input.hazard", max_len=100),
        "locationId": require_non_empty_str(plan_input.get("locationId"), "input.locationId", max_len=128),
        "lang": optional_str(plan_input.get("lang"), "input.lang", max_len=16, default="en") or "en",
        "household": validate_household(plan_input.get("household")),
        "contacts": contacts,
        "meetingPoint": optional_str(plan_input.get("meetingPoint"), "input.meetingPoint", max_len=500),
        "backupMeetingPoint": optional_str(plan_input.get("backupMeetingPoint"), "input.backupMeetingPoint", max_len=500),
        "checkIn": optional_str(plan_input.get("checkIn"), "input.checkIn", max_len=200),
        "channel": optional_str(plan_input.get("channel"), "input.channel", max_len=64),
    }


def validate_checklist_item(item: Any, index: int = 0) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise StoreError(INVALID, f"checklist[{index}] must be an object.")
    reject_forbidden_keys(item, path=f"checklist[{index}]")

    item_id = require_non_empty_str(item.get("id"), f"checklist[{index}].id", max_len=MAX_ID_LEN)
    label = require_non_empty_str(item.get("label"), f"checklist[{index}].label", max_len=500)
    note = optional_str(item.get("note"), f"checklist[{index}].note", max_len=1000)
    category = optional_str(item.get("category"), f"checklist[{index}].category", max_len=100, default="general") or "general"
    done = require_strict_bool(item.get("done", False), f"checklist[{index}].done")

    source_ids_raw = item.get("sourceIds", [])
    if not isinstance(source_ids_raw, list):
        raise StoreError(INVALID, f"checklist[{index}].sourceIds must be a list.")
    source_ids = [
        require_non_empty_str(sid, f"checklist[{index}].sourceIds[]", max_len=MAX_ID_LEN)
        for sid in source_ids_raw
    ]

    return {
        "id": item_id,
        "label": label,
        "note": note,
        "category": category,
        "done": done,
        "sourceIds": source_ids,
    }


def validate_checklist(checklist: Any) -> list[dict[str, Any]]:
    if checklist is None:
        return []
    if not isinstance(checklist, list):
        raise StoreError(INVALID, "plan.checklist must be a list.")
    if len(checklist) > MAX_CHECKLIST_ITEMS:
        raise StoreError(INVALID, f"plan.checklist cannot exceed {MAX_CHECKLIST_ITEMS} items.")
    items = [validate_checklist_item(item, idx) for idx, item in enumerate(checklist)]
    seen: set[str] = set()
    for item in items:
        if item["id"] in seen:
            raise StoreError(INVALID, f"Duplicate checklist item id: {item['id']!r}.")
        seen.add(item["id"])
    return items


def compute_checklist_counts(checklist: list[dict[str, Any]]) -> tuple[int, int]:
    """Return ``(done_count, total_count)`` calculated from checklist items."""
    total = len(checklist)
    done = sum(1 for item in checklist if item.get("done") is True)
    return done, total


def validate_inventory_item(
    item_id: Any,
    payload: Any,
    *,
    version: int,
) -> dict[str, Any]:
    cleaned_id = require_non_empty_str(item_id, "inventory.itemId", max_len=MAX_ID_LEN)
    if not isinstance(payload, dict):
        raise StoreError(INVALID, "inventory payload must be an object.")
    reject_forbidden_keys(payload, path="inventory")

    owned = require_strict_int(payload.get("ownedUnits", 0), "inventory.ownedUnits", min_value=0, max_value=1_000_000)
    needed = require_strict_int(payload.get("neededUnits", 0), "inventory.neededUnits", min_value=0, max_value=1_000_000)
    raw_unit_price = payload.get("unitPricePaise", None)
    unit_price: int | None
    if raw_unit_price is None:
        unit_price = None
    else:
        unit_price = require_strict_int(
            raw_unit_price,
            "inventory.unitPricePaise",
            min_value=0,
            max_value=1_000_000_000,
        )
    priority_raw = require_non_empty_str(
        payload.get("priority", "medium"),
        "inventory.priority",
        max_len=32,
    ).lower()
    if priority_raw not in ALLOWED_PRIORITIES:
        allowed = ", ".join(sorted(ALLOWED_PRIORITIES))
        raise StoreError(INVALID, f"inventory.priority must be one of: {allowed}.")
    expiry_date = validate_expiry_date(payload.get("expiryDate"))

    return {
        "itemId": cleaned_id,
        "version": require_strict_int(version, "inventory.version", min_value=1),
        "ownedUnits": owned,
        "neededUnits": needed,
        "unitPricePaise": unit_price,
        "priority": priority_raw,
        "expiryDate": expiry_date,
    }


def validate_inventory_list(inventory: Any) -> list[dict[str, Any]]:
    if inventory is None:
        return []
    if not isinstance(inventory, list):
        raise StoreError(INVALID, "plan.inventory must be a list.")
    if len(inventory) > MAX_INVENTORY_ITEMS:
        raise StoreError(INVALID, f"plan.inventory cannot exceed {MAX_INVENTORY_ITEMS} items.")
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for idx, entry in enumerate(inventory):
        if not isinstance(entry, dict):
            raise StoreError(INVALID, f"inventory[{idx}] must be an object.")
        item_id = entry.get("itemId")
        ver = entry.get("version", 1)
        doc = validate_inventory_item(item_id, entry, version=ver)
        if doc["itemId"] in seen:
            raise StoreError(INVALID, f"Duplicate inventory itemId: {doc['itemId']!r}.")
        seen.add(doc["itemId"])
        result.append(doc)
    return result


def validate_drill_run(run: Any, *, plan_version: int) -> dict[str, Any]:
    if not isinstance(run, dict):
        raise StoreError(INVALID, "drill run must be an object.")
    reject_forbidden_keys(run, path="drillRun")

    drill_id = (
        require_non_empty_str(run["id"], "drillRun.id", max_len=MAX_ID_LEN)
        if run.get("id") is not None
        else new_id()
    )
    created_at = (
        parse_utc_datetime(run["createdAt"], "drillRun.createdAt")
        if run.get("createdAt") is not None
        else utc_now()
    )
    scenarios = run.get("scenarios", [])
    if not isinstance(scenarios, list):
        raise StoreError(INVALID, "drillRun.scenarios must be a list.")
    checks = run.get("checks", [])
    if not isinstance(checks, (list, dict)):
        raise StoreError(INVALID, "drillRun.checks must be a list or object.")
    gaps = run.get("gaps", [])
    if not isinstance(gaps, list):
        raise StoreError(INVALID, "drillRun.gaps must be a list.")

    total_raw = run.get("total", len(scenarios))
    total = require_strict_int(total_raw, "drillRun.total", min_value=0, max_value=10_000)

    return {
        "id": drill_id,
        "planVersion": require_strict_int(plan_version, "drillRun.planVersion", min_value=1),
        "createdAt": created_at,
        "scenarios": scenarios,
        "checks": checks,
        "gaps": gaps,
        "total": total,
    }


def validate_drill_list(drills: Any, *, default_plan_version: int = 1) -> list[dict[str, Any]]:
    if drills is None:
        return []
    if not isinstance(drills, list):
        raise StoreError(INVALID, "plan.drillRuns must be a list.")
    validated = [
        validate_drill_run(
            entry,
            plan_version=entry.get("planVersion", default_plan_version)
            if isinstance(entry, dict)
            else default_plan_version,
        )
        for entry in drills
    ]
    # Keep newest first, capped at MAX_DRILL_RUNS (50).
    validated.sort(key=lambda d: d["createdAt"], reverse=True)
    return validated[:MAX_DRILL_RUNS]


def validate_plan_payload(
    owner_id: Any,
    plan: Any,
    *,
    existing_inventory: list[dict[str, Any]] | None = None,
    existing_drills: list[dict[str, Any]] | None = None,
    plan_version: int = 1,
) -> dict[str, Any]:
    """Validate plan content fields and return normalized fields ready for persistence."""
    cleaned_owner = require_non_empty_str(owner_id, "ownerId", max_len=MAX_ID_LEN)
    if not isinstance(plan, dict):
        raise StoreError(INVALID, "plan must be an object.")
    reject_forbidden_keys(plan, path="plan")

    plan_input = validate_plan_input(plan.get("input"))

    guide = plan.get("guide", {})
    if guide is not None and not isinstance(guide, (dict, list, str)):
        raise StoreError(INVALID, "plan.guide must be an object, list, string, or null.")

    summary = plan.get("summary", "")
    if summary is not None and not isinstance(summary, (str, dict)):
        raise StoreError(INVALID, "plan.summary must be a string, object, or null.")

    summary_mode = optional_str(plan.get("summaryMode"), "plan.summaryMode", max_len=64, default="template") or "template"

    checklist = validate_checklist(plan.get("checklist", []))
    done_count, total_count = compute_checklist_counts(checklist)

    communication = plan.get("communication", {})
    if communication is not None and not isinstance(communication, dict):
        raise StoreError(INVALID, "plan.communication must be an object or null.")

    messages = plan.get("messages", [])
    if messages is None:
        messages = []
    if not isinstance(messages, list):
        raise StoreError(INVALID, "plan.messages must be a list.")
    if len(messages) > MAX_MESSAGES:
        raise StoreError(INVALID, f"plan.messages cannot exceed {MAX_MESSAGES} entries.")

    if "inventory" in plan and plan["inventory"] is not None:
        inventory = validate_inventory_list(plan["inventory"])
    else:
        inventory = list(existing_inventory) if existing_inventory is not None else []

    if "drillRuns" in plan and plan["drillRuns"] is not None:
        drill_runs = validate_drill_list(plan["drillRuns"], default_plan_version=plan_version)
    else:
        drill_runs = list(existing_drills) if existing_drills is not None else []

    return {
        "ownerId": cleaned_owner,
        "input": plan_input,
        "guide": guide if guide is not None else {},
        "summary": summary if summary is not None else "",
        "summaryMode": summary_mode,
        "checklist": checklist,
        "communication": communication if communication is not None else {},
        "messages": messages,
        "doneCount": done_count,
        "totalCount": total_count,
        "inventory": inventory,
        "drillRuns": drill_runs,
    }


# ---------------------------------------------------------------------------
# MongoDB $jsonSchema collection validators
# ---------------------------------------------------------------------------

USER_JSON_SCHEMA: Final[dict[str, Any]] = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "email", "emailNormalized", "passwordHash", "createdAt", "updatedAt"],
        "additionalProperties": False,
        "properties": {
            "_id": {"bsonType": "string", "minLength": 1},
            "name": {"bsonType": "string", "maxLength": 160},
            "role": {"bsonType": "string", "enum": ["USER", "ADMIN"]},
            "email": {"bsonType": "string", "minLength": 3, "maxLength": MAX_EMAIL_LEN},
            "emailNormalized": {"bsonType": "string", "minLength": 3, "maxLength": MAX_EMAIL_LEN},
            "passwordHash": {"bsonType": "string", "minLength": 1, "maxLength": 1024},
            "createdAt": {"bsonType": "date"},
            "updatedAt": {"bsonType": "date"},
        },
    }
}

SESSION_JSON_SCHEMA: Final[dict[str, Any]] = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "userId", "csrfHash", "createdAt", "expiresAt"],
        "additionalProperties": False,
        "properties": {
            "_id": {"bsonType": "string", "minLength": 1, "maxLength": 256},
            "userId": {"bsonType": "string", "minLength": 1, "maxLength": MAX_ID_LEN},
            "csrfHash": {"bsonType": "string", "minLength": 1, "maxLength": 256},
            "createdAt": {"bsonType": "date"},
            "expiresAt": {"bsonType": "date"},
        },
    }
}

PLAN_JSON_SCHEMA: Final[dict[str, Any]] = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": [
            "_id",
            "ownerId",
            "version",
            "createdAt",
            "updatedAt",
            "input",
            "guide",
            "summary",
            "summaryMode",
            "checklist",
            "communication",
            "messages",
            "doneCount",
            "totalCount",
            "inventory",
            "drillRuns",
        ],
        "properties": {
            "_id": {"bsonType": "string", "minLength": 1, "maxLength": MAX_ID_LEN},
            "ownerId": {"bsonType": "string", "minLength": 1, "maxLength": MAX_ID_LEN},
            "version": {"bsonType": ["int", "long"], "minimum": 1},
            "createdAt": {"bsonType": "date"},
            "updatedAt": {"bsonType": "date"},
            "input": {
                "bsonType": "object",
                "required": [
                    "title",
                    "hazard",
                    "locationId",
                    "lang",
                    "household",
                    "contacts",
                    "meetingPoint",
                    "backupMeetingPoint",
                    "checkIn",
                    "channel",
                ],
                "properties": {
                    "title": {"bsonType": "string", "minLength": 1},
                    "hazard": {"bsonType": "string", "minLength": 1},
                    "locationId": {"bsonType": "string", "minLength": 1},
                    "lang": {"bsonType": "string"},
                    "household": {
                        "bsonType": "object",
                        "required": [
                            "adults",
                            "children",
                            "olderAdults",
                            "mobilitySupport",
                            "medicationReminder",
                            "pets",
                        ],
                        "properties": {
                            "adults": {"bsonType": ["int", "long"], "minimum": 0},
                            "children": {"bsonType": ["int", "long"], "minimum": 0},
                            "olderAdults": {"bsonType": ["int", "long"], "minimum": 0},
                            "mobilitySupport": {"bsonType": "bool"},
                            "medicationReminder": {"bsonType": "bool"},
                            "pets": {"bsonType": ["int", "long"], "minimum": 0},
                        },
                    },
                    "contacts": {
                        "bsonType": "array",
                        "maxItems": MAX_CONTACTS,
                        "items": {
                            "bsonType": "object",
                            "required": ["name", "role", "phone", "isPrimary"],
                            "properties": {
                                "name": {"bsonType": "string", "minLength": 1},
                                "role": {"bsonType": "string"},
                                "phone": {"bsonType": "string", "minLength": 1},
                                "isPrimary": {"bsonType": "bool"},
                            },
                        },
                    },
                    "meetingPoint": {"bsonType": "string"},
                    "backupMeetingPoint": {"bsonType": "string"},
                    "checkIn": {"bsonType": "string"},
                    "channel": {"bsonType": "string"},
                },
            },
            "guide": {"bsonType": ["object", "array", "string"]},
            "summary": {"bsonType": ["string", "object"]},
            "summaryMode": {"bsonType": "string"},
            "checklist": {
                "bsonType": "array",
                "maxItems": MAX_CHECKLIST_ITEMS,
                "items": {
                    "bsonType": "object",
                    "required": ["id", "label", "note", "category", "done", "sourceIds"],
                    "properties": {
                        "id": {"bsonType": "string", "minLength": 1},
                        "label": {"bsonType": "string", "minLength": 1},
                        "note": {"bsonType": "string"},
                        "category": {"bsonType": "string"},
                        "done": {"bsonType": "bool"},
                        "sourceIds": {"bsonType": "array", "items": {"bsonType": "string"}},
                    },
                },
            },
            "communication": {"bsonType": "object"},
            "messages": {"bsonType": "array", "maxItems": MAX_MESSAGES},
            "doneCount": {"bsonType": ["int", "long"], "minimum": 0},
            "totalCount": {"bsonType": ["int", "long"], "minimum": 0},
            "inventory": {
                "bsonType": "array",
                "maxItems": MAX_INVENTORY_ITEMS,
                "items": {
                    "bsonType": "object",
                    "required": [
                        "itemId",
                        "version",
                        "ownedUnits",
                        "neededUnits",
                        "unitPricePaise",
                        "priority",
                        "expiryDate",
                    ],
                    "properties": {
                        "itemId": {"bsonType": "string", "minLength": 1},
                        "version": {"bsonType": ["int", "long"], "minimum": 1},
                        "ownedUnits": {"bsonType": ["int", "long"], "minimum": 0},
                        "neededUnits": {"bsonType": ["int", "long"], "minimum": 0},
                        "unitPricePaise": {"bsonType": ["int", "long", "null"], "minimum": 0},
                        "priority": {"enum": sorted(ALLOWED_PRIORITIES)},
                        "expiryDate": {"bsonType": ["string", "null"]},
                    },
                },
            },
            "drillRuns": {
                "bsonType": "array",
                "maxItems": MAX_DRILL_RUNS,
                "items": {
                    "bsonType": "object",
                    "required": ["id", "planVersion", "createdAt", "scenarios", "checks", "gaps", "total"],
                    "properties": {
                        "id": {"bsonType": "string", "minLength": 1},
                        "planVersion": {"bsonType": ["int", "long"], "minimum": 1},
                        "createdAt": {"bsonType": "date"},
                        "scenarios": {"bsonType": "array"},
                        "checks": {"bsonType": ["array", "object"]},
                        "gaps": {"bsonType": "array"},
                        "total": {"bsonType": ["int", "long"], "minimum": 0},
                    },
                },
            },
        },
    }
}

COLLECTION_SCHEMAS: Final[dict[str, dict[str, Any]]] = {
    "users": USER_JSON_SCHEMA,
    "sessions": SESSION_JSON_SCHEMA,
    "plans": PLAN_JSON_SCHEMA,
}
