"""Standardized exception hierarchy and error codes for saathi_db."""

from __future__ import annotations

from typing import Any, Final

from pymongo.errors import (
    ConfigurationError,
    ConnectionFailure,
    DuplicateKeyError,
    ExecutionTimeout,
    NetworkTimeout,
    OperationFailure,
    PyMongoError,
    ServerSelectionTimeoutError,
    WriteError,
)

# Standardized error codes exposed by saathi_db.
NOT_FOUND: Final[str] = "NOT_FOUND"
CONFLICT: Final[str] = "CONFLICT"
DUPLICATE: Final[str] = "DUPLICATE"
INVALID: Final[str] = "INVALID"
UNAVAILABLE: Final[str] = "UNAVAILABLE"

ERROR_CODES: Final[tuple[str, ...]] = (
    NOT_FOUND,
    CONFLICT,
    DUPLICATE,
    INVALID,
    UNAVAILABLE,
)


class StoreError(Exception):
    """Domain-safe database exception with a standardized error code.

    Messages and details MUST never contain plaintext passwords, hashes,
    session tokens, raw credentials, connection strings, or private user data.
    """

    NOT_FOUND: Final[str] = NOT_FOUND
    CONFLICT: Final[str] = CONFLICT
    DUPLICATE: Final[str] = DUPLICATE
    INVALID: Final[str] = INVALID
    UNAVAILABLE: Final[str] = UNAVAILABLE

    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        if code not in ERROR_CODES:
            raise ValueError(f"Unsupported StoreError code: {code!r}")
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = dict(details) if details else {}

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation suitable for API error mapping."""
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


def map_mongo_error(exc: PyMongoError, *, context: str = "database operation") -> StoreError:
    """Map low-level PyMongo errors into sanitized StoreError instances."""
    if isinstance(exc, DuplicateKeyError):
        return StoreError(DUPLICATE, f"Duplicate record encountered during {context}.")

    if isinstance(exc, WriteError):
        if exc.code == 11000:
            return StoreError(DUPLICATE, f"Duplicate record encountered during {context}.")
        if exc.code == 121:
            return StoreError(INVALID, f"Document failed schema validation during {context}.")
        return StoreError(INVALID, f"Write rejected during {context}.")

    if isinstance(
        exc,
        (
            ServerSelectionTimeoutError,
            ConnectionFailure,
            NetworkTimeout,
            ExecutionTimeout,
            ConfigurationError,
        ),
    ):
        return StoreError(UNAVAILABLE, f"Database unavailable during {context}.")

    if isinstance(exc, OperationFailure):
        if exc.code == 11000:
            return StoreError(DUPLICATE, f"Duplicate record encountered during {context}.")
        if exc.code == 121:
            return StoreError(INVALID, f"Document failed schema validation during {context}.")
        if exc.code in {13, 18, 8000}:
            # Auth / permission failure — never echo server message or credentials.
            return StoreError(UNAVAILABLE, f"Database access denied during {context}.")
        return StoreError(UNAVAILABLE, f"Database operation failed during {context}.")

    return StoreError(UNAVAILABLE, f"Unexpected database error during {context}.")
