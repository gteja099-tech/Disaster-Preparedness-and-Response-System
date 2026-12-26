"""AI chat orchestration with immediate danger detection, PII redaction, and catalog verification."""

from __future__ import annotations

import re
from typing import Any

from saathi_api.metrics import CHAT_TOTAL
from saathi_api.services.catalog import CatalogService
from saathi_api.services.executor import BoundedExecutor
from saathi_api.utils.common import redact_pii

_URGENT_PATTERNS = re.compile(
    r"\b("
    r"trapped|drowning|rising water|on the roof|electrocuted|unconscious|"
    r"not breathing|severe bleeding|heart attack|building collapsed|fire inside|"
    r"smoke everywhere|sos|help me now|immediate danger"
    r")\b",
    re.IGNORECASE,
)


_URGENT_HAZARD_HINTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(fire|smoke|flames|burning)\b", re.IGNORECASE), "fire"),
    (re.compile(r"\b(flood|drowning|rising water|submerged|waterlogged)\b", re.IGNORECASE), "flood"),
    (re.compile(r"\b(earthquake|tremor|shaking|building collapsed|collapsed)\b", re.IGNORECASE), "earthquake"),
    (re.compile(r"\b(landslide|mudslide|debris flow)\b", re.IGNORECASE), "landslide"),
    (re.compile(r"\b(lightning|thunderstorm|storm)\b", re.IGNORECASE), "severe_storm"),
    (re.compile(r"\b(cyclone|hurricane|storm surge)\b", re.IGNORECASE), "cyclone"),
)


def _detect_urgent_hazard(question: str, fallback_hazard: str) -> str | None:
    """Infer hazard from urgent message text so unrelated dropdown advice is never appended."""
    for pattern, detected in _URGENT_HAZARD_HINTS:
        if pattern.search(question):
            return detected
    return fallback_hazard if fallback_hazard else None


class ChatService:
    """Handles chat queries safely with deterministic safety gates."""

    def __init__(self, catalog: CatalogService, executor: BoundedExecutor) -> None:
        self.catalog = catalog
        self.executor = executor

    async def answer_question(
        self,
        engine: Any | None,
        question: str,
        hazard: str,
        location_id: str,
        lang: str,
        allow_cloud: bool,
    ) -> dict[str, Any]:
        # 1. Immediate danger detection BEFORE AI inference
        if _URGENT_PATTERNS.search(question):
            urgent_hazard = _detect_urgent_hazard(question, hazard)
            helplines = self.catalog.get_helplines(location_id, urgent_hazard or hazard)
            numbers = ", ".join(
                f"{h['name']}: {h['number']}" for h in helplines.get("items", [])[:3]
            )
            guide = self.catalog.get_guide(urgent_hazard or hazard, location_id, lang)
            # Only append hazard-specific steps when the hazard was explicitly matched in the urgent text
            # (or matches the selected hazard safely); never append unrelated "stay indoors" cyclone text to a fire!
            during_steps = ""
            if urgent_hazard:
                during_steps = " ".join(step["text"] for step in guide.get("during", [])[:2])
            source_ids = [s["id"] for s in guide.get("sources", [])]
            CHAT_TOTAL.labels(mode="urgent", hazard=urgent_hazard or hazard).inc()
            return {
                "mode": "urgent",
                "contentLang": guide["contentLang"],
                "answer": (
                    f"IMMEDIATE DANGER DETECTED. Call emergency services now ({numbers}). "
                    f"{during_steps}"
                ).strip(),
                "claims": [],
                "sources": self.catalog.resolve_sources(source_ids),
                "notice": "If you are in immediate danger, contact local emergency services (112 / 108 / 101) immediately.",
            }

        # 2. Redact unnecessary PII before passing to AI
        sanitized_question = redact_pii(question)
        guide = self.catalog.get_guide(hazard, location_id, lang)

        # 3. Call AI engine if available, never exposing raw model errors
        if engine is not None:
            payload = {
                "question": sanitized_question,
                "hazard": hazard,
                "locationId": location_id,
                "lang": lang,
                "allowCloud": allow_cloud,
            }
            try:
                raw = await self.executor.run(engine.answer, payload)
                if isinstance(raw, dict):
                    mode = str(raw.get("mode", "extractive"))
                    if mode not in {"generated", "extractive", "insufficient", "urgent"}:
                        mode = "extractive"
                    if not allow_cloud and mode == "generated":
                        # Respect cloud processing consent if engine returned generated anyway
                        mode = "extractive"

                    raw_sources = raw.get("sources", [])
                    raw_source_ids = [
                        s["id"] if isinstance(s, dict) and "id" in s else str(s)
                        for s in raw_sources
                    ]
                    valid_ids = self.catalog.filter_valid_source_ids(raw_source_ids)
                    if not valid_ids:
                        valid_ids = [s["id"] for s in guide.get("sources", [])]

                    CHAT_TOTAL.labels(mode=mode, hazard=hazard).inc()
                    return {
                        "mode": mode,
                        "contentLang": str(raw.get("contentLang") or guide["contentLang"]),
                        "answer": str(raw.get("answer") or ""),
                        "claims": list(raw.get("claims") or []),
                        "sources": self.catalog.resolve_sources(valid_ids),
                        "notice": str(raw.get("notice") or guide.get("notice", "")),
                    }
            except Exception:
                # Never expose raw model errors; fall back to verified catalog extraction
                pass

        # 4. Deterministic extractive fallback from approved catalog
        snippets = [step["text"] for step in guide.get("before", [])[:2]]
        snippets.extend(step["text"] for step in guide.get("during", [])[:1])
        source_ids = [s["id"] for s in guide.get("sources", [])]
        mode = "extractive" if snippets else "insufficient"
        CHAT_TOTAL.labels(mode=mode, hazard=hazard).inc()
        return {
            "mode": mode,
            "contentLang": guide["contentLang"],
            "answer": " ".join(snippets) if snippets else "Insufficient verified guidance available for this query.",
            "claims": [],
            "sources": self.catalog.resolve_sources(source_ids),
            "notice": "Response generated from verified offline preparedness guidance.",
        }
