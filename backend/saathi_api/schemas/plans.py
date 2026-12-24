"""Family preparedness plan and checklist schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

HazardType = Literal["flood", "cyclone", "earthquake", "fire", "landslide", "severe_storm"]
LanguageType = Literal["en", "hi", "te"]
LocationType = Literal["IN-AP-VSKP", "IN-TS-HYD", "IN-GENERAL"]


class HouseholdInput(BaseModel):
    adults: int = Field(default=1, ge=1, le=50)
    children: int = Field(default=0, ge=0, le=50)
    olderAdults: int = Field(default=0, ge=0, le=50)
    mobilitySupport: bool = False
    medicationReminder: bool = False
    pets: int = Field(default=0, ge=0, le=20)


class ContactInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    relation: str = Field(default="", max_length=60)
    phone: str = Field(default="", max_length=30)
    outOfArea: bool = False


class PlanCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    hazard: HazardType
    locationId: LocationType = "IN-GENERAL"
    lang: LanguageType = "en"
    household: HouseholdInput = Field(default_factory=HouseholdInput)
    contacts: list[ContactInput] = Field(default_factory=list, max_length=20)
    meetingPoint: str = Field(default="", max_length=200)
    backupMeetingPoint: str = Field(default="", max_length=200)
    checkIn: str = Field(default="", max_length=120)
    channel: str = Field(default="sms", max_length=40)


class PlanUpdateRequest(BaseModel):
    version: int = Field(..., ge=1)
    input: dict[str, Any] = Field(default_factory=dict)
    confirmReset: bool = False


class ChecklistPatchRequest(BaseModel):
    done: bool
    version: int = Field(..., ge=1)


class PlanResponse(BaseModel):
    id: str
    version: int
    createdAt: str
    updatedAt: str
    input: dict[str, Any]
    guide: dict[str, Any]
    summary: str
    summaryMode: str
    checklist: list[dict[str, Any]]
    communication: dict[str, Any]
    messages: list[dict[str, Any]]
    doneCount: int
    totalCount: int


class PlanListResponse(BaseModel):
    items: list[PlanResponse]
    page: int
    size: int
    total: int
