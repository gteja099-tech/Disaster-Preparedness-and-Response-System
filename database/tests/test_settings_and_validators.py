"""Unit tests for DatabaseSettings, validators, identifiers, and StoreError."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest
from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError, WriteError

from saathi_db import (
    CONFLICT,
    DUPLICATE,
    ERROR_CODES,
    INVALID,
    NOT_FOUND,
    UNAVAILABLE,
    DatabaseSettings,
    StoreError,
)
from saathi_db.exceptions import map_mongo_error
from saathi_db.indexes import INDEX_SPECS, describe_indexes
from saathi_db.settings import coerce_settings, redact_mongo_uri
from saathi_db.validators import (
    MAX_DRILL_RUNS,
    compute_checklist_counts,
    new_id,
    normalize_email,
    parse_utc_datetime,
    reject_forbidden_keys,
    require_strict_int,
    serialize_doc,
    utc_now,
    validate_drill_list,
    validate_expiry_date,
    validate_inventory_item,
)


def test_error_codes_standardized():
    assert set(ERROR_CODES) == {NOT_FOUND, CONFLICT, DUPLICATE, INVALID, UNAVAILABLE}
    err = StoreError(CONFLICT, "stale version", details={"currentVersion": 3})
    assert err.code == CONFLICT
    assert err.to_dict() == {
        "code": "CONFLICT",
        "message": "stale version",
        "details": {"currentVersion": 3},
    }


def test_settings_defaults_and_redaction():
    settings = DatabaseSettings()
    assert settings.mongodb_uri == "mongodb://127.0.0.1:27017"
    assert settings.mongodb_db == "saathi"
    assert not settings.is_atlas

    atlas = DatabaseSettings(
        MONGODB_URI="mongodb+srv://admin:SuperSecretPass@cluster0.example.mongodb.net/?retryWrites=true",
        MONGODB_DB="saathi_prod",
    )
    assert atlas.is_atlas
    assert "SuperSecretPass" not in repr(atlas)
    assert "SuperSecretPass" not in atlas.safe_uri()
    assert redact_mongo_uri(atlas.mongodb_uri) == "mongodb+srv://***:***@cluster0.example.mongodb.net/"


def test_coerce_settings_variants():
    from_dict = coerce_settings({"MONGODB_URI": "mongodb://localhost:27017", "MONGODB_DB": "saathi_x"})
    assert from_dict.mongodb_db == "saathi_x"

    class BackendSettings:
        mongodb_uri = "mongodb://127.0.0.1:27017"
        mongodb_db = "saathi_backend"

    from_obj = coerce_settings(BackendSettings())
    assert from_obj.mongodb_db == "saathi_backend"


def test_invalid_settings_rejected():
    with pytest.raises(StoreError) as exc_info:
        coerce_settings({"MONGODB_URI": "http://not-mongo"})
    assert exc_info.value.code == INVALID

    with pytest.raises(StoreError) as exc_info:
        coerce_settings({"MONGODB_DB": "bad/db name"})
    assert exc_info.value.code == INVALID


def test_uuid_and_utc_helpers():
    doc_id = new_id()
    parsed = uuid.UUID(doc_id)
    assert parsed.version == 4

    now = utc_now()
    assert now.tzinfo == timezone.utc
    assert now.microsecond % 1000 == 0

    iso = serialize_doc({"ts": now})
    assert iso["ts"].endswith("Z")
    json.dumps(iso)

    reparsed = parse_utc_datetime(iso["ts"], "ts")
    assert reparsed == now


def test_email_normalization():
    raw, norm = normalize_email("  Alice.Doe@Example.COM  ")
    assert raw == "Alice.Doe@Example.COM"
    assert norm == "alice.doe@example.com"

    with pytest.raises(StoreError):
        normalize_email("not-an-email")


def test_strict_int_rejects_bool_and_float():
    assert require_strict_int(0, "paise") == 0
    assert require_strict_int(1500, "paise") == 1500
    for bad in (True, False, 12.5, "100", -1):
        with pytest.raises(StoreError) as exc_info:
            require_strict_int(bad, "unitPricePaise", min_value=0)
        assert exc_info.value.code == INVALID


def test_inventory_validation_and_paise_enforcement():
    valid = validate_inventory_item(
        "item-1",
        {"ownedUnits": 1, "neededUnits": 4, "unitPricePaise": 2500, "priority": "High", "expiryDate": "2028-01-15"},
        version=1,
    )
    assert valid["priority"] == "high"
    assert valid["unitPricePaise"] == 2500

    with pytest.raises(StoreError):
        validate_inventory_item(
            "item-1",
            {"ownedUnits": 1, "neededUnits": 2, "unitPricePaise": 25.50, "priority": "high"},
            version=1,
        )

    with pytest.raises(StoreError):
        validate_expiry_date("2027-02-30")


@pytest.mark.parametrize(
    "payload",
    [
        {"password": "secret"},
        {"nested": {"apiKey": "sk-123"}},
        {"rawUpload": "base64data"},
        {"voiceRecording": "data"},
        {"qrContent": "encoded"},
        {"privatePrompt": "my medical history"},
        {"blob": b"raw-bytes"},
    ],
)
def test_forbidden_keys_and_binary_rejected(payload):
    with pytest.raises(StoreError) as exc_info:
        reject_forbidden_keys(payload)
    assert exc_info.value.code == INVALID


def test_checklist_counts_and_drill_cap():
    done, total = compute_checklist_counts([{"done": True}, {"done": False}, {"done": True}])
    assert (done, total) == (2, 3)

    drills = [
        {"id": f"d-{i}", "createdAt": datetime(2026, 1, 1, 0, 0, i, tzinfo=timezone.utc), "total": 1}
        for i in range(58)
    ]
    capped = validate_drill_list(drills)
    assert len(capped) == MAX_DRILL_RUNS == 50
    assert capped[0]["id"] == "d-57"


def test_mongo_error_mapping_sanitizes_messages():
    assert map_mongo_error(DuplicateKeyError("dup email@secret.com")).code == DUPLICATE
    assert "secret.com" not in map_mongo_error(DuplicateKeyError("dup email@secret.com")).message
    assert map_mongo_error(WriteError("fail", code=121)).code == INVALID
    assert map_mongo_error(ServerSelectionTimeoutError("host:27017 down")).code == UNAVAILABLE


def test_index_definitions_cover_required_indexes():
    summary = describe_indexes()
    assert len(INDEX_SPECS) >= 8
    user_idx = {item["name"]: item for item in summary["users"]}
    assert user_idx["uniq_users_email_normalized"]["unique"] is True
    session_idx = {item["name"]: item for item in summary["sessions"]}
    assert session_idx["ttl_sessions_expires_at"]["expireAfterSeconds"] == 0
    assert "plans" in summary
