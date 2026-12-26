"""Family preparedness plan and checklist schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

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
    role: str = Field(default="", max_length=120)
    relationship: str = Field(default="", max_length=120)
    relation: str = Field(default="", max_length=120)
    phone: str = Field(..., min_length=1, max_length=40)
    isPrimary: bool | None = None
    outOfArea: bool | None = None

    @model_validator(mode="after")
    def _normalize_contact(self) -> ContactInput:
        merged_role = (self.role or self.relationship or self.relation or "").strip()
        self.role = merged_role
        self.relationship = merged_role
        self.relation = merged_role
        if self.isPrimary is None:
            self.isPrimary = False if self.outOfArea else True
        if self.outOfArea is None:
            self.outOfArea = not self.isPrimary
        return self


class PlanCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    hazard: HazardType
    locationId: LocationType = "IN-GENERAL"
    lang: LanguageType = "en"
    household: HouseholdInput = Field(default_factory=HouseholdInput)
    contacts: list[ContactInput] = Field(default_factory=list, max_length=25)
    meetingPoint: str = Field(default="", max_length=500)
    backupMeetingPoint: str = Field(default="", max_length=500)
    checkIn: str = Field(default="", max_length=200)
    channel: str = Field(default="sms", max_length=64)


class PlanUpdateRequest(BaseModel):
    version: int = Field(..., ge=1)
    input: dict[str, Any] = Field(default_factory=dict)
    confirmReset: bool = False


class ChecklistPatchRequest(BaseModel):
    done: bool
    version: int = Field(..., ge=1)


class PlanResponse(BaseModel):
    id: str
    title: str = ""
    version: int
    createdAt: str
    updatedAt: str
    input: dict[str, Any]
    guide: dict[str, Any]
    summary: str
    summaryMode: str
    reminders: list[str] = Field(default_factory=list)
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
