"""Application configuration settings."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _default_catalog_path() -> str:
    """Resolve the official catalog path relative to repo root or cwd."""
    rel = Path("ai-features") / "content" / "release" / "catalog.v1.json"
    for base in (_REPO_ROOT, Path.cwd()):
        cand = base / rel
        if cand.is_file():
            return str(cand.resolve())
    return str(_REPO_ROOT / rel)


def _default_source_registry_path() -> str:
    """Resolve the official source registry path relative to repo root or cwd."""
    rel = Path("ai-features") / "content" / "sources" / "registry.json"
    for base in (_REPO_ROOT, Path.cwd()):
        cand = base / rel
        if cand.is_file():
            return str(cand.resolve())
    return str(_REPO_ROOT / rel)


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="SAATHI_",
        env_file=str(_REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "Saathi Disaster Preparedness API"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production", "test"] = Field(
        default="development",
        validation_alias=AliasChoices("SAATHI_ENVIRONMENT", "APP_ENV"),
    )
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
    cookie_samesite: Literal["lax", "strict", "none"] = Field(
        default="lax",
        validation_alias=AliasChoices("SAATHI_COOKIE_SAMESITE", "COOKIE_SAMESITE"),
    )
    trust_proxy_headers: bool = Field(
        default=False,
        validation_alias=AliasChoices("SAATHI_TRUST_PROXY_HEADERS", "TRUST_PROXY_HEADERS"),
    )

    # Metrics authentication (Bearer token or authenticated session).
    # In production, SAATHI_METRICS_TOKEN must be set explicitly; no insecure default.
    metrics_token: str = Field(
        default="",
        validation_alias=AliasChoices("SAATHI_METRICS_TOKEN", "METRICS_TOKEN"),
    )

    # Bounded worker pool for sync DB & AI calls
    max_worker_threads: int = 8

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_window_seconds: int = 60
    rate_limit_auth_requests: int = 20
    rate_limit_ai_requests: int = 30
    rate_limit_default_requests: int = 120

    # Content catalog & source registry
    catalog_path: str = Field(default_factory=_default_catalog_path)
    source_registry_path: str = Field(default_factory=_default_source_registry_path)

    # Official alerts provider adapter (including NDMA SACHET CAP v1.2)
    alerts_provider_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SAATHI_ALERTS_PROVIDER_URL", "ALERT_FEED_URL"),
    )
    alerts_api_key: str | None = None
    alerts_timeout_seconds: float = 8.0
    alerts_stale_after_seconds: int = 900
    sachet_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("SAATHI_SACHET_ENABLED", "SACHET_ENABLED"),
    )
    sachet_rss_url: str = Field(
        default="https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml",
        validation_alias=AliasChoices("SAATHI_SACHET_RSS_URL", "SACHET_RSS_URL"),
    )
    alert_poll_interval_seconds: int = Field(
        default=600,
        validation_alias=AliasChoices("SAATHI_ALERT_POLL_INTERVAL_SECONDS", "ALERT_POLL_INTERVAL_SECONDS"),
    )

    # Nearby emergency facilities (OpenStreetMap Overpass API)
    overpass_url: str = Field(
        default="https://overpass-api.de/api/interpreter",
        validation_alias=AliasChoices("SAATHI_OVERPASS_URL", "OVERPASS_URL"),
    )

    # Server-side SMS notification provider (disabled by default; demo inbox otherwise)
    sms_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("SMS_ENABLED", "SAATHI_SMS_ENABLED"),
    )
    sms_provider: Literal["demo", "msg91"] = Field(
        default="demo",
        validation_alias=AliasChoices("SMS_PROVIDER", "SAATHI_SMS_PROVIDER"),
    )
    sms_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("SMS_API_KEY", "SAATHI_SMS_API_KEY"),
    )
    sms_sender_id: str = Field(
        default="",
        validation_alias=AliasChoices("SMS_SENDER_ID", "SAATHI_SMS_SENDER_ID"),
    )
    sms_template_id: str = Field(
        default="",
        validation_alias=AliasChoices("SMS_TEMPLATE_ID", "SAATHI_SMS_TEMPLATE_ID"),
    )
    sms_entity_id: str = Field(
        default="",
        validation_alias=AliasChoices("SMS_ENTITY_ID", "SAATHI_SMS_ENTITY_ID"),
    )

    # Firebase Cloud Messaging (free web push notifications; disabled until credentials supplied)
    fcm_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("FCM_ENABLED", "SAATHI_FCM_ENABLED"),
    )
    firebase_credentials_path: str = Field(
        default="",
        validation_alias=AliasChoices("FIREBASE_CREDENTIALS_PATH", "GOOGLE_APPLICATION_CREDENTIALS"),
    )
    firebase_service_account_json: str = Field(
        default="",
        validation_alias=AliasChoices("FIREBASE_SERVICE_ACCOUNT_JSON",),
    )

    # Isolated evaluator demonstration mode (automatically disabled in production)
    demo_mode_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("SAATHI_DEMO_MODE_ENABLED", "DEMO_MODE_ENABLED"),
    )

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
