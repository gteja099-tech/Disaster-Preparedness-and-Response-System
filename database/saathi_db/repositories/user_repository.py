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

    def create_user(
        self,
        email: str,
        password_hash: str,
        name: str | None = None,
        role: str = "USER",
    ) -> dict[str, Any]:
        """Insert a new user with a unique normalized email and backend-supplied hash."""
        cleaned_email, email_normalized, pw_hash = validate_user_input(email, password_hash)
        now = utc_now()
        safe_role = "ADMIN" if role == "ADMIN" else "USER"
        doc: dict[str, Any] = {
            "_id": new_id(),
            "email": cleaned_email,
            "emailNormalized": email_normalized,
            "passwordHash": pw_hash,
            "role": safe_role,
            "createdAt": now,
            "updatedAt": now,
        }
        if name is not None:
            cleaned_name = str(name).strip()
            if cleaned_name:
                doc["name"] = cleaned_name[:160]
        try:
            self._col.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="user creation") from exc
        return serialize_doc(doc)

    def set_user_role(self, user_id: str, role: str) -> bool:
        """Update platform role (intended strictly for server-side bootstrap CLI)."""
        if role not in {"USER", "ADMIN"}:
            raise ValueError("Role must be USER or ADMIN.")
        cleaned_id = require_non_empty_str(user_id, "userId", max_len=MAX_ID_LEN)
        try:
            res = self._col.update_one(
                {"_id": cleaned_id},
                {"$set": {"role": role, "updatedAt": utc_now()}},
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="user role update") from exc
        return res.matched_count == 1

    def delete_user(self, user_id: str) -> bool:
        """Delete a user by string UUID ``_id`` (used for registration rollback)."""
        cleaned_id = require_non_empty_str(user_id, "userId", max_len=MAX_ID_LEN)
        try:
            result = self._col.delete_one({"_id": cleaned_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="user deletion") from exc
        return result.deleted_count == 1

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
