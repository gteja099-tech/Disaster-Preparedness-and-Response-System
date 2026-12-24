"""MongoDB index definitions and idempotent index creation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database
from pymongo.errors import PyMongoError

from .exceptions import map_mongo_error


@dataclass(frozen=True)
class IndexSpec:
    collection: str
    model: IndexModel
    description: str


INDEX_SPECS: Final[tuple[IndexSpec, ...]] = (
    # users
    IndexSpec(
        collection="users",
        model=IndexModel(
            [("emailNormalized", ASCENDING)],
            name="uniq_users_email_normalized",
            unique=True,
        ),
        description="Enforce unique normalized email addresses for accounts.",
    ),
    IndexSpec(
        collection="users",
        model=IndexModel(
            [("createdAt", DESCENDING)],
            name="idx_users_created_at",
        ),
        description="Support account creation audit ordering.",
    ),
    # sessions
    IndexSpec(
        collection="sessions",
        model=IndexModel(
            [("expiresAt", ASCENDING)],
            name="ttl_sessions_expires_at",
            expireAfterSeconds=0,
        ),
        description="TTL index automatically purging expired sessions.",
    ),
    IndexSpec(
        collection="sessions",
        model=IndexModel(
            [("userId", ASCENDING)],
            name="idx_sessions_user_id",
        ),
        description="Support per-user session lookup and revocation.",
    ),
    # plans
    IndexSpec(
        collection="plans",
        model=IndexModel(
            [("ownerId", ASCENDING), ("updatedAt", DESCENDING), ("_id", DESCENDING)],
            name="idx_plans_owner_updated",
        ),
        description="Serve paginated per-owner plan history in deterministic order.",
    ),
    IndexSpec(
        collection="plans",
        model=IndexModel(
            [("ownerId", ASCENDING), ("input.hazard", ASCENDING)],
            name="idx_plans_owner_hazard",
        ),
        description="Support hazard filtering scoped strictly to owner.",
    ),
    IndexSpec(
        collection="plans",
        model=IndexModel(
            [("ownerId", ASCENDING), ("inventory.itemId", ASCENDING)],
            name="idx_plans_owner_inventory_item",
        ),
        description="Accelerate owner-scoped embedded inventory item lookups.",
    ),
    IndexSpec(
        collection="plans",
        model=IndexModel(
            [("ownerId", ASCENDING), ("drillRuns.id", ASCENDING)],
            name="idx_plans_owner_drill_id",
        ),
        description="Accelerate owner-scoped embedded drill record lookups.",
    ),
)


def describe_indexes() -> dict[str, list[dict[str, Any]]]:
    """Return a JSON-compatible summary of all managed indexes."""
    summary: dict[str, list[dict[str, Any]]] = {}
    for spec in INDEX_SPECS:
        doc = spec.model.document
        summary.setdefault(spec.collection, []).append(
            {
                "name": doc.get("name"),
                "keys": list(doc.get("key", {}).items()),
                "unique": bool(doc.get("unique", False)),
                "expireAfterSeconds": doc.get("expireAfterSeconds"),
                "description": spec.description,
            }
        )
    return summary


def ensure_indexes(db: Database[dict[str, Any]]) -> dict[str, list[str]]:
    """Idempotently create all managed indexes without dropping existing data or indexes."""
    by_collection: dict[str, list[IndexModel]] = {}
    for spec in INDEX_SPECS:
        by_collection.setdefault(spec.collection, []).append(spec.model)

    created: dict[str, list[str]] = {}
    try:
        for collection_name, models in by_collection.items():
            names = db[collection_name].create_indexes(models)
            created[collection_name] = list(names)
    except PyMongoError as exc:
        raise map_mongo_error(exc, context="index creation") from exc

    return created
