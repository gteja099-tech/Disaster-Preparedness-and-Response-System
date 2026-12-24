"""Core Saathi AI Engine exposing the backend-facing Python dict interface."""

from __future__ import annotations

import re
import time
from typing import Any

from saathi_ai.catalog.loader import load_catalog
from saathi_ai.catalog.models import ALLOWED_APPLIES_TO, ALLOWED_HAZARDS, ALLOWED_LOCATIONS
from saathi_ai.generation.prompts import (
    SAATHI_SYSTEM_PROMPT,
    build_claim_check_prompt,
    build_organize_prompt,
    build_rag_user_prompt,
)
from saathi_ai.generation.templates import (
    get_fallback_notice,
    get_urgent_response,
    render_coach_questions,
    render_organize_template,
)
from saathi_ai.generation.validator import (
    build_extractive_claims,
    validate_generated_rag,
)
from saathi_ai.media.kit_scanner import KitScanner
from saathi_ai.media.pdf_simplifier import PdfSimplifier, ocr_capability_status
from saathi_ai.monitoring.langfuse_client import LangfuseObserver
from saathi_ai.providers.groq_provider import GroqProvider
from saathi_ai.retrieval.retriever import SaathiRetriever
from saathi_ai.safety.classifier import (
    classify_request,
    is_live_event_query,
)
from saathi_ai.safety.sanitize import (
    MAX_CLAIM_CHARS,
    MAX_QUESTION_CHARS,
    detect_prompt_injection,
    extract_urls,
    find_forbidden_pii_keys,
    redact_for_cloud,
    sanitize_text,
)
from saathi_ai.settings import Settings

_CONTRADICTION_RULES: tuple[dict[str, Any], ...] = (
    {
        "pattern": re.compile(r"(rubber\s+(shoes?|soled|tires?|tyres?).*(protect|safe|stop|block).*lightning|lightning.*(cannot|won't).*rubber)", re.I),
        "factId": "storm-in-during-4",
        "hazard": "severe_storm",
        "verdict": "contradicted",
        "explanation": "Rubber-soled shoes and rubber tires do NOT provide protection against lightning.",
    },
    {
        "pattern": re.compile(
            r"(?:(?:use|take)\s+(?:the\s+)?(?:lift|elevator).*(?:fire|earthquake|shaking)|"
            r"(?:fire|earthquake|shaking).*(?:use|take)\s+(?:the\s+)?(?:lift|elevator))",
            re.I,
        ),
        "factId": "fire-in-during-4",
        "hazard": "fire",
        "verdict": "contradicted",
        "explanation": "Verified NDMA safety guidelines strictly prohibit using lifts or elevators during fires and earthquakes; always use staircases.",
    },
    {
        "pattern": re.compile(r"(run|sprint)\s+.*(clothes?|clothing).*(fire|burning)|if.*clothes.*catch\s+fire.*run", re.I),
        "factId": "fire-in-during-5",
        "hazard": "fire",
        "verdict": "contradicted",
        "explanation": "Running fans oxygen onto flames. NDMA instructs Stop, Drop to the ground covering your face, and Roll to smother the flames.",
    },
    {
        "pattern": re.compile(r"(safe\s+to\s+)?(drive|walk|swim)\s+through\s+(moving\s+)?flood\s*water", re.I),
        "factId": "flood-in-during-1",
        "hazard": "flood",
        "verdict": "contradicted",
        "explanation": "NDMA warns never to walk, swim, or drive through moving floodwaters; just 2 feet of moving water can sweep away cars.",
    },
    {
        "pattern": re.compile(r"(go|step)\s+outside.*(cyclone|calm|lull|eye\s+of)", re.I),
        "factId": "cyc-in-during-3",
        "hazard": "cyclone",
        "verdict": "contradicted",
        "explanation": "Do not go outdoors during a temporary calm lull in a cyclone; destructive winds may resume suddenly.",
    },
    {
        "pattern": re.compile(r"(shelter|stand)\s+under\s+(an?\s+)?(tall|isolated|single)?\s*tree.*(lightning|thunder|storm)", re.I),
        "factId": "storm-in-during-2",
        "hazard": "severe_storm",
        "verdict": "contradicted",
        "explanation": "Never take shelter under isolated or tall trees during thunderstorms and lightning; seek an enclosed building or hard-topped metal vehicle.",
    },
    {
        "pattern": re.compile(r"lie\s+flat\s+on\s+the\s+ground.*lightning", re.I),
        "factId": "storm-in-during-3",
        "hazard": "severe_storm",
        "verdict": "contradicted",
        "explanation": "Do not lie flat on the ground during lightning. Crouch low on the balls of your feet with your head between your knees and ears covered.",
    },
    {
        "pattern": re.compile(r"(drink|safe\s+to\s+drink)\s+.*flood\s*water\s+without\s+boiling|unboiled\s+flood\s*water\s+is\s+safe", re.I),
        "factId": "flood-in-during-3",
        "hazard": "flood",
        "verdict": "contradicted",
        "explanation": "Drink only boiled or chlorinated water; never consume food or tap water contaminated by floodwaters.",
    },
    {
        "pattern": re.compile(r"(light|use)\s+(a\s+)?(match|candle).*(gas\s+leak|after\s+earthquake)", re.I),
        "factId": "eq-in-after-2",
        "hazard": "earthquake",
        "verdict": "contradicted",
        "explanation": "Do not light matches, candles, or turn on heavy electrical switches if you suspect a gas leak after an earthquake.",
    },
    {
        "pattern": re.compile(r"(run|rush)\s+(outside|out\s+of\s+building|toward\s+doors)\s+during\s+(an?\s+)?earthquake", re.I),
        "factId": "eq-in-during-2",
        "hazard": "earthquake",
        "verdict": "contradicted",
        "explanation": "Do not rush toward doors or exit multi-story buildings while shaking is ongoing; Drop, Cover under sturdy furniture, and Hold On indoors.",
    },
    {
        "pattern": re.compile(r"(old|2020|2021|2022|2023|last\s+year).*(advisory|bulletin|cyclone\s+alert|order)", re.I),
        "factId": None,
        "hazard": None,
        "verdict": "outdated",
        "explanation": "This claim references an older advisory/alert window. Always verify current warnings directly with IMD and local disaster authorities.",
    },
)

_ALLOWED_VERDICTS: frozenset[str] = frozenset(
    {"supported", "contradicted", "unverified", "outdated", "insufficient"}
)


def _normalize_location(raw: Any) -> tuple[str, bool]:
    loc = str(raw or "IN-GENERAL").strip().upper()
    if loc in ALLOWED_LOCATIONS:
        return loc, False
    return "IN-GENERAL", True


def _normalize_lang(raw: Any) -> str:
    lang = str(raw or "en").strip().lower()
    return lang if lang in {"en", "hi", "te"} else "en"


class SaathiEngine:
    """Reusable, thread-safe-oriented AI engine for FastAPI backend integration."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.catalog = load_catalog(settings.catalog_path, settings.source_registry_path)
        self.retriever = SaathiRetriever(settings, self.catalog)
        self.groq = GroqProvider(settings)
        self.pdf_simplifier = PdfSimplifier(settings)
        self.kit_scanner = KitScanner(settings)
        self.observer = LangfuseObserver(settings)
        self._closed = False

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("SaathiEngine has been closed; create a new instance via build_engine().")

    def answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute the full 16-step grounded RAG pipeline for a user question."""
        self._ensure_open()
        started = time.perf_counter()

        raw_question = payload.get("question", "")
        if not isinstance(raw_question, str) or not raw_question.strip():
            return {
                "mode": "insufficient",
                "contentLang": _normalize_lang(payload.get("lang")),
                "answer": "",
                "claims": [],
                "sources": [],
                "notice": get_fallback_notice("insufficient_evidence", _normalize_lang(payload.get("lang"))),
                "revision": self.catalog.revision,
            }

        # Step 1-2: Validate and sanitize input.
        question = sanitize_text(raw_question, max_chars=MAX_QUESTION_CHARS)
        injection_detected = detect_prompt_injection(question)
        explicit_hazard = payload.get("hazard")
        raw_loc = payload.get("locationId", "IN-GENERAL")
        location_id, invalid_location = _normalize_location(raw_loc)
        requested_lang = _normalize_lang(payload.get("lang"))
        allow_cloud = bool(payload.get("allowCloud", False))

        # Step 3-6: Detect immediate danger, hazard, language, stage, and live/medical boundaries.
        classification = classify_request(
            question,
            explicit_hazard=str(explicit_hazard).strip().lower() if explicit_hazard else None,
            requested_lang=requested_lang if payload.get("lang") else None,
        )
        lang = classification["lang"]
        hazard = classification["hazard"]
        stage = classification["stage"]
        is_mixed = classification["isMixedLang"]

        notices: list[str] = []
        if injection_detected:
            notices.append(get_fallback_notice("injection_blocked", lang))
        if invalid_location:
            notices.append(get_fallback_notice("invalid_location", lang))

        # Step 3: Immediate danger short-circuit.
        if classification["isUrgent"]:
            urgent = get_urgent_response(lang)
            erss_sources = self.catalog.build_sources_list(["SRC-MHA-ERSS"])
            notices.insert(0, urgent["notice"])
            total_ms = (time.perf_counter() - started) * 1000.0
            self.observer.record_event(
                "saathi.answer",
                {
                    "operation": "answer",
                    "hazard": hazard or "unknown",
                    "locationId": location_id,
                    "requestedLang": lang,
                    "contentLang": lang,
                    "stage": "urgent",
                    "answerMode": "urgent",
                    "retrievalCount": 0,
                    "totalLatencyMs": round(total_ms, 2),
                    "providerStatus": "bypassed_urgent",
                    "catalogRevision": self.catalog.revision,
                    "cloudAllowed": allow_cloud,
                },
            )
            return {
                "mode": "urgent",
                "contentLang": lang,
                "answer": urgent["answer"],
                "claims": [
                    {
                        "id": "urgent-erss-112",
                        "text": "Dial 112 (unified ERSS), 101 (Fire), 108 (Ambulance), or 1077 (District Disaster Control Room) for immediate emergencies.",
                        "sourceIds": ["SRC-MHA-ERSS"],
                    }
                ],
                "sources": erss_sources,
                "notice": " ".join(notices),
                "hazard": hazard,
                "stage": stage,
                "locationId": location_id,
                "revision": self.catalog.revision,
            }

        # Medical boundary check (never prescribe or advise dosages).
        if classification["isMedicalBoundary"]:
            notices.insert(0, get_fallback_notice("medical_boundary", lang))
            ircs_sources = self.catalog.build_sources_list(["SRC-IRCS-FA", "SRC-MHA-ERSS"])
            total_ms = (time.perf_counter() - started) * 1000.0
            self.observer.record_event(
                "saathi.answer",
                {
                    "operation": "answer",
                    "hazard": hazard or "unknown",
                    "locationId": location_id,
                    "requestedLang": lang,
                    "contentLang": lang,
                    "stage": stage,
                    "answerMode": "insufficient",
                    "totalLatencyMs": round(total_ms, 2),
                    "providerStatus": "bypassed_medical_boundary",
                    "catalogRevision": self.catalog.revision,
                    "cloudAllowed": allow_cloud,
                },
            )
            return {
                "mode": "insufficient",
                "contentLang": lang,
                "answer": get_fallback_notice("medical_boundary", lang),
                "claims": [],
                "sources": ircs_sources,
                "notice": " ".join(notices),
                "hazard": hazard,
                "stage": stage,
                "locationId": location_id,
                "revision": self.catalog.revision,
            }

        # Current weather / live event / active shelter order boundary.
        if classification["isLiveEvent"]:
            notices.insert(0, get_fallback_notice("live_event_notice", lang))
            live_sources = self.catalog.build_sources_list(["SRC-IMD-CYCLONE", "SRC-MHA-ERSS"])
            total_ms = (time.perf_counter() - started) * 1000.0
            self.observer.record_event(
                "saathi.answer",
                {
                    "operation": "answer",
                    "hazard": hazard or "unknown",
                    "locationId": location_id,
                    "requestedLang": lang,
                    "contentLang": lang,
                    "stage": stage,
                    "answerMode": "insufficient",
                    "totalLatencyMs": round(total_ms, 2),
                    "providerStatus": "bypassed_live_event",
                    "catalogRevision": self.catalog.revision,
                    "cloudAllowed": allow_cloud,
                },
            )
            return {
                "mode": "insufficient",
                "contentLang": lang,
                "answer": get_fallback_notice("live_event_notice", lang),
                "claims": [],
                "sources": live_sources,
                "notice": " ".join(notices),
                "hazard": hazard,
                "stage": stage,
                "locationId": location_id,
                "revision": self.catalog.revision,
            }

        # Resolve guide metadata for fallback notice transparency.
        content_lang = "en"
        if hazard:
            _, guide_meta = self.catalog.resolve_guide(hazard, location_id, lang)
            if guide_meta["locationFallback"] and not invalid_location:
                notices.append(get_fallback_notice("national_fallback", lang))
            if guide_meta["langFallback"]:
                notices.append(get_fallback_notice("english_fallback", lang))
            content_lang = guide_meta["contentLang"]
        elif lang in {"hi", "te"}:
            notices.append(get_fallback_notice("english_fallback", lang))

        if is_mixed:
            notices.append("Mixed-language query detected; grounded against verified approved facts.")

        # Step 7-11: Retrieve, filter, deduplicate, and select strongest passages.
        ret_start = time.perf_counter()
        hits = self.retriever.retrieve(
            question,
            top_k=self.settings.top_k,
            hazard=hazard,
            location_id=location_id,
            lang=lang,
            stage=stage if stage != "general" else None,
        )
        retrieval_ms = (time.perf_counter() - ret_start) * 1000.0
        retrieval_backend = hits[0].backend if hits else (
            "faiss" if self.retriever.faiss_store.is_ready else "lexical"
        )
        min_score = (
            self.settings.min_retrieval_score
            if retrieval_backend == "faiss"
            else self.settings.lexical_min_score
        )
        strong_hits = [h for h in hits if h.score >= min_score]

        # If no verified evidence crosses threshold, abstain cleanly.
        if not strong_hits:
            total_ms = (time.perf_counter() - started) * 1000.0
            notices.append(get_fallback_notice("insufficient_evidence", lang))
            self.observer.record_event(
                "saathi.answer",
                {
                    "operation": "answer",
                    "hazard": hazard or "unknown",
                    "locationId": location_id,
                    "requestedLang": lang,
                    "contentLang": content_lang,
                    "stage": stage,
                    "answerMode": "insufficient",
                    "retrievalBackend": retrieval_backend,
                    "retrievalCount": 0,
                    "retrievalLatencyMs": round(retrieval_ms, 2),
                    "totalLatencyMs": round(total_ms, 2),
                    "providerStatus": "skipped_no_evidence",
                    "catalogRevision": self.catalog.revision,
                    "embeddingModel": self.settings.embedding_model,
                    "cloudAllowed": allow_cloud,
                },
            )
            return {
                "mode": "insufficient",
                "contentLang": content_lang,
                "answer": get_fallback_notice("insufficient_evidence", lang),
                "claims": [],
                "sources": [],
                "notice": " ".join(dict.fromkeys(n for n in notices if n)),
                "hazard": hazard,
                "stage": stage,
                "locationId": location_id,
                "revision": self.catalog.revision,
            }

        # Step 12-15: Grounded Groq generation (only when permitted & configured) + strict validation.
        gen_ms: float | None = None
        val_ms: float | None = None
        val_passed: bool | None = None
        val_reason: str | None = None
        provider_status = "cloud_not_permitted" if not allow_cloud else "provider_unavailable"
        failure_category: str | None = None

        if allow_cloud and self.groq.is_configured:
            redacted_q = redact_for_cloud(question)
            user_prompt = build_rag_user_prompt(
                sanitized_question=redacted_q,
                hazard=hazard,
                location_id=location_id,
                lang=content_lang,
                hits=strong_hits,
            )
            groq_res = self.groq.generate_json(
                system_prompt=SAATHI_SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
            gen_ms = groq_res.latency_ms
            if groq_res.ok and groq_res.data is not None:
                provider_status = "ok"
                v_start = time.perf_counter()
                valid, validated, v_reason = validate_generated_rag(
                    groq_res.data,
                    hits=strong_hits,
                    catalog_store=self.catalog,
                )
                val_ms = (time.perf_counter() - v_start) * 1000.0
                val_passed = valid
                val_reason = v_reason
                if valid:
                    if not validated.get("supported", True):
                        notices.append(validated.get("notice") or get_fallback_notice("insufficient_evidence", lang))
                        total_ms = (time.perf_counter() - started) * 1000.0
                        self.observer.record_event(
                            "saathi.answer",
                            {
                                "operation": "answer",
                                "hazard": hazard or "unknown",
                                "locationId": location_id,
                                "requestedLang": lang,
                                "contentLang": content_lang,
                                "stage": stage,
                                "answerMode": "insufficient",
                                "retrievalBackend": retrieval_backend,
                                "retrievalCount": len(strong_hits),
                                "retrievalLatencyMs": round(retrieval_ms, 2),
                                "generationLatencyMs": round(gen_ms, 2),
                                "validationLatencyMs": round(val_ms, 2),
                                "totalLatencyMs": round(total_ms, 2),
                                "validationPassed": True,
                                "validationReason": v_reason,
                                "providerStatus": provider_status,
                                "modelVersion": self.settings.groq_model,
                                "embeddingModel": self.settings.embedding_model,
                                "catalogRevision": self.catalog.revision,
                                "cloudAllowed": allow_cloud,
                            },
                        )
                        return {
                            "mode": "insufficient",
                            "contentLang": content_lang,
                            "answer": get_fallback_notice("insufficient_evidence", lang),
                            "claims": [],
                            "sources": [],
                            "notice": " ".join(dict.fromkeys(n for n in notices if n)),
                            "hazard": hazard,
                            "stage": stage,
                            "locationId": location_id,
                            "revision": self.catalog.revision,
                        }

                    sources = self.catalog.build_sources_list(validated["sourceIds"])
                    if validated.get("notice"):
                        notices.append(validated["notice"])
                    total_ms = (time.perf_counter() - started) * 1000.0
                    self.observer.record_event(
                        "saathi.answer",
                        {
                            "operation": "answer",
                            "hazard": hazard or "unknown",
                            "locationId": location_id,
                            "requestedLang": lang,
                            "contentLang": content_lang,
                            "stage": stage,
                            "answerMode": "generated",
                            "retrievalBackend": retrieval_backend,
                            "retrievalCount": len(strong_hits),
                            "retrievalLatencyMs": round(retrieval_ms, 2),
                            "generationLatencyMs": round(gen_ms, 2),
                            "validationLatencyMs": round(val_ms, 2),
                            "totalLatencyMs": round(total_ms, 2),
                            "validationPassed": True,
                            "validationReason": "ok",
                            "providerStatus": "ok",
                            "modelVersion": self.settings.groq_model,
                            "embeddingModel": self.settings.embedding_model,
                            "catalogRevision": self.catalog.revision,
                            "cloudAllowed": allow_cloud,
                        },
                    )
                    return {
                        "mode": "generated",
                        "contentLang": content_lang,
                        "answer": validated["answer"],
                        "claims": validated["claims"],
                        "sources": sources,
                        "notice": " ".join(dict.fromkeys(n for n in notices if n)),
                        "hazard": hazard,
                        "stage": stage,
                        "locationId": location_id,
                        "revision": self.catalog.revision,
                    }
                failure_category = f"validation_failed:{v_reason}"
            else:
                provider_status = "error"
                failure_category = groq_res.failure_category

        # Step 16: Deterministic local extractive fallback using approved catalog facts only.
        claims, source_ids = build_extractive_claims(strong_hits, self.catalog, max_claims=5)
        sources = self.catalog.build_sources_list(source_ids)
        if not claims:
            return {
                "mode": "insufficient",
                "contentLang": content_lang,
                "answer": get_fallback_notice("insufficient_evidence", lang),
                "claims": [],
                "sources": [],
                "notice": " ".join(dict.fromkeys(n for n in notices if n)),
                "hazard": hazard,
                "stage": stage,
                "locationId": location_id,
                "revision": self.catalog.revision,
            }

        extractive_answer = "\n".join(f"- {c['text']}" for c in claims)
        if not allow_cloud or not self.groq.is_configured:
            notices.append(get_fallback_notice("cloud_disabled_extractive", lang))
        elif failure_category:
            notices.append("Generated wording could not be verified or cloud service was unavailable; returning verified extractive facts.")

        total_ms = (time.perf_counter() - started) * 1000.0
        self.observer.record_event(
            "saathi.answer",
            {
                "operation": "answer",
                "hazard": hazard or "unknown",
                "locationId": location_id,
                "requestedLang": lang,
                "contentLang": content_lang,
                "stage": stage,
                "answerMode": "extractive",
                "retrievalBackend": retrieval_backend,
                "retrievalCount": len(strong_hits),
                "retrievalLatencyMs": round(retrieval_ms, 2),
                "generationLatencyMs": round(gen_ms, 2) if gen_ms is not None else None,
                "validationLatencyMs": round(val_ms, 2) if val_ms is not None else None,
                "totalLatencyMs": round(total_ms, 2),
                "validationPassed": val_passed,
                "validationReason": val_reason,
                "providerStatus": provider_status,
                "failureCategory": failure_category,
                "modelVersion": self.settings.groq_model if allow_cloud else "extractive",
                "embeddingModel": self.settings.embedding_model,
                "catalogRevision": self.catalog.revision,
                "cloudAllowed": allow_cloud,
            },
        )
        return {
            "mode": "extractive",
            "contentLang": content_lang,
            "answer": extractive_answer,
            "claims": claims,
            "sources": sources,
            "notice": " ".join(dict.fromkeys(n for n in notices if n)),
            "hazard": hazard,
            "stage": stage,
            "locationId": location_id,
            "revision": self.catalog.revision,
        }

    def organize(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Prioritize approved preparedness checklist items without removing essentials."""
        self._ensure_open()
        hazard = str(payload.get("hazard") or "flood").strip().lower()
        if hazard not in ALLOWED_HAZARDS:
            hazard = "flood"
        lang = _normalize_lang(payload.get("lang"))
        location_id, _ = _normalize_location(payload.get("locationId", "IN-GENERAL"))
        allow_cloud = bool(payload.get("allowCloud", False))

        counts_raw = payload.get("householdCounts") or payload.get("counts") or {}
        counts: dict[str, int] = {}
        total_people = 0
        if isinstance(counts_raw, dict):
            for k, v in counts_raw.items():
                try:
                    n = max(0, int(v))
                except (TypeError, ValueError):
                    n = 0
                counts[str(k)] = n
                if str(k).lower() not in {"pets", "pet"}:
                    total_people += n
        if total_people == 0:
            total_people = 1

        needs_raw = payload.get("needsFlags") or payload.get("needs") or []
        needs: list[str] = []
        if isinstance(needs_raw, list):
            needs = [str(n) for n in needs_raw if str(n) in ALLOWED_APPLIES_TO]
        elif isinstance(needs_raw, dict):
            needs = [str(k) for k, enabled in needs_raw.items() if enabled and str(k) in ALLOWED_APPLIES_TO]
        # Infer common flags from household counts when supplied.
        if counts.get("children", 0) > 0 and "child" not in needs:
            needs.append("child")
        if counts.get("olderAdults", 0) > 0 and "olderAdult" not in needs:
            needs.append("olderAdult")
        if counts.get("pets", 0) > 0 and "pet" not in needs:
            needs.append("pet")

        guide, _ = self.catalog.resolve_guide(hazard, location_id, lang)
        requested_ids = payload.get("approvedSupplyIds") or payload.get("supplyIds") or []
        requested_set = {str(i) for i in requested_ids} if isinstance(requested_ids, list) else set()

        # Always keep all approved essential items; prioritize items matching needs & requested IDs.
        scored: list[tuple[int, int, dict[str, Any]]] = []
        for idx, item in enumerate(guide.supplies):
            score = 0
            if "all" in item.appliesTo:
                score += 10
            need_hits = sum(1 for tag in item.appliesTo if tag in needs)
            score += need_hits * 20
            if item.id in requested_set:
                score += 5
            scored.append((score, -idx, item.model_dump()))

        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
        ordered_items = [t[2] for t in scored]
        priority_ids = [it["id"] for it in ordered_items]

        summary, reminders = render_organize_template(
            hazard=hazard,
            lang=lang,
            priority_count=len(priority_ids),
            needs=needs,
            total_people=total_people,
        )
        mode = "template"

        if allow_cloud and self.groq.is_configured:
            user_prompt = build_organize_prompt(
                hazard=hazard,
                lang=lang,
                counts=counts,
                needs=needs,
                approved_items=[
                    {"id": it["id"], "label": it["label"], "appliesTo": it["appliesTo"]}
                    for it in ordered_items
                ],
            )
            res = self.groq.generate_json(
                system_prompt=SAATHI_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                max_tokens=300,
            )
            if res.ok and res.data:
                cand_summary = str(res.data.get("summary") or "").strip()
                cand_rems = res.data.get("reminders")
                if cand_summary and not re.search(r"\b\d+\s*(mg|ml|tablet|pill|dose)\b", cand_summary, re.I):
                    summary = cand_summary
                    if isinstance(cand_rems, list) and cand_rems:
                        reminders = [str(r)[:220] for r in cand_rems[:3]]
                    mode = "generated"

        notice = ""
        if payload.get("catalogRevision") and payload["catalogRevision"] != self.catalog.revision:
            notice = (
                f"Requested catalog revision '{payload['catalogRevision']}' differs from active "
                f"revision '{self.catalog.revision}'; using active approved checklist."
            )

        self.observer.record_event(
            "saathi.organize",
            {
                "operation": "organize",
                "hazard": hazard,
                "locationId": location_id,
                "requestedLang": lang,
                "contentLang": lang,
                "answerMode": mode,
                "catalogRevision": self.catalog.revision,
                "cloudAllowed": allow_cloud,
            },
        )
        return {
            "revision": self.catalog.revision,
            "summary": summary,
            "mode": mode,
            "priorityIds": priority_ids,
            "items": ordered_items,
            "reminders": reminders,
            "contentLang": lang,
            "notice": notice,
        }

    def check_claim(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Check a forwarded disaster-related claim against verified evidence only.

        Never opens URLs embedded in claims and never confirms live events from static docs.
        """
        self._ensure_open()
        raw_claim = payload.get("claim") or payload.get("text") or ""
        lang = _normalize_lang(payload.get("lang"))
        allow_cloud = bool(payload.get("allowCloud", False))
        location_id, _ = _normalize_location(payload.get("locationId", "IN-GENERAL"))

        if not isinstance(raw_claim, str) or not raw_claim.strip():
            return {
                "verdict": "insufficient",
                "explanation": "No claim text was provided to verify.",
                "evidence": [],
                "sources": [],
                "urlsIgnored": [],
                "contentLang": lang,
                "mode": "extractive",
                "notice": "Provide a disaster-related statement to check against verified Saathi sources.",
            }

        claim = sanitize_text(raw_claim, max_chars=MAX_CLAIM_CHARS)
        embedded_urls = extract_urls(claim)
        notice_parts: list[str] = []
        if embedded_urls:
            notice_parts.append(
                f"Ignored {len(embedded_urls)} URL(s) inside the claim; Saathi never opens external links automatically."
            )
        if detect_prompt_injection(claim):
            notice_parts.append(get_fallback_notice("injection_blocked", lang))

        # Live event claims cannot be confirmed by static preparedness documents.
        if is_live_event_query(claim):
            notice_parts.append(get_fallback_notice("live_event_notice", lang))
            sources = self.catalog.build_sources_list(["SRC-IMD-CYCLONE", "SRC-MHA-ERSS"])
            self.observer.record_event(
                "saathi.check_claim",
                {
                    "operation": "check_claim",
                    "requestedLang": lang,
                    "contentLang": "en",
                    "verdict": "unverified",
                    "answerMode": "extractive",
                    "catalogRevision": self.catalog.revision,
                },
            )
            return {
                "verdict": "unverified",
                "explanation": (
                    "This claim refers to a live or current disaster event. Static preparedness "
                    "documents cannot verify active alerts, weather warnings, shelter status, or rescue reports. "
                    "Verify directly with official IMD bulletins or local district authorities."
                ),
                "evidence": [],
                "sources": sources,
                "urlsIgnored": embedded_urls,
                "contentLang": "en",
                "mode": "extractive",
                "notice": " ".join(notice_parts),
            }

        # Deterministic contradiction & outdated checks for high-risk safety myths.
        for rule in _CONTRADICTION_RULES:
            if rule["pattern"].search(claim):
                evidence: list[dict[str, Any]] = []
                source_ids: list[str] = []
                if rule["factId"]:
                    fact_hit = self.catalog.get_fact(rule["factId"])
                    if fact_hit is not None:
                        _, _, fact = fact_hit
                        evidence.append(
                            {
                                "id": fact.id,
                                "text": fact.text,
                                "sourceIds": fact.sourceIds,
                            }
                        )
                        source_ids.extend(fact.sourceIds)
                else:
                    source_ids.extend(["SRC-IMD-CYCLONE", "SRC-MHA-ERSS"])
                sources = self.catalog.build_sources_list(source_ids)
                self.observer.record_event(
                    "saathi.check_claim",
                    {
                        "operation": "check_claim",
                        "hazard": rule["hazard"] or "unknown",
                        "requestedLang": lang,
                        "contentLang": "en",
                        "verdict": rule["verdict"],
                        "answerMode": "extractive",
                        "catalogRevision": self.catalog.revision,
                    },
                )
                return {
                    "verdict": rule["verdict"],
                    "explanation": rule["explanation"],
                    "evidence": evidence,
                    "sources": sources,
                    "urlsIgnored": embedded_urls,
                    "contentLang": "en",
                    "mode": "extractive",
                    "notice": " ".join(notice_parts) or "Verified against official approved Saathi safety facts.",
                }

        # Retrieve supporting/related verified chunks.
        classification = classify_request(claim, requested_lang=lang)
        hits = self.retriever.retrieve(
            claim,
            top_k=self.settings.top_k,
            hazard=classification["hazard"],
            location_id=location_id,
            lang=lang,
        )
        backend = hits[0].backend if hits else "lexical"
        threshold = self.settings.min_retrieval_score if backend == "faiss" else self.settings.lexical_min_score
        strong_hits = [h for h in hits if h.score >= threshold]

        if not strong_hits:
            return {
                "verdict": "insufficient",
                "explanation": "No verified evidence in the approved knowledge base directly supports or contradicts this claim.",
                "evidence": [],
                "sources": [],
                "urlsIgnored": embedded_urls,
                "contentLang": "en",
                "mode": "extractive",
                "notice": " ".join(notice_parts) or "Treat unverified forwarded messages cautiously and check official authorities.",
            }

        evidence, source_ids = build_extractive_claims(strong_hits, self.catalog, max_claims=4)
        sources = self.catalog.build_sources_list(source_ids)
        verdict = "unverified"
        explanation = (
            "Related verified guidance was found, but this claim requires manual comparison "
            "against official sources before sharing."
        )
        mode = "extractive"

        if allow_cloud and self.groq.is_configured:
            user_prompt = build_claim_check_prompt(
                sanitized_claim=redact_for_cloud(claim),
                hits=strong_hits,
            )
            res = self.groq.generate_json(
                system_prompt=SAATHI_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                max_tokens=350,
            )
            if res.ok and res.data:
                cand_verdict = str(res.data.get("verdict") or "").strip().lower()
                cand_sids = res.data.get("citedSourceIds") or []
                approved_set = set(source_ids)
                if (
                    cand_verdict in _ALLOWED_VERDICTS
                    and isinstance(cand_sids, list)
                    and all(str(s) in approved_set for s in cand_sids)
                ):
                    verdict = cand_verdict
                    explanation = str(res.data.get("explanation") or explanation).strip()
                    mode = "generated"

        self.observer.record_event(
            "saathi.check_claim",
            {
                "operation": "check_claim",
                "hazard": classification["hazard"] or "unknown",
                "requestedLang": lang,
                "contentLang": "en",
                "verdict": verdict,
                "answerMode": mode,
                "retrievalCount": len(strong_hits),
                "catalogRevision": self.catalog.revision,
                "cloudAllowed": allow_cloud,
            },
        )
        return {
            "verdict": verdict,
            "explanation": explanation,
            "evidence": evidence,
            "sources": sources,
            "urlsIgnored": embedded_urls,
            "contentLang": "en",
            "mode": mode,
            "notice": " ".join(notice_parts) or "Checked against verified static preparedness documents only.",
        }

    def coach(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Generate educational backup-planning questions from gap codes ONLY."""
        self._ensure_open()
        forbidden = find_forbidden_pii_keys(payload)
        if forbidden:
            raise ValueError(
                f"coach() only accepts planning gap codes and language; disallowed fields supplied: {', '.join(forbidden)}"
            )
        lang = _normalize_lang(payload.get("lang"))
        raw_gaps = payload.get("gapCodes") or payload.get("gaps") or []
        if not isinstance(raw_gaps, list):
            raise ValueError("gapCodes must be a list of planning gap code strings")
        gap_codes = [str(code).strip() for code in raw_gaps if str(code).strip()]
        questions = render_coach_questions(gap_codes, lang)
        self.observer.record_event(
            "saathi.coach",
            {
                "operation": "coach",
                "requestedLang": lang,
                "contentLang": lang,
                "answerMode": "template",
                "catalogRevision": self.catalog.revision,
            },
        )
        return {
            "contentLang": lang,
            "mode": "template",
            "questions": questions,
            "revision": self.catalog.revision,
            "notice": "Educational reflection prompts from approved templates. Do not enter personal contact details or meeting locations.",
        }

    def simplify(self, pdf_bytes: bytes, lang: str = "en") -> dict[str, Any]:
        """Extract and simplify a local emergency PDF (max 8 MiB, 12 pages)."""
        self._ensure_open()
        result = self.pdf_simplifier.simplify(pdf_bytes, lang=lang)
        self.observer.record_event(
            "saathi.simplify",
            {
                "operation": "simplify",
                "requestedLang": _normalize_lang(lang),
                "contentLang": result.get("contentLang", "en"),
                "answerMode": result.get("status", "unknown"),
                "catalogRevision": self.catalog.revision,
            },
        )
        return result

    def scan(
        self,
        image_bytes: bytes,
        allowed_items: list[Any],
        lang: str = "en",
    ) -> dict[str, Any]:
        """Optionally scan an emergency kit image locally against allowed checklist IDs."""
        self._ensure_open()
        result = self.kit_scanner.scan(image_bytes, allowed_items=allowed_items, lang=lang)
        self.observer.record_event(
            "saathi.scan",
            {
                "operation": "scan",
                "requestedLang": _normalize_lang(lang),
                "contentLang": result.get("contentLang", "en"),
                "answerMode": result.get("status", "VISION_UNAVAILABLE"),
                "catalogRevision": self.catalog.revision,
            },
        )
        return result

    def health(self) -> dict[str, Any]:
        """Return non-secret operational health summary for backend diagnostics."""
        return {
            "status": "closed" if self._closed else "ok",
            "catalog": self.catalog.coverage_summary(),
            "retrieval": self.retriever.status(),
            "groq": self.groq.check_availability(verify_model=False),
            "ocr": ocr_capability_status(self.settings.enable_ocr),
            "vision": self.kit_scanner.status(),
            "langfuse": self.observer.status(),
        }

    def close(self) -> None:
        """Release provider and telemetry resources cleanly (idempotent)."""
        if self._closed:
            return
        self.observer.close()
        self.groq.close()
        self._closed = True
