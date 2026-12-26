"""Misinformation claim verification endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from saathi_api.dependencies import get_catalog, get_engine, get_executor, require_csrf
from saathi_api.schemas.features import ClaimCheckRequest, ClaimCheckResponse, ClaimEvidence
from saathi_api.services.catalog import CatalogService
from saathi_api.services.executor import BoundedExecutor
from saathi_api.utils.common import redact_pii, utc_iso

router = APIRouter(prefix="/claims", tags=["claims"])

_VALID_VERDICTS = {"supported", "contradicted", "unverified", "outdated", "insufficient"}


def _normalize_evidence(raw_evidence: Any, default_source_id: str) -> list[ClaimEvidence]:
    items: list[ClaimEvidence] = []
    if not isinstance(raw_evidence, list):
        return items
    for ev in raw_evidence:
        if isinstance(ev, dict):
            sids = ev.get("sourceIds") or []
            src_id = str(ev.get("sourceId") or (sids[0] if sids else default_source_id))
            section = str(ev.get("section") or ev.get("id") or "Approved guidance")
            summary = str(ev.get("summary") or ev.get("text") or "").strip()
            if summary:
                items.append(ClaimEvidence(sourceId=src_id, section=section, summary=summary))
        elif isinstance(ev, str) and ev.strip():
            items.append(
                ClaimEvidence(
                    sourceId=default_source_id,
                    section="Approved guidance",
                    summary=ev.strip(),
                )
            )
    return items


@router.post("/check", response_model=ClaimCheckResponse, dependencies=[Depends(require_csrf)])
async def check_claim(
    payload: ClaimCheckRequest,
    engine: Any | None = Depends(get_engine),
    catalog: CatalogService = Depends(get_catalog),
    executor: BoundedExecutor = Depends(get_executor),
) -> ClaimCheckResponse:
    """Verify a disaster-related claim against approved official guidance."""
    guide = catalog.get_guide(payload.hazard, payload.locationId, payload.lang)
    default_source_ids = [s["id"] for s in guide.get("sources", []) if isinstance(s, dict) and s.get("id")]
    default_sid = default_source_ids[0] if default_source_ids else ""

    if engine is not None:
        try:
            raw = await executor.run(
                engine.check_claim,
                {
                    "claim": redact_pii(payload.claim),
                    "hazard": payload.hazard,
                    "locationId": payload.locationId,
                    "lang": payload.lang,
                },
            )
            if isinstance(raw, dict):
                verdict = str(raw.get("verdict", "insufficient"))
                if verdict not in _VALID_VERDICTS:
                    verdict = "insufficient"
                raw_sources = [
                    s["id"] if isinstance(s, dict) and "id" in s else str(s)
                    for s in raw.get("sources", [])
                ]
                valid_ids = catalog.filter_valid_source_ids(raw_sources)
                evidence = _normalize_evidence(raw.get("evidence", []), valid_ids[0] if valid_ids else default_sid)
                return ClaimCheckResponse(
                    verdict=verdict,  # type: ignore[arg-type]
                    explanation=str(raw.get("explanation") or ""),
                    evidence=evidence,
                    sources=catalog.resolve_sources(valid_ids or default_source_ids),
                    checkedAt=utc_iso(),
                    contentLang=str(raw.get("contentLang") or guide["contentLang"]),
                    notice=str(raw.get("notice") or ""),
                )
        except Exception:
            pass

    fallback_ev = [
        ClaimEvidence(
            sourceId=(step.get("sourceIds") or [default_sid])[0] if isinstance(step, dict) else default_sid,
            section="During the disaster",
            summary=str(step.get("text", "")),
        )
        for step in guide.get("during", [])[:2]
        if isinstance(step, dict) and step.get("text")
    ]
    return ClaimCheckResponse(
        verdict="insufficient",
        explanation="Unable to verify this claim automatically right now. Refer to official NDMA/IMD advisories.",
        evidence=fallback_ev,
        sources=catalog.resolve_sources(default_source_ids),
        checkedAt=utc_iso(),
        contentLang=guide["contentLang"],
        notice="AI claim verifier is unavailable; showing related official guidance.",
    )
