"""Idempotent database initializer CLI: ``python -m saathi_db.init_db``."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from typing import Any

from pymongo.database import Database
from pymongo.errors import PyMongoError

from .connection import MongoConnection
from .exceptions import StoreError, map_mongo_error
from .indexes import ensure_indexes
from .settings import DatabaseSettings
from .validators import COLLECTION_SCHEMAS

logger = logging.getLogger("saathi_db.init_db")

COLLECTION_NAMES: tuple[str, ...] = ("users", "sessions", "plans")


def init_database(db: Database[dict[str, Any]]) -> dict[str, Any]:
    """Create collections (if missing), apply $jsonSchema validators, and ensure indexes.

    Safe to run repeatedly: never drops collections or deletes existing documents.
    """
    created_collections: list[str] = []
    updated_collections: list[str] = []

    try:
        existing = set(db.list_collection_names())
        for name in COLLECTION_NAMES:
            validator = COLLECTION_SCHEMAS[name]
            if name not in existing:
                db.create_collection(
                    name,
                    validator=validator,
                    validationLevel="strict",
                    validationAction="error",
                )
                created_collections.append(name)
            else:
                db.command(
                    {
                        "collMod": name,
                        "validator": validator,
                        "validationLevel": "strict",
                        "validationAction": "error",
                    }
                )
                updated_collections.append(name)
    except PyMongoError as exc:
        raise map_mongo_error(exc, context="collection schema initialization") from exc

    indexes = ensure_indexes(db)
    from .safety_repository import ensure_safety_indexes

    safety_indexes = ensure_safety_indexes(db)
    indexes.update(safety_indexes)
    from .admin_sim_repository import ensure_admin_sim_indexes

    indexes.update(ensure_admin_sim_indexes(db))
    return {
        "database": db.name,
        "collectionsCreated": created_collections,
        "collectionsUpdated": updated_collections,
        "indexes": indexes,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m saathi_db.init_db",
        description="Initialize Saathi MongoDB collections, schema validators, and indexes.",
    )
    parser.add_argument(
        "--env-file",
        default=None,
        help="Optional path to a .env file (credentials are read from environment).",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Verify database connectivity without modifying collections or indexes.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = _build_parser().parse_args(argv)

    connection: MongoConnection | None = None
    try:
        settings = DatabaseSettings.from_env(env_file=args.env_file)
        connection = MongoConnection(settings)
        if args.check_only:
            result = connection.health()
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "ok" else 1

        latency_ms = connection.ping()
        summary = init_database(connection.database)
        summary["status"] = "ok"
        summary["latencyMs"] = latency_ms
        print(json.dumps(summary, indent=2))
        return 0
    except StoreError as exc:
        logger.error("Initialization failed: %s", exc)
        print(json.dumps({"status": "error", **exc.to_dict()}, indent=2), file=sys.stderr)
        return 1
    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
