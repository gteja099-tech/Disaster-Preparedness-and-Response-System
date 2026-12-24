"""Application configuration settings."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_catalog_path() -> str:
    """Resolve the official catalog path relative to repo root if available."""
    repo_root = Path(__file__).resolve().parents[2]
    official = repo_root / "ai-features" / "content" / "release" / "catalog.v1.json"
    return str(official)


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="SAATHI_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Saathi Disaster Preparedness API"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False

    host: str = "127.0.0.1"
    port: int = 8000

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
    )

    session_cookie_name: str = "saathi_session"
    csrf_cookie_name: str = "saathi_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    session_ttl_seconds: int = 60 * 60 * 24 * 7  # 7 days
    cookie_secure: bool | None = None

    # Metrics authentication (Bearer token or authenticated session)
    metrics_token: str = "saathi-metrics-secret"

    # Bounded worker pool for sync DB & AI calls
    max_worker_threads: int = 8

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_window_seconds: int = 60
    rate_limit_auth_requests: int = 20
    rate_limit_ai_requests: int = 30
    rate_limit_default_requests: int = 120

    # Content catalog
    catalog_path: str = Field(default_factory=_default_catalog_path)

    # Official alerts provider adapter
    alerts_provider_url: str | None = None
    alerts_api_key: str | None = None
    alerts_timeout_seconds: float = 5.0
    alerts_stale_after_seconds: int = 900

    # Upload limits
    pdf_max_bytes: int = 8 * 1024 * 1024  # 8 MiB
    pdf_max_pages: int = 12
    pdf_max_chars: int = 60_000
    image_max_bytes: int = 5 * 1024 * 1024  # 5 MiB

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def use_secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production
