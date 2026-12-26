"""Environment-driven configuration for the Saathi MongoDB database layer."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pathlib import Path

from .exceptions import INVALID, StoreError

_REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MONGODB_URI = "mongodb://127.0.0.1:27017"
DEFAULT_MONGODB_DB = "saathi"

_INVALID_DB_CHARS = re.compile(r'[/\\. "$*<>:|?]')
_SUPPORTED_SCHEMES = ("mongodb://", "mongodb+srv://")


def redact_mongo_uri(uri: str) -> str:
    """Return a log-safe MongoDB URI with user credentials stripped."""
    if not uri:
        return ""
    try:
        parsed = urlsplit(uri)
        if parsed.username is not None or parsed.password is not None:
            host = parsed.hostname or ""
            if ":" in host and not host.startswith("["):
                host = f"[{host}]"
            if parsed.port is not None:
                host = f"{host}:{parsed.port}"
            netloc = f"***:***@{host}" if host else "***:***"
            return urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    except ValueError:
        return "<redacted-mongodb-uri>"


class DatabaseSettings(BaseModel):
    """Immutable configuration object for opening a Saathi MongoDB store."""

    model_config = ConfigDict(frozen=True, extra="ignore", populate_by_name=True)

    mongodb_uri: str = Field(default=DEFAULT_MONGODB_URI, alias="MONGODB_URI")
    mongodb_db: str = Field(default=DEFAULT_MONGODB_DB, alias="MONGODB_DB")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_name: str = Field(default="saathi-db", alias="MONGODB_APP_NAME")

    server_selection_timeout_ms: int = Field(default=5000, ge=500, le=60000)
    connect_timeout_ms: int = Field(default=5000, ge=500, le=60000)
    socket_timeout_ms: int = Field(default=10000, ge=500, le=120000)
    max_pool_size: int = Field(default=50, ge=1, le=500)
    min_pool_size: int = Field(default=0, ge=0, le=100)
    max_idle_time_ms: int = Field(default=60000, ge=1000, le=600000)
    retry_writes: bool = Field(default=True)
    retry_reads: bool = Field(default=True)

    @field_validator("mongodb_uri")
    @classmethod
    def _validate_uri(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("MONGODB_URI must not be empty.")
        if not cleaned.startswith(_SUPPORTED_SCHEMES):
            raise ValueError("MONGODB_URI must start with 'mongodb://' or 'mongodb+srv://'.")
        return cleaned

    @field_validator("mongodb_db")
    @classmethod
    def _validate_db_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("MONGODB_DB must not be empty.")
        if len(cleaned) > 63:
            raise ValueError("MONGODB_DB must be at most 63 characters.")
        if _INVALID_DB_CHARS.search(cleaned):
            raise ValueError("MONGODB_DB contains invalid characters.")
        return cleaned

    @field_validator("min_pool_size")
    @classmethod
    def _validate_pool(cls, value: int, info: Any) -> int:
        max_pool = info.data.get("max_pool_size", 50)
        if value > max_pool:
            raise ValueError("min_pool_size cannot exceed max_pool_size.")
        return value

    def safe_uri(self) -> str:
        """Return the MongoDB URI with credentials and query tokens redacted."""
        return redact_mongo_uri(self.mongodb_uri)

    @property
    def is_atlas(self) -> bool:
        return self.mongodb_uri.startswith("mongodb+srv://")

    def __repr__(self) -> str:
        return (
            f"DatabaseSettings(mongodb_uri={self.safe_uri()!r}, "
            f"mongodb_db={self.mongodb_db!r}, app_env={self.app_env!r}, "
            f"max_pool_size={self.max_pool_size})"
        )

    @classmethod
    def from_env(
        cls,
        *,
        env_file: str | os.PathLike[str] | None = None,
        override: bool = False,
    ) -> DatabaseSettings:
        """Load database settings from process environment (and optional .env file)."""
        resolved_env = env_file
        if resolved_env is None:
            candidate = _REPO_ROOT / ".env"
            if candidate.is_file():
                resolved_env = candidate
        load_dotenv(dotenv_path=resolved_env, override=override)
        raw: dict[str, Any] = {
            "MONGODB_URI": os.getenv("MONGODB_URI", DEFAULT_MONGODB_URI),
            "MONGODB_DB": os.getenv("MONGODB_DB", DEFAULT_MONGODB_DB),
            "APP_ENV": os.getenv("APP_ENV", "development"),
        }
        if "MONGODB_APP_NAME" in os.environ:
            raw["MONGODB_APP_NAME"] = os.environ["MONGODB_APP_NAME"]
        for env_key, field_key in (
            ("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "server_selection_timeout_ms"),
            ("MONGODB_CONNECT_TIMEOUT_MS", "connect_timeout_ms"),
            ("MONGODB_SOCKET_TIMEOUT_MS", "socket_timeout_ms"),
            ("MONGODB_MAX_POOL_SIZE", "max_pool_size"),
            ("MONGODB_MIN_POOL_SIZE", "min_pool_size"),
            ("MONGODB_MAX_IDLE_TIME_MS", "max_idle_time_ms"),
        ):
            if env_key in os.environ and os.environ[env_key].strip():
                raw[field_key] = int(os.environ[env_key].strip())
        try:
            return cls.model_validate(raw)
        except Exception as exc:
            raise StoreError(INVALID, f"Invalid database configuration: {exc}") from exc


# Friendly alias matching common documentation examples.
Settings = DatabaseSettings


def _extract_attr(obj: Any, *names: str) -> Any:
    for name in names:
        if hasattr(obj, name):
            val = getattr(obj, name)
            if val is not None:
                return val
    return None


def coerce_settings(
    settings: DatabaseSettings | Mapping[str, Any] | Any | None,
) -> DatabaseSettings:
    """Normalize settings input accepted by ``open_store(settings)``.

    Accepts:
    - ``None``: loads from environment variables (``.env`` supported).
    - ``DatabaseSettings``: returned as-is.
    - ``Mapping``: accepts uppercase (``MONGODB_URI``) or lowercase (``mongodb_uri``) keys.
    - Arbitrary settings object (e.g., FastAPI Pydantic Settings): reads matching attributes.
    """
    if settings is None:
        return DatabaseSettings.from_env()
    if isinstance(settings, DatabaseSettings):
        return settings

    try:
        if isinstance(settings, Mapping):
            data: dict[str, Any] = {}
            key_map = {
                "mongodb_uri": ("mongodb_uri", "MONGODB_URI", "uri"),
                "mongodb_db": ("mongodb_db", "MONGODB_DB", "db_name", "database"),
                "app_env": ("app_env", "APP_ENV"),
                "app_name": ("app_name", "MONGODB_APP_NAME"),
                "server_selection_timeout_ms": ("server_selection_timeout_ms",),
                "connect_timeout_ms": ("connect_timeout_ms",),
                "socket_timeout_ms": ("socket_timeout_ms",),
                "max_pool_size": ("max_pool_size",),
                "min_pool_size": ("min_pool_size",),
                "max_idle_time_ms": ("max_idle_time_ms",),
                "retry_writes": ("retry_writes",),
                "retry_reads": ("retry_reads",),
            }
            for target, candidates in key_map.items():
                for candidate in candidates:
                    if candidate in settings and settings[candidate] is not None:
                        data[target] = settings[candidate]
                        break
            return DatabaseSettings.model_validate(data)

        extracted: dict[str, Any] = {}
        uri = _extract_attr(settings, "mongodb_uri", "MONGODB_URI")
        db_name = _extract_attr(settings, "mongodb_db", "MONGODB_DB")
        if uri is not None:
            extracted["mongodb_uri"] = uri
        if db_name is not None:
            extracted["mongodb_db"] = db_name
        for field in (
            "app_env",
            "app_name",
            "server_selection_timeout_ms",
            "connect_timeout_ms",
            "socket_timeout_ms",
            "max_pool_size",
            "min_pool_size",
            "max_idle_time_ms",
            "retry_writes",
            "retry_reads",
        ):
            val = _extract_attr(settings, field, field.upper())
            if val is not None:
                extracted[field] = val
        return DatabaseSettings.model_validate(extracted)
    except StoreError:
        raise
    except Exception as exc:
        raise StoreError(INVALID, f"Invalid database settings: {exc}") from exc
