"""Configuration management for the Saathi AI engine."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PACKAGE_ROOT.parent
DEFAULT_CATALOG_PATH = PACKAGE_ROOT / "content" / "release" / "catalog.v1.json"
DEFAULT_REGISTRY_PATH = PACKAGE_ROOT / "content" / "sources" / "registry.json"
DEFAULT_INDEX_DIR = PACKAGE_ROOT / "index_store"


def _parse_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off", ""}:
        return False
    return default


def _resolve_path(raw: str | Path | None, default: Path) -> Path:
    if raw is None or str(raw).strip() == "":
        return default
    path = Path(raw)
    if path.is_absolute():
        return path.resolve()
    cwd_candidate = (Path.cwd() / path).resolve()
    repo_candidate = (REPO_ROOT / path).resolve()
    pkg_candidate = (PACKAGE_ROOT / path).resolve()
    for candidate in (cwd_candidate, repo_candidate, pkg_candidate):
        if candidate.exists():
            return candidate
    return cwd_candidate if str(raw).replace("\\", "/").lstrip("./").startswith("ai-features/") else pkg_candidate


class Settings(BaseModel):
    """Runtime settings for SaathiEngine.

    Secrets are accepted from environment variables or explicit runtime config
    and never hardcoded or serialized into logs/traces.
    """

    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    # Knowledge base & index storage
    catalog_path: Path = Field(default=DEFAULT_CATALOG_PATH)
    source_registry_path: Path = Field(default=DEFAULT_REGISTRY_PATH)
    index_dir: Path = Field(default=DEFAULT_INDEX_DIR)

    # Embeddings & retrieval
    embedding_model: str = Field(
        default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )
    embedding_revision: str = Field(default="main")
    enable_embeddings: bool = Field(default=True)
    top_k: int = Field(default=5, ge=1, le=20)
    preprocessing_version: str = Field(default="1.0.0")
    auto_build_index: bool = Field(default=True)
    min_retrieval_score: float = Field(default=0.34, ge=0.0, le=1.0)
    lexical_min_score: float = Field(default=0.12, ge=0.0, le=1.0)

    # Groq Cloud API
    enable_groq: bool = Field(default=False)
    groq_api_key: str | None = Field(default=None, repr=False)
    groq_model: str = Field(default="llama-3.1-8b-instant")
    groq_timeout_seconds: float = Field(default=15.0, gt=0.0, le=60.0)
    groq_max_tokens: int = Field(default=600, ge=64, le=2048)
    groq_temperature: float = Field(default=0.1, ge=0.0, le=0.5)
    groq_max_retries: int = Field(default=1, ge=0, le=3)

    # Langfuse observability
    langfuse_enabled: bool = Field(default=False)
    langfuse_public_key: str | None = Field(default=None, repr=False)
    langfuse_secret_key: str | None = Field(default=None, repr=False)
    langfuse_base_url: str = Field(default="https://cloud.langfuse.com")

    # Document simplifier
    enable_ocr: bool = Field(default=False)
    max_pdf_bytes: int = Field(default=8 * 1024 * 1024, gt=0)
    max_pdf_pages: int = Field(default=12, ge=1, le=50)

    # Optional local vision kit scanner
    enable_vision: bool = Field(default=False)
    vision_model: str | None = Field(default=None)
    max_image_bytes: int = Field(default=8 * 1024 * 1024, gt=0)

    @field_validator("catalog_path", "source_registry_path", "index_dir", mode="before")
    @classmethod
    def _coerce_path(cls, value: Any) -> Path:
        if isinstance(value, Path):
            return value if value.is_absolute() else (PACKAGE_ROOT / value).resolve()
        return _resolve_path(value, PACKAGE_ROOT)

    @field_validator("groq_api_key", "langfuse_public_key", "langfuse_secret_key", "vision_model", mode="before")
    @classmethod
    def _empty_to_none(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    @classmethod
    def from_env(cls, overrides: dict[str, Any] | None = None) -> Settings:
        """Build Settings from environment variables with optional dict overrides."""
        try:
            from dotenv import load_dotenv

            root_env = REPO_ROOT / ".env"
            if root_env.is_file():
                load_dotenv(dotenv_path=root_env, override=False)
        except Exception:
            pass
        env = os.environ
        base: dict[str, Any] = {
            "catalog_path": _resolve_path(env.get("SAATHI_CATALOG_PATH"), DEFAULT_CATALOG_PATH),
            "source_registry_path": _resolve_path(
                env.get("SAATHI_SOURCE_REGISTRY_PATH"), DEFAULT_REGISTRY_PATH
            ),
            "index_dir": _resolve_path(env.get("SAATHI_INDEX_DIR"), DEFAULT_INDEX_DIR),
            "embedding_model": env.get(
                "SAATHI_EMBEDDING_MODEL",
                "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            ),
            "embedding_revision": env.get("SAATHI_EMBEDDING_REVISION", "main"),
            "enable_embeddings": _parse_bool(env.get("SAATHI_ENABLE_EMBEDDINGS"), True),
            "top_k": int(env.get("SAATHI_TOP_K", "5")),
            "preprocessing_version": env.get("SAATHI_PREPROCESSING_VERSION", "1.0.0"),
            "auto_build_index": _parse_bool(env.get("SAATHI_AUTO_BUILD_INDEX"), True),
            "enable_groq": _parse_bool(env.get("ENABLE_GROQ"), False),
            "groq_api_key": env.get("GROQ_API_KEY"),
            "groq_model": env.get("GROQ_MODEL", "llama-3.1-8b-instant"),
            "groq_timeout_seconds": float(env.get("GROQ_TIMEOUT_SECONDS", "15.0")),
            "groq_max_tokens": int(env.get("GROQ_MAX_TOKENS", "600")),
            "groq_temperature": float(env.get("GROQ_TEMPERATURE", "0.1")),
            "langfuse_enabled": _parse_bool(env.get("LANGFUSE_ENABLED"), False),
            "langfuse_public_key": env.get("LANGFUSE_PUBLIC_KEY"),
            "langfuse_secret_key": env.get("LANGFUSE_SECRET_KEY"),
            "langfuse_base_url": env.get("LANGFUSE_BASE_URL", "https://cloud.langfuse.com"),
            "enable_ocr": _parse_bool(env.get("SAATHI_ENABLE_OCR"), False),
            "max_pdf_bytes": int(env.get("SAATHI_MAX_PDF_BYTES", str(8 * 1024 * 1024))),
            "max_pdf_pages": int(env.get("SAATHI_MAX_PDF_PAGES", "12")),
            "enable_vision": _parse_bool(env.get("SAATHI_ENABLE_VISION"), False),
            "vision_model": env.get("SAATHI_VISION_MODEL"),
        }

        if overrides:
            key_aliases = {
                "ENABLE_GROQ": "enable_groq",
                "GROQ_API_KEY": "groq_api_key",
                "GROQ_MODEL": "groq_model",
                "GROQ_TIMEOUT_SECONDS": "groq_timeout_seconds",
                "GROQ_MAX_TOKENS": "groq_max_tokens",
                "GROQ_TEMPERATURE": "groq_temperature",
                "LANGFUSE_ENABLED": "langfuse_enabled",
                "LANGFUSE_PUBLIC_KEY": "langfuse_public_key",
                "LANGFUSE_SECRET_KEY": "langfuse_secret_key",
                "LANGFUSE_BASE_URL": "langfuse_base_url",
                "SAATHI_CATALOG_PATH": "catalog_path",
                "SAATHI_SOURCE_REGISTRY_PATH": "source_registry_path",
                "SAATHI_INDEX_DIR": "index_dir",
                "SAATHI_EMBEDDING_MODEL": "embedding_model",
                "SAATHI_EMBEDDING_REVISION": "embedding_revision",
                "SAATHI_ENABLE_EMBEDDINGS": "enable_embeddings",
                "SAATHI_TOP_K": "top_k",
                "SAATHI_ENABLE_OCR": "enable_ocr",
                "SAATHI_ENABLE_VISION": "enable_vision",
                "SAATHI_VISION_MODEL": "vision_model",
            }
            for key, value in overrides.items():
                target = key_aliases.get(key, key)
                base[target] = value

        return cls(**base)


def load_settings(settings: Settings | dict[str, Any] | None = None) -> Settings:
    """Normalize settings input into a validated Settings object."""
    if isinstance(settings, Settings):
        return settings
    if settings is None:
        return Settings.from_env()
    if isinstance(settings, dict):
        return Settings.from_env(settings)
    raise TypeError(f"Unsupported settings type: {type(settings).__name__}")
