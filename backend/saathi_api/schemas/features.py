"""Schemas for AI chat, uploads, drills, inventory, budget, claims, and health."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from saathi_api.schemas.plans import HazardType, LanguageType, LocationType

ScenarioType = Literal["network", "contact", "place"]


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    hazard: HazardType = "flood"
    locationId: LocationType = "IN-GENERAL"
    lang: LanguageType = "en"
    allowCloud: bool = False


class ChatResponse(BaseModel):
    mode: Literal["generated", "extractive", "insufficient", "urgent"]
    contentLang: str
    answer: str
    claims: list[Any] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    notice: str = ""


class ClaimCheckRequest(BaseModel):
    claim: str = Field(..., min_length=3, max_length=2000)
    hazard: HazardType = "flood"
    locationId: LocationType = "IN-GENERAL"
    lang: LanguageType = "en"


class ClaimEvidence(BaseModel):
    sourceId: str = ""
    section: str = ""
    summary: str = ""


class ClaimCheckResponse(BaseModel):
    verdict: Literal["supported", "contradicted", "unverified", "outdated", "insufficient"]
    explanation: str
    evidence: list[ClaimEvidence] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    checkedAt: str
    contentLang: str
    notice: str = ""


class DrillCreateRequest(BaseModel):
    scenario: ScenarioType | None = None
    scenarios: list[ScenarioType] | None = None
    version: int | None = Field(default=None, ge=1)
    offlineAgreed: bool = False

    @model_validator(mode="after")
    def _normalize_scenarios(self) -> DrillCreateRequest:
        if not self.scenarios:
            if self.scenario:
                self.scenarios = [self.scenario]
            else:
                raise ValueError("Provide either 'scenario' or a non-empty 'scenarios' list.")
        else:
            # Preserve canonical order and deduplicate
            order = ("network", "contact", "place")
            chosen = set(self.scenarios)
            self.scenarios = [s for s in order if s in chosen]  # type: ignore[assignment]
        if not self.scenario and self.scenarios:
            self.scenario = self.scenarios[0]
        return self


class InventoryPutRequest(BaseModel):
    version: int | None = Field(default=None, ge=0)
    ownedUnits: int = Field(..., ge=0, le=10000)
    neededUnits: int = Field(..., ge=0, le=10000)
    unitPricePaise: int | None = Field(default=None, ge=0, le=100_000_000)
    priority: int | str = Field(default=2)
    expiryDate: str | None = Field(default=None, max_length=32)


class BudgetRequest(BaseModel):
    budgetPaise: int = Field(..., ge=0, le=1_000_000_000)


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unavailable"]
    database: Literal["ok", "degraded", "unavailable"]
    ai: Literal["ok", "degraded", "unavailable"]
    content: Literal["ok", "degraded", "unavailable"]
    alerts: Literal["ok", "degraded", "unavailable"]
