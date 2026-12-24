"""Repository for authenticated sessions (``sessions`` collection)."""

from __future__ import annotations

from typing import Any

from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from ..exceptions import map_mongo_error
from ..validators import (
    parse_utc_datetime,
    require_non_empty_str,
    serialize_doc,
    utc_now,
    validate_session_payload,
)


class SessionRepository:
    """Data access layer for ``sessions`` keyed by session token digest (``_id``)."""

    def __init__(self, collection: Collection[dict[str, Any]]) -> None:
        self._col = collection

    def put_session(self, token_hash: str, session: dict[str, Any]) -> dict[str, Any]:
        """Store a new session keyed by its hashed token digest."""
        doc = validate_session_payload(token_hash, session)
        try:
            self._col.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="session creation") from exc
        return serialize_doc(doc)

    def get_session(self, token_hash: str) -> dict[str, Any] | None:
        """Retrieve a session and explicitly enforce expiration in UTC.

        MongoDB's background TTL monitor runs periodically (~60s), so expired
        sessions are also rejected immediately here and purged best-effort.
        """
        digest = require_non_empty_str(token_hash, "tokenHash", max_len=256)
        try:
            doc = self._col.find_one({"_id": digest})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="session lookup") from exc

        if doc is None:
            return None

        expires_at = parse_utc_datetime(doc.get("expiresAt"), "session.expiresAt")
        if expires_at <= utc_now():
            try:
                self._col.delete_one({"_id": digest})
            except PyMongoError:
                pass
            return None

        return serialize_doc(doc)

    def delete_session(self, token_hash: str) -> bool:
        """Delete a session by token digest (logout). Returns ``True`` if deleted."""
        digest = require_non_empty_str(token_hash, "tokenHash", max_len=256)
        try:
            result = self._col.delete_one({"_id": digest})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="session deletion") from exc
        return result.deleted_count == 1
