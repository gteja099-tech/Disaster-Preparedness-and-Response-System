"""Official Groq Cloud API provider wrapper with strict safety & failure controls."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from saathi_ai.settings import Settings


@dataclass
class GroqResult:
    """Structured outcome from a Groq Cloud chat completion call."""

    ok: bool
    data: dict[str, Any] | None = None
    failure_category: str | None = None
    error: str | None = None
    latency_ms: float = 0.0
    model: str | None = None


class GroqProvider:
    """Thin, defensive wrapper around the official `groq` Python SDK.

    Enforces:
    - explicit enable flag + env-supplied key (never hardcoded)
    - low temperature, bounded output tokens, request timeout
    - strict JSON object response parsing
    - explicit handling of rate limits, timeouts, auth, and connection failures
    - model availability verification against the account
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any = None
        self._available: bool = False
        self._status: str = "disabled"
        self._model_verified: bool | None = None
        self._init_client()

    def _init_client(self) -> None:
        if not self.settings.enable_groq:
            self._status = "disabled_by_config"
            return
        if not self.settings.groq_api_key:
            self._status = "missing_api_key"
            return
        try:
            from groq import Groq  # type: ignore[import-not-found]
        except Exception as exc:  # noqa: BLE001
            self._status = f"sdk_unavailable: {exc}"
            return
        try:
            self._client = Groq(
                api_key=self.settings.groq_api_key,
                timeout=self.settings.groq_timeout_seconds,
                max_retries=self.settings.groq_max_retries,
            )
            self._available = True
            self._status = "configured"
        except Exception as exc:  # noqa: BLE001
            self._client = None
            self._available = False
            self._status = f"init_failed: {type(exc).__name__}"

    @property
    def is_configured(self) -> bool:
        return self._available and self._client is not None

    def check_availability(self, *, verify_model: bool = False) -> dict[str, Any]:
        """Return safe provider health status (never exposing API keys)."""
        info: dict[str, Any] = {
            "enabled": self.settings.enable_groq,
            "configured": self.is_configured,
            "model": self.settings.groq_model,
            "status": self._status,
            "modelVerified": self._model_verified,
        }
        if verify_model and self.is_configured:
            try:
                models = self._client.models.list()
                ids = {m.id for m in getattr(models, "data", [])}
                self._model_verified = self.settings.groq_model in ids
                info["modelVerified"] = self._model_verified
                info["status"] = "ready" if self._model_verified else "model_not_available"
            except Exception as exc:  # noqa: BLE001
                self._model_verified = False
                info["modelVerified"] = False
                info["status"] = f"availability_check_failed:{type(exc).__name__}"
        return info

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> GroqResult:
        """Invoke Groq Cloud expecting a single strict JSON object response."""
        if not self.is_configured:
            return GroqResult(
                ok=False,
                failure_category="provider_unavailable",
                error=self._status,
                model=self.settings.groq_model,
            )

        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=self.settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=self.settings.groq_temperature if temperature is None else temperature,
                max_tokens=self.settings.groq_max_tokens if max_tokens is None else max_tokens,
                response_format={"type": "json_object"},
                timeout=self.settings.groq_timeout_seconds,
            )
        except Exception as exc:  # noqa: BLE001
            elapsed = (time.perf_counter() - started) * 1000.0
            exc_name = type(exc).__name__.lower()
            message = str(exc).lower()
            if "timeout" in exc_name or "timeout" in message:
                category = "timeout"
            elif "ratelimit" in exc_name or "429" in message or "rate limit" in message:
                category = "rate_limit"
            elif "auth" in exc_name or "401" in message:
                category = "auth_error"
            elif "connection" in exc_name or "network" in message:
                category = "connection_error"
            else:
                category = "provider_error"
            return GroqResult(
                ok=False,
                failure_category=category,
                error=type(exc).__name__,
                latency_ms=elapsed,
                model=self.settings.groq_model,
            )

        elapsed = (time.perf_counter() - started) * 1000.0
        try:
            content = response.choices[0].message.content or ""
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                return GroqResult(
                    ok=False,
                    failure_category="invalid_json_type",
                    error="Expected JSON object from Groq",
                    latency_ms=elapsed,
                    model=self.settings.groq_model,
                )
            return GroqResult(
                ok=True,
                data=parsed,
                latency_ms=elapsed,
                model=self.settings.groq_model,
            )
        except Exception as exc:  # noqa: BLE001
            return GroqResult(
                ok=False,
                failure_category="invalid_json",
                error=f"{type(exc).__name__}",
                latency_ms=elapsed,
                model=self.settings.groq_model,
            )

    def close(self) -> None:
        if self._client is not None:
            close_fn = getattr(self._client, "close", None)
            if callable(close_fn):
                try:
                    close_fn()
                except Exception:  # noqa: BLE001
                    pass
            self._client = None
        self._available = False
