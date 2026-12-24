"""Section-aware chunking for verified disaster preparedness guides."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from saathi_ai.catalog.loader import CatalogStore
from saathi_ai.embeddings.preprocess import (
    PREPROCESSING_VERSION,
    has_negation,
    normalize_for_embedding,
    normalize_text,
)


class KnowledgeChunk(BaseModel):
    """Atomic, source-grounded chunk stored in the FAISS index and metadata map."""

    model_config = ConfigDict(extra="forbid")

    chunkId: str
    itemKind: str = Field(description="fact | supply | contact")
    itemId: str
    hazard: str
    locationId: str
    stage: str
    contentLang: str
    title: str
    text: str
    embedText: str
    sourceIds: list[str]
    catalogRevision: str
    preprocessingVersion: str = PREPROCESSING_VERSION
    hasNegation: bool = False
    appliesTo: list[str] = Field(default_factory=list)


def build_chunks_from_catalog(
    store: CatalogStore,
    preprocessing_version: str = PREPROCESSING_VERSION,
) -> list[KnowledgeChunk]:
    """Build section-aware chunks without splitting actions from conditions or warnings.

    Only approved facts, supplies, and verified directory contacts from the
    release catalog enter the official retrieval index.
    """
    chunks: list[KnowledgeChunk] = []

    for guide in store.catalog.guides:
        # 1. Safety facts (each fact is kept intact so negations/quantities/warnings stay together).
        for stage, fact in guide.iter_facts():
            approved_sids = [sid for sid in fact.sourceIds if store.is_source_approved(sid)]
            if not approved_sids:
                continue
            text = normalize_text(fact.text)
            heading = f"{guide.hazard.replace('_', ' ')} {stage} ({guide.locationId})"
            chunks.append(
                KnowledgeChunk(
                    chunkId=f"chk:{fact.id}",
                    itemKind="fact",
                    itemId=fact.id,
                    hazard=guide.hazard,
                    locationId=guide.locationId,
                    stage=stage,
                    contentLang=guide.contentLang,
                    title=guide.title,
                    text=text,
                    embedText=normalize_for_embedding(text, heading=heading),
                    sourceIds=approved_sids,
                    catalogRevision=store.revision,
                    preprocessingVersion=preprocessing_version,
                    hasNegation=has_negation(text),
                )
            )

        # 2. Emergency supply items (kept paired with their safety note and applicability tags).
        for item in guide.supplies:
            approved_sids = [sid for sid in item.sourceIds if store.is_source_approved(sid)]
            if not approved_sids:
                continue
            combined = f"{item.label}: {item.note}"
            if item.appliesTo and item.appliesTo != ["all"]:
                combined = f"{combined} (Applies to: {', '.join(item.appliesTo)})"
            text = normalize_text(combined)
            heading = f"{guide.hazard.replace('_', ' ')} supplies ({guide.locationId})"
            chunks.append(
                KnowledgeChunk(
                    chunkId=f"chk:{guide.locationId}:{guide.hazard}:{item.id}",
                    itemKind="supply",
                    itemId=item.id,
                    hazard=guide.hazard,
                    locationId=guide.locationId,
                    stage="supplies",
                    contentLang=guide.contentLang,
                    title=guide.title,
                    text=text,
                    embedText=normalize_for_embedding(text, heading=heading),
                    sourceIds=approved_sids,
                    catalogRevision=store.revision,
                    preprocessingVersion=preprocessing_version,
                    hasNegation=has_negation(text),
                    appliesTo=list(item.appliesTo),
                )
            )

    # 3. Official emergency directory entries (available across all hazards for the location).
    for directory in store.catalog.directories:
        for contact in directory.contacts:
            approved_sids = [sid for sid in contact.sourceIds if store.is_source_approved(sid)]
            if not approved_sids:
                continue
            details: list[str] = [contact.label]
            if contact.number:
                details.append(f"Helpline: {contact.number}")
            if contact.url:
                details.append(f"Official portal: {contact.url}")
            text = normalize_text(" | ".join(details))
            heading = f"official emergency helpline {directory.displayName} ({directory.locationId})"
            chunks.append(
                KnowledgeChunk(
                    chunkId=f"chk:dir:{directory.locationId}:{contact.id}",
                    itemKind="contact",
                    itemId=contact.id,
                    hazard="general",
                    locationId=directory.locationId,
                    stage="general",
                    contentLang="en",
                    title=directory.displayName,
                    text=text,
                    embedText=normalize_for_embedding(text, heading=heading),
                    sourceIds=approved_sids,
                    catalogRevision=store.revision,
                    preprocessingVersion=preprocessing_version,
                    hasNegation=False,
                )
            )

    return chunks


def compute_metadata_checksum(chunks: list[KnowledgeChunk]) -> str:
    """Compute a deterministic SHA-256 checksum over chunk metadata and text."""
    digest = hashlib.sha256()
    for chunk in sorted(chunks, key=lambda c: c.chunkId):
        payload = json.dumps(chunk.model_dump(), sort_keys=True, ensure_ascii=False)
        digest.update(payload.encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def chunk_to_dict(chunk: KnowledgeChunk) -> dict[str, Any]:
    return chunk.model_dump()
