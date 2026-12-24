"""Reusable MongoDB connection management with pooling, timeouts, and health checks."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from .exceptions import UNAVAILABLE, StoreError, map_mongo_error
from .settings import DatabaseSettings

logger = logging.getLogger("saathi_db.connection")


def build_client(settings: DatabaseSettings) -> MongoClient[dict[str, Any]]:
    """Construct a pooled, timezone-aware PyMongo client from settings."""
    try:
        client: MongoClient[dict[str, Any]] = MongoClient(
            settings.mongodb_uri,
            appname=settings.app_name,
            tz_aware=True,
            serverSelectionTimeoutMS=settings.server_selection_timeout_ms,
            connectTimeoutMS=settings.connect_timeout_ms,
            socketTimeoutMS=settings.socket_timeout_ms,
            maxPoolSize=settings.max_pool_size,
            minPoolSize=settings.min_pool_size,
            maxIdleTimeMS=settings.max_idle_time_ms,
            retryWrites=settings.retry_writes,
            retryReads=settings.retry_reads,
        )
        return client
    except PyMongoError as exc:
        raise map_mongo_error(exc, context="MongoDB client initialization") from exc


class MongoConnection:
    """Lifecycle wrapper around a reusable ``MongoClient`` and target ``Database``."""

    def __init__(
        self,
        settings: DatabaseSettings,
        *,
        client: MongoClient[dict[str, Any]] | None = None,
    ) -> None:
        self.settings = settings
        self._owns_client = client is None
        self._client = client if client is not None else build_client(settings)
        self._database: Database[dict[str, Any]] = self._client[settings.mongodb_db]
        self._closed = False
        logger.debug(
            "Initialized MongoDB connection pool target=%s db=%s",
            settings.safe_uri(),
            settings.mongodb_db,
        )

    @property
    def client(self) -> MongoClient[dict[str, Any]]:
        if self._closed:
            raise StoreError(UNAVAILABLE, "Database connection is closed.")
        return self._client

    @property
    def database(self) -> Database[dict[str, Any]]:
        if self._closed:
            raise StoreError(UNAVAILABLE, "Database connection is closed.")
        return self._database

    @property
    def is_closed(self) -> bool:
        return self._closed

    def ping(self) -> float:
        """Ping MongoDB and return round-trip latency in milliseconds."""
        if self._closed:
            raise StoreError(UNAVAILABLE, "Database connection is closed.")
        start = time.perf_counter()
        try:
            self._database.command("ping")
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="health ping") from exc
        return round((time.perf_counter() - start) * 1000.0, 2)

    def health(self) -> dict[str, Any]:
        """Return a sanitized, JSON-compatible health status dictionary."""
        timestamp = (
            datetime.now(timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
        if self._closed:
            return {
                "status": "unavailable",
                "database": self.settings.mongodb_db,
                "error": UNAVAILABLE,
                "timestamp": timestamp,
            }
        try:
            latency_ms = self.ping()
            collections = sorted(self._database.list_collection_names())
            return {
                "status": "ok",
                "database": self.settings.mongodb_db,
                "latencyMs": latency_ms,
                "collections": collections,
                "timestamp": timestamp,
            }
        except StoreError:
            logger.warning("MongoDB health check failed for db=%s", self.settings.mongodb_db)
            return {
                "status": "unavailable",
                "database": self.settings.mongodb_db,
                "error": UNAVAILABLE,
                "timestamp": timestamp,
            }

    def close(self) -> None:
        """Gracefully close the underlying MongoDB client (idempotent)."""
        if self._closed:
            return
        self._closed = True
        if self._owns_client:
            try:
                self._client.close()
                logger.debug("Closed MongoDB connection pool for db=%s", self.settings.mongodb_db)
            except Exception:
                logger.warning("Error while closing MongoDB client for db=%s", self.settings.mongodb_db)
