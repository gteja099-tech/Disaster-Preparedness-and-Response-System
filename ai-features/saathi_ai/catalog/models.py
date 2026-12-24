"""Catalog domain models and schema validation for Saathi AI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

HazardType = Literal[
    "flood",
    "cyclone",
    "earthquake",
    "fire",
    "landslide",
    "severe_storm",
]

StageType = Literal[
    "before",
    "during",
    "after",
    "evacuation",
    "firstAid",
    "supplies",
    "general",
]

LangCode = Literal["en", "hi", "te"]

LocationId = Literal["IN-AP-VSKP", "IN-TS-HYD", "IN-GENERAL"]

AppliesToTag = Literal[
    "all",
    "child",
    "olderAdult",
    "mobility",
    "medication",
    "pet",
]

ALLOWED_HAZARDS: tuple[str, ...] = (
    "flood",
    "cyclone",
    "earthquake",
    "fire",
    "landslide",
    "severe_storm",
)
ALLOWED_LANGS: tuple[str, ...] = ("en", "hi", "te")
ALLOWED_LOCATIONS: tuple[str, ...] = ("IN-AP-VSKP", "IN-TS-HYD", "IN-GENERAL")
ALLOWED_APPLIES_TO: tuple[str, ...] = (
    "all",
    "child",
    "olderAdult",
    "mobility",
    "medication",
    "pet",
)


class SourceRef(BaseModel):
    """Source entry embedded inside each release catalog guide."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    publisher: str = Field(min_length=1)
    title: str = Field(min_length=1)
    url: str = Field(min_length=1)
    section: str = Field(min_length=1)
    checkedOn: str = Field(min_length=10)
    language: str = Field(min_length=2)

    @field_validator("url")
    @classmethod
    def _must_be_https_or_http(cls, value: str) -> str:
        if not (value.startswith("https://") or value.startswith("http://")):
            raise ValueError(f"Source URL must be http(s): {value}")
        return value


class SourceRecord(BaseModel):
    """Full authoritative source metadata tracked in content/sources/registry.json."""

    model_config = ConfigDict(extra="forbid")

    sourceId: str = Field(min_length=1)
    publisher: str = Field(min_length=1)
    title: str = Field(min_length=1)
    url: str = Field(min_length=1)
    section: str = Field(min_length=1)
    disasterCategories: list[HazardType] = Field(min_length=1)
    disasterStages: list[StageType] = Field(min_length=1)
    language: LangCode
    geographicScope: str = Field(min_length=1)
    publicationDate: str | None = None
    checkedOn: str = Field(min_length=10)
    reviewState: Literal["approved", "draft_unreviewed", "retired"]
    documentRevision: str = Field(min_length=1)
    notes: str = ""


class SafetyFact(BaseModel):
    """Single source-grounded preparedness or safety instruction."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    sourceIds: list[str] = Field(min_length=1)


class SupplyItem(BaseModel):
    """Emergency supply checklist item with household applicability tags."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    note: str = Field(min_length=1)
    appliesTo: list[AppliesToTag] = Field(min_length=1)
    sourceIds: list[str] = Field(min_length=1)


class Guide(BaseModel):
    """Verified hazard guide entry inside catalog.v1.json."""

    model_config = ConfigDict(extra="forbid")

    hazard: HazardType
    locationId: LocationId
    requestedLang: LangCode
    contentLang: LangCode
    revision: str = Field(min_length=1)
    title: str = Field(min_length=1)
    before: list[SafetyFact] = Field(default_factory=list)
    during: list[SafetyFact] = Field(default_factory=list)
    after: list[SafetyFact] = Field(default_factory=list)
    evacuation: list[SafetyFact] = Field(default_factory=list)
    firstAid: list[SafetyFact] = Field(default_factory=list)
    supplies: list[SupplyItem] = Field(default_factory=list)
    sources: list[SourceRef] = Field(min_length=1)
    notice: str = ""

    def iter_facts(self) -> list[tuple[str, SafetyFact]]:
        """Return all (stage, SafetyFact) pairs in deterministic order."""
        pairs: list[tuple[str, SafetyFact]] = []
        for stage in ("before", "during", "after", "evacuation", "firstAid"):
            for fact in getattr(self, stage):
                pairs.append((stage, fact))
        return pairs

    def source_map(self) -> dict[str, SourceRef]:
        return {src.id: src for src in self.sources}


class DirectoryContact(BaseModel):
    """Verified official emergency contact or portal."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    number: str | None = None
    url: str | None = None
    scope: str = Field(min_length=1)
    sourceIds: list[str] = Field(min_length=1)


class LocationDirectory(BaseModel):
    """Verified emergency directory for a geographic location identifier."""

    model_config = ConfigDict(extra="forbid")

    locationId: LocationId
    displayName: str = Field(min_length=1)
    fallbackToNational: bool = False
    contacts: list[DirectoryContact] = Field(min_length=1)
    sources: list[SourceRef] = Field(min_length=1)
    notice: str = ""


class Catalog(BaseModel):
    """Top-level release catalog structure for catalog.v1.json."""

    model_config = ConfigDict(extra="forbid")

    revision: str = Field(min_length=1)
    guides: list[Guide] = Field(min_length=1)
    directories: list[LocationDirectory] = Field(min_length=1)
