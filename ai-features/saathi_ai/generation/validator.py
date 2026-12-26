"""Claim, citation, phone-number, and medical-boundary validator for AI outputs."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from saathi_ai.catalog.loader import CatalogStore
    from saathi_ai.retrieval.faiss_store import RetrievedChunk

_PHONE_NUM_RE = re.compile(r"\b(?:\+?\d{2,4}[-\s]?\d{6,8}|1800-\d{4}-\d{4}|1\d{2,3}|155333)\b")
_DOSAGE_RE = re.compile(
    r"\b\d+\s*(mg|ml|mcg|tablets?|capsules?|pills?|drops?)\b|\bevery\s+\d+\s+hours?\b",
    re.I,
)
_KNOWN_SAFE_NUMBERS: frozenset[str] = frozenset(
    {"112", "101", "108", "100", "1070", "1077", "1078", "1902", "155333", "1800-4250-0009"}
)


def _allowed_numbers_from_hits(hits: list[RetrievedChunk]) -> set[str]:
    allowed = set(_KNOWN_SAFE_NUMBERS)
    for hit in hits:
        for num in _PHONE_NUM_RE.findall(hit.chunk.text):
            allowed.add(num)
    return allowed


def validate_generated_rag(
    generated: dict[str, Any],
    *,
    hits: list[RetrievedChunk],
    catalog_store: CatalogStore,
) -> tuple[bool, dict[str, Any], str]:
    """Validate structured Groq output against retrieved approved evidence.

    Returns:
        (is_valid, normalized_payload, reason)
    """
    if not isinstance(generated, dict):
        return False, {}, "not_a_dict"

    if generated.get("supported") is False:
        return True, {"supported": False, "answer": "", "claims": [], "notice": str(generated.get("notice", ""))}, "model_abstained"

    raw_answer = str(generated.get("answer") or "").strip()
    raw_claims = generated.get("claims")
    if not raw_answer or not isinstance(raw_claims, list) or len(raw_claims) == 0:
        return False, {}, "missing_answer_or_claims"

    # Build lookup of allowed retrieved chunks and source IDs.
    retrieved_by_item: dict[str, RetrievedChunk] = {h.chunk.itemId: h for h in hits}
    retrieved_source_ids: set[str] = set()
    for h in hits:
        retrieved_source_ids.update(h.chunk.sourceIds)

    # Check for disallowed medication dosage advice.
    if _DOSAGE_RE.search(raw_answer):
        return False, {}, "medical_dosage_detected"

    # Check that no unverified phone numbers were invented.
    allowed_numbers = _allowed_numbers_from_hits(hits)
    for found_num in _PHONE_NUM_RE.findall(raw_answer):
        if found_num not in allowed_numbers:
            return False, {}, f"unverified_phone_number:{found_num}"

    verified_claims: list[dict[str, Any]] = []
    used_source_ids: list[str] = []

    for claim in raw_claims:
        if not isinstance(claim, dict):
            return False, {}, "malformed_claim"
        claim_id = str(claim.get("id") or "").strip()
        source_ids = claim.get("sourceIds")
        if not isinstance(source_ids, list) or len(source_ids) == 0:
            return False, {}, "claim_missing_source_ids"

        # Every cited source ID must exist in retrieved evidence AND be approved in registry.
        clean_sids: list[str] = []
        for sid in source_ids:
            sid_str = str(sid).strip()
            if sid_str not in retrieved_source_ids or not catalog_store.is_source_approved(sid_str):
                return False, {}, f"invalid_source_id:{sid_str}"
            clean_sids.append(sid_str)

        # Reconstruct safety-critical claim text from approved catalog fact whenever available.
        fact_match = catalog_store.get_fact(claim_id)
        if fact_match is not None:
            _, _, approved_fact = fact_match
            verified_claims.append(
                {
                    "id": approved_fact.id,
                    "text": approved_fact.text,
                    "sourceIds": [
                        sid for sid in approved_fact.sourceIds if catalog_store.is_source_approved(sid)
                    ],
                }
            )
            used_source_ids.extend(approved_fact.sourceIds)
        elif claim_id in retrieved_by_item:
            chunk = retrieved_by_item[claim_id].chunk
            verified_claims.append(
                {
                    "id": chunk.itemId,
                    "text": chunk.text,
                    "sourceIds": [
                        sid for sid in chunk.sourceIds if catalog_store.is_source_approved(sid)
                    ],
                }
            )
            used_source_ids.extend(chunk.sourceIds)
        else:
            return False, {}, f"unknown_claim_id:{claim_id}"

    if not verified_claims:
        return False, {}, "no_verified_claims"

    return (
        True,
        {
            "supported": True,
            "answer": raw_answer,
            "claims": verified_claims,
            "sourceIds": list(dict.fromkeys(used_source_ids)),
            "notice": str(generated.get("notice") or "").strip(),
        },
        "ok",
    )


def build_extractive_claims(
    hits: list[RetrievedChunk],
    catalog_store: CatalogStore,
    *,
    max_claims: int = 5,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Construct verified claims strictly from approved catalog items."""
    claims: list[dict[str, Any]] = []
    source_ids: list[str] = []
    seen_ids: set[str] = set()

    for hit in hits:
        item_id = hit.chunk.itemId
        if item_id in seen_ids:
            continue
        approved_sids = [
            sid for sid in hit.chunk.sourceIds if catalog_store.is_source_approved(sid)
        ]
        if not approved_sids:
            continue
        seen_ids.add(item_id)
        claims.append(
            {
                "id": item_id,
                "text": hit.chunk.text,
                "sourceIds": approved_sids,
            }
        )
        source_ids.extend(approved_sids)
        if len(claims) >= max_claims:
            break

    return claims, list(dict.fromkeys(source_ids))
