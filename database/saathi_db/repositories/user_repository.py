"""Repository for user accounts (``users`` collection)."""

from __future__ import annotations

from typing import Any

from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from ..exceptions import map_mongo_error
from ..validators import (
    MAX_ID_LEN,
    new_id,
    normalize_email,
    require_non_empty_str,
    serialize_doc,
    utc_now,
    validate_user_input,
)


class UserRepository:
    """Data access layer for ``users`` documents."""

    def __init__(self, collection: Collection[dict[str, Any]]) -> None:
        self._col = collection

    def create_user(self, email: str, password_hash: str) -> dict[str, Any]:
        """Insert a new user with a unique normalized email and backend-supplied hash."""
        cleaned_email, email_normalized, pw_hash = validate_user_input(email, password_hash)
        now = utc_now()
        doc: dict[str, Any] = {
            "_id": new_id(),
            "email": cleaned_email,
            "emailNormalized": email_normalized,
            "passwordHash": pw_hash,
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            self._col.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="user creation") from exc
        return serialize_doc(doc)

    def find_user(self, email: str) -> dict[str, Any] | None:
        """Find a user by email (case-insensitive via ``emailNormalized``)."""
        _, email_normalized = normalize_email(email)
        try:
            doc = self._col.find_one({"emailNormalized": email_normalized})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="user lookup by email") from exc
        return serialize_doc(doc) if doc is not None else None

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        """Retrieve a user by string UUID ``_id``."""
        cleaned_id = require_non_empty_str(user_id, "userId", max_len=MAX_ID_LEN)
        try:
            doc = self._col.find_one({"_id": cleaned_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="user lookup by id") from exc
        return serialize_doc(doc) if doc is not None else None
