"""Schemas for AI chat, uploads, drills, inventory, budget, claims, and health."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from saathi_api.schemas.plans import HazardType, LanguageType, LocationType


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


class ClaimCheckResponse(BaseModel):
    verdict: Literal["supported", "contradicted", "unverified", "outdated", "insufficient"]
    explanation: str
    evidence: list[str] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    checkedAt: str
    contentLang: str
    notice: str = ""


class DrillCreateRequest(BaseModel):
    scenario: Literal["network", "contact", "place"]


class InventoryPutRequest(BaseModel):
    version: int = Field(default=1, ge=1)
    ownedUnits: int = Field(..., ge=0, le=10000)
    neededUnits: int = Field(..., ge=0, le=10000)
    unitPricePaise: int | None = Field(default=None, ge=0, le=100_000_000)
    priority: int = Field(default=2, ge=1, le=5)
    expiryDate: str | None = Field(default=None, max_length=32)


class BudgetRequest(BaseModel):
    budgetPaise: int = Field(..., ge=0, le=1_000_000_000)


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unavailable"]
    database: Literal["ok", "degraded", "unavailable"]
    ai: Literal["ok", "degraded", "unavailable"]
    content: Literal["ok", "degraded", "unavailable"]
    alerts: Literal["ok", "degraded", "unavailable"]
