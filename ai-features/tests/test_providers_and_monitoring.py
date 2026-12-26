"""Tests for Groq failure modes, consent gating, and Langfuse privacy/unavailability."""

from __future__ import annotations

from unittest.mock import MagicMock

from saathi_ai.monitoring import sanitize_trace_metadata
from saathi_ai.providers.groq_provider import GroqResult


def test_cloud_disabled_never_calls_groq(engine) -> None:
    engine.groq.generate_json = MagicMock()
    resp = engine.answer(
        {
            "question": "How should we prepare before a cyclone?",
            "hazard": "cyclone",
            "locationId": "IN-AP-VSKP",
            "lang": "en",
            "allowCloud": False,
        }
    )
    assert resp["mode"] == "extractive"
    engine.groq.generate_json.assert_not_called()


def test_groq_timeout_and_invalid_json_fall_back_to_extractive(engine) -> None:
    engine.groq._available = True
    engine.groq._client = object()

    engine.groq.generate_json = MagicMock(
        return_value=GroqResult(ok=False, failure_category="timeout", error="TimeoutError")
    )
    resp_timeout = engine.answer(
        {
            "question": "What should I do indoors during an earthquake?",
            "hazard": "earthquake",
            "locationId": "IN-GENERAL",
            "lang": "en",
            "allowCloud": True,
        }
    )
    assert resp_timeout["mode"] == "extractive"
    assert len(resp_timeout["sources"]) >= 1

    # Invalid citation returned by Groq triggers extractive fallback.
    engine.groq.generate_json = MagicMock(
        return_value=GroqResult(
            ok=True,
            data={
                "supported": True,
                "answer": "Drop, cover, and hold on.",
                "claims": [
                    {
                        "id": "eq-in-during-1",
                        "text": "Drop, cover, and hold on.",
                        "sourceIds": ["INVENTED-SRC"],
                    }
                ],
            },
        )
    )
    resp_bad_cite = engine.answer(
        {
            "question": "What should I do indoors during an earthquake?",
            "hazard": "earthquake",
            "locationId": "IN-GENERAL",
            "lang": "en",
            "allowCloud": True,
        }
    )
    assert resp_bad_cite["mode"] == "extractive"


def test_langfuse_sanitization_drops_sensitive_fields(engine) -> None:
    dirty = {
        "operation": "answer",
        "answerMode": "extractive",
        "question": "SECRET FAMILY ADDRESS",
        "answer": "RAW RESPONSE TEXT",
        "prompt": "SYSTEM PROMPT",
        "document": "UPLOADED PDF",
        "phone": "9876543210",
        "catalogRevision": "2026.12.24-v1",
    }
    clean = sanitize_trace_metadata(dirty)
    assert "question" not in clean
    assert "answer" not in clean
    assert "prompt" not in clean
    assert "document" not in clean
    assert "phone" not in clean
    assert clean["operation"] == "answer"
    assert clean["catalogRevision"] == "2026.12.24-v1"

    # Engine works even if Langfuse client raises.
    class _BrokenLangfuse:
        def trace(self, **kwargs):  # noqa: ANN003
            raise RuntimeError("langfuse down")

        def flush(self):
            raise RuntimeError("flush failed")

    engine.observer._client = _BrokenLangfuse()
    resp = engine.answer(
        {
            "question": "How to stay safe during lightning?",
            "hazard": "severe_storm",
            "locationId": "IN-GENERAL",
            "lang": "en",
        }
    )
    assert resp["mode"] == "extractive"
