"""FAISS index manifest definition and validation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IndexManifest(BaseModel):
    """Tracks provenance and version compatibility for a built retrieval index."""

    model_config = ConfigDict(extra="forbid")

    backend: Literal["faiss", "lexical_only"]
    embeddingModelId: str
    embeddingRevision: str
    vectorDimensions: int = Field(ge=0)
    catalogRevision: str
    chunkCount: int = Field(ge=0)
    preprocessingVersion: str
    metadataChecksum: str
    builtAtUtc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(self.model_dump(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> IndexManifest:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls.model_validate(raw)

    def matches(
        self,
        *,
        catalog_revision: str,
        metadata_checksum: str,
        preprocessing_version: str,
        embedding_model_id: str | None = None,
        embedding_revision: str | None = None,
    ) -> bool:
        if self.catalogRevision != catalog_revision:
            return False
        if self.metadataChecksum != metadata_checksum:
            return False
        if self.preprocessingVersion != preprocessing_version:
            return False
        if self.backend == "faiss" and embedding_model_id is not None:
            if self.embeddingModelId != embedding_model_id:
                return False
        if self.backend == "faiss" and embedding_revision is not None:
            if self.embeddingRevision != embedding_revision:
                return False
        return True
