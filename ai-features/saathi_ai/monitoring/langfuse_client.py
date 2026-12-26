"""Privacy-preserving optional Langfuse observability wrapper."""

from __future__ import annotations

from typing import Any

from saathi_ai.settings import Settings

# Strict allow-list of metadata keys permitted to leave the process.
# Raw prompts, questions, responses, claims, documents, photos, and PII are NEVER allowed.
ALLOWED_TRACE_METADATA_KEYS: frozenset[str] = frozenset(
    {
        "operation",
        "hazard",
        "locationId",
        "requestedLang",
        "contentLang",
        "stage",
        "answerMode",
        "retrievalBackend",
        "retrievalCount",
        "retrievalLatencyMs",
        "generationLatencyMs",
        "validationLatencyMs",
        "totalLatencyMs",
        "validationPassed",
        "validationReason",
        "providerStatus",
        "failureCategory",
        "modelVersion",
        "embeddingModel",
        "catalogRevision",
        "verdict",
        "cloudAllowed",
    }
)


def sanitize_trace_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Filter trace metadata strictly to the non-sensitive allow-list."""
    safe: dict[str, Any] = {}
    for key, value in metadata.items():
        if key not in ALLOWED_TRACE_METADATA_KEYS:
            continue
        if isinstance(value, (bool, int, float)) or value is None:
            safe[key] = value
        else:
            # Cap short categorical strings so free text can never sneak in.
            safe[key] = str(value)[:80]
    return safe


class LangfuseObserver:
    """Optional Langfuse telemetry client that degrades cleanly to a safe no-op."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any = None
        self._status: str = "disabled"
        self.recorded_events: list[dict[str, Any]] = []
        self._init_client()

    def _init_client(self) -> None:
        if not self.settings.langfuse_enabled:
            self._status = "disabled_by_config"
            return
        if not self.settings.langfuse_public_key or not self.settings.langfuse_secret_key:
            self._status = "missing_credentials"
            return
        try:
            from langfuse import Langfuse  # type: ignore[import-not-found]
        except Exception as exc:  # noqa: BLE001
            self._status = f"sdk_unavailable:{type(exc).__name__}"
            return
        try:
            self._client = Langfuse(
                public_key=self.settings.langfuse_public_key,
                secret_key=self.settings.langfuse_secret_key,
                host=self.settings.langfuse_base_url,
            )
            self._status = "ready"
        except Exception as exc:  # noqa: BLE001
            self._client = None
            self._status = f"init_failed:{type(exc).__name__}"

    @property
    def is_active(self) -> bool:
        return self._client is not None

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.settings.langfuse_enabled,
            "active": self.is_active,
            "status": self._status,
            "baseUrl": self.settings.langfuse_base_url if self.settings.langfuse_enabled else None,
            "rawCaptureDisabled": True,
        }

    def record_event(self, name: str, metadata: dict[str, Any]) -> None:
        """Emit a metadata-only trace event without raw prompts, docs, or answers."""
        safe_meta = sanitize_trace_metadata(metadata)
        # Keep bounded in-memory audit ring only for local debugging/tests if needed.
        if len(self.recorded_events) >= 100:
            self.recorded_events.pop(0)
        self.recorded_events.append({"name": str(name)[:64], "metadata": safe_meta})

        if self._client is None:
            return
        try:
            trace = self._client.trace(name=str(name)[:64], metadata=safe_meta)
            # Deliberately do NOT attach input= or output= text to Langfuse spans.
            if safe_meta.get("retrievalLatencyMs") is not None:
                trace.span(
                    name="retrieval",
                    metadata={
                        "backend": safe_meta.get("retrievalBackend"),
                        "count": safe_meta.get("retrievalCount"),
                        "latencyMs": safe_meta.get("retrievalLatencyMs"),
                    },
                )
            if safe_meta.get("generationLatencyMs") is not None:
                trace.span(
                    name="generation",
                    metadata={
                        "providerStatus": safe_meta.get("providerStatus"),
                        "modelVersion": safe_meta.get("modelVersion"),
                        "latencyMs": safe_meta.get("generationLatencyMs"),
                        "failureCategory": safe_meta.get("failureCategory"),
                    },
                )
            if safe_meta.get("validationLatencyMs") is not None:
                trace.span(
                    name="validation",
                    metadata={
                        "passed": safe_meta.get("validationPassed"),
                        "reason": safe_meta.get("validationReason"),
                        "latencyMs": safe_meta.get("validationLatencyMs"),
                    },
                )
        except Exception:  # noqa: BLE001
            # Observability failures must NEVER break the AI engine.
            pass

    def flush(self) -> None:
        if self._client is None:
            return
        try:
            flush_fn = getattr(self._client, "flush", None)
            if callable(flush_fn):
                flush_fn()
        except Exception:  # noqa: BLE001
            pass

    def close(self) -> None:
        self.flush()
        if self._client is not None:
            shutdown_fn = getattr(self._client, "shutdown", None)
            if callable(shutdown_fn):
                try:
                    shutdown_fn()
                except Exception:  # noqa: BLE001
                    pass
            self._client = None
