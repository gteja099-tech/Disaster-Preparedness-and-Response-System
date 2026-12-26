"""REST and WebSocket endpoints for the Saathi Family Safety Network."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import secrets
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from saathi_api.dependencies import (
    get_current_user,
    get_executor,
    get_settings,
    get_store,
    require_csrf,
)
from saathi_api.exceptions import ApiError
from saathi_api.security import hash_token
from saathi_api.services.executor import BoundedExecutor
from saathi_api.services.facilities import EmergencyFacilitiesService
from saathi_api.services.geofence import approximate_lon_lat, validate_lon_lat
from saathi_api.services.realtime import FamilyRealtimeHub
from saathi_api.services.safety_engine import SafetyNetworkEngine
from saathi_api.services.sms import hash_phone, mask_phone, normalize_indian_phone, render_sms_template
from saathi_api.settings import Settings

logger = logging.getLogger("saathi_api.family_safety")

router = APIRouter(tags=["family-safety"])


def _safety(store: Any):
    repo = getattr(store, "safety", None)
    if repo is None:
        raise ApiError(503, "SAFETY_DB_UNAVAILABLE", "Family safety storage is unavailable.")
    return repo


def _hub(request: Request) -> FamilyRealtimeHub:
    return request.app.state.realtime_hub


def _engine(request: Request) -> SafetyNetworkEngine:
    return request.app.state.safety_engine


def _facilities(request: Request) -> EmergencyFacilitiesService:
    return request.app.state.facilities_service


def _require_active_member(repo: Any, family_id: str, user_id: str) -> dict[str, Any]:
    member = repo.get_membership(family_id, user_id)
    if not member or member.get("status") != "active":
        raise ApiError(403, "FORBIDDEN", "You are not an active member of this family group.")
    return member


def _require_admin_or_owner(repo: Any, family_id: str, user_id: str) -> dict[str, Any]:
    member = _require_active_member(repo, family_id, user_id)
    if member.get("role") not in {"owner", "admin"}:
        raise ApiError(403, "FORBIDDEN", "Administrator or owner permission is required.")
    return member


def _require_demo_enabled(settings: Settings) -> None:
    if settings.is_production or not settings.demo_mode_enabled:
        raise ApiError(403, "DEMO_DISABLED", "Simulation mode is disabled in production.")


def _duration_to_expiry(duration: str) -> datetime:
    now = datetime.now(timezone.utc)
    if duration == "15m":
        return now + timedelta(minutes=15)
    if duration == "1h":
        return now + timedelta(hours=1)
    if duration == "8h":
        return now + timedelta(hours=8)
    # "manual" capped safely to 24h session limit
    return now + timedelta(hours=24)


# ------------------------------------------------------------------ #
# Request Schemas
# ------------------------------------------------------------------ #
class CreateFamilyRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    requireApproval: bool = False
    displayName: str | None = Field(default=None, max_length=100)


class UpdateFamilyRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    requireApproval: bool | None = None


class CreateInviteRequest(BaseModel):
    role: Literal["member", "admin"] = "member"
    expiresInHours: int = Field(default=24, ge=1, le=168)
    singleUse: bool = True
    maxUses: int = Field(default=1, ge=1, le=10)


class JoinFamilyRequest(BaseModel):
    token: str = Field(min_length=16, max_length=200)
    displayName: str | None = Field(default=None, max_length=100)


class UpdateMemberRequest(BaseModel):
    displayName: str | None = Field(default=None, min_length=1, max_length=100)
    role: Literal["member", "admin"] | None = None
    status: Literal["active", "removed"] | None = None


class TransferOwnershipRequest(BaseModel):
    newOwnerUserId: str = Field(min_length=1, max_length=128)


class LocationShareRequest(BaseModel):
    familyIds: list[str] = Field(default_factory=list, max_length=20)
    precision: Literal["precise", "approximate"] = "approximate"
    duration: Literal["15m", "1h", "8h", "manual"] = "1h"
    paused: bool = False
    consentGranted: bool = False


class UpdateLocationRequest(BaseModel):
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    accuracyMeters: float | None = Field(default=None, ge=0, le=50000)


class SavedLocationRequest(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    areaName: str = Field(default="", max_length=120)
    district: str = Field(default="", max_length=100)
    monitoringEnabled: bool = True
    hazardTypes: list[str] = Field(default_factory=lambda: ["flood", "cyclone", "earthquake", "landslide", "severe_storm", "fire"])


class SavedLocationPatch(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=80)
    lon: float | None = Field(default=None, ge=-180, le=180)
    lat: float | None = Field(default=None, ge=-90, le=90)
    areaName: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=100)
    monitoringEnabled: bool | None = None
    hazardTypes: list[str] | None = None


class SosCreateRequest(BaseModel):
    familyIds: list[str] = Field(default_factory=list, max_length=20)
    message: str = Field(default="", max_length=500)
    lon: float | None = Field(default=None, ge=-180, le=180)
    lat: float | None = Field(default=None, ge=-90, le=90)
    accuracyMeters: float | None = Field(default=None, ge=0, le=50000)


class SosResolveRequest(BaseModel):
    status: Literal["resolved", "cancelled"] = "resolved"


class CheckinRequestBody(BaseModel):
    familyId: str
    targetUserId: str | None = None
    alertId: str | None = None


class CheckinRespondBody(BaseModel):
    familyId: str
    status: Literal["safe", "help_needed", "cannot_move", "contact_me"]
    note: str = Field(default="", max_length=300)
    alertId: str | None = None


class NotificationPrefsPatch(BaseModel):
    smsEnabled: bool | None = None
    phoneNumber: str | None = Field(default=None, max_length=24)
    verifyPhoneConfirm: bool | None = None
    language: Literal["en", "hi", "te"] | None = None
    shareWarningsWithFamily: bool | None = None
    familyRecipientIds: list[str] | None = None
    checkinEscalationEnabled: bool | None = None
    escalationDelayMinutes: int | None = Field(default=None, ge=5, le=240)
    categories: dict[str, bool] | None = None


class ConsentUpdateRequest(BaseModel):
    scope: Literal[
        "location_access",
        "family_location_share",
        "saved_location_monitoring",
        "sms_alerts",
        "family_warning_alerts",
        "sos_location_share",
    ]
    granted: bool


class DemoMoveMemberRequest(BaseModel):
    memberUserId: str
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)


class DemoCheckinRequest(BaseModel):
    memberUserId: str
    status: Literal["safe", "help_needed", "cannot_move", "contact_me"]
    note: str = Field(default="Demo confirmation", max_length=200)


class DemoSosRequest(BaseModel):
    memberUserId: str
    message: str = Field(default="Simulated assistance request — no real emergency", max_length=240)


# ------------------------------------------------------------------ #
# Family Groups & Invitations
# ------------------------------------------------------------------ #
@router.post("/families", status_code=201, dependencies=[Depends(require_csrf)])
async def create_family(
    body: CreateFamilyRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    display_name = body.displayName or user.get("name") or user["email"].split("@")[0]
    return await executor.run(
        repo.create_family,
        user["id"],
        display_name,
        body.name,
        require_approval=body.requireApproval,
        is_demo=False,
    )


@router.get("/families")
async def list_families(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    items = await executor.run(repo.list_user_families, user["id"], include_demo=False)
    return {"items": items}


@router.get("/families/{family_id}")
async def get_family(
    family_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    member = await executor.run(_require_active_member, repo, family_id, user["id"])
    group = await executor.run(repo.get_family, family_id)
    if not group:
        raise ApiError(404, "NOT_FOUND", "Family group not found.")
    is_admin = member["role"] in {"owner", "admin"}
    members = await executor.run(repo.list_family_members, family_id, include_pending=is_admin)
    invites = await executor.run(repo.list_invitations, family_id) if is_admin else []
    return {**group, "role": member["role"], "members": members, "invitations": invites}


@router.patch("/families/{family_id}", dependencies=[Depends(require_csrf)])
async def update_family(
    family_id: str,
    body: UpdateFamilyRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    await executor.run(_require_admin_or_owner, repo, family_id, user["id"])
    patch = body.model_dump(exclude_none=True)
    return await executor.run(repo.update_family, family_id, patch)


@router.delete("/families/{family_id}", dependencies=[Depends(require_csrf)])
async def delete_family(
    family_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    member = await executor.run(_require_active_member, repo, family_id, user["id"])
    if member["role"] != "owner":
        raise ApiError(403, "FORBIDDEN", "Only the family group owner can delete the group.")
    deleted = await executor.run(repo.delete_family, family_id)
    if not deleted:
        raise ApiError(404, "NOT_FOUND", "Family group not found.")
    return {"deleted": True, "familyId": family_id}


@router.post("/families/{family_id}/invites", status_code=201, dependencies=[Depends(require_csrf)])
async def create_invite(
    family_id: str,
    body: CreateInviteRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    await executor.run(_require_admin_or_owner, repo, family_id, user["id"])
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=body.expiresInHours)
    max_uses = 1 if body.singleUse else body.maxUses
    invite = await executor.run(
        repo.create_invitation,
        family_id,
        token_hash,
        user["id"],
        role=body.role,
        single_use=body.singleUse,
        max_uses=max_uses,
        expires_at=expires_at,
    )
    # Raw token is returned ONCE here; only its SHA-256 hash is stored in MongoDB.
    return {**invite, "token": raw_token}


@router.delete("/families/{family_id}/invites/{invite_id}", dependencies=[Depends(require_csrf)])
async def revoke_invite(
    family_id: str,
    invite_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    await executor.run(_require_admin_or_owner, repo, family_id, user["id"])
    ok = await executor.run(repo.revoke_invitation, family_id, invite_id)
    if not ok:
        raise ApiError(404, "NOT_FOUND", "Invitation not found.")
    return {"revoked": True, "inviteId": invite_id}


@router.post("/families/join", dependencies=[Depends(require_csrf)])
async def join_family(
    request: Request,
    body: JoinFamilyRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    token_hash = hash_token(body.token.strip())
    invite = await executor.run(repo.consume_invitation, token_hash)
    group = await executor.run(repo.get_family, invite["familyId"])
    if not group:
        raise ApiError(404, "NOT_FOUND", "Family group no longer exists.")
    display_name = body.displayName or user.get("name") or user["email"].split("@")[0]
    status = "pending" if group.get("requireApproval") else "active"
    membership = await executor.run(
        repo.upsert_membership,
        group["id"],
        user["id"],
        display_name,
        role=invite.get("role", "member"),
        status=status,
        is_demo=bool(group.get("isDemo", False)),
    )
    await _hub(request).broadcast(
        group["id"],
        "member_update",
        {"userId": user["id"], "displayName": display_name, "status": status},
    )
    return {"family": group, "membership": membership}


@router.get("/families/{family_id}/members")
async def list_members(
    family_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    member = await executor.run(_require_active_member, repo, family_id, user["id"])
    include_pending = member["role"] in {"owner", "admin"}
    items = await executor.run(repo.list_family_members, family_id, include_pending=include_pending)
    return {"items": items}


@router.patch("/families/{family_id}/members/{member_user_id}", dependencies=[Depends(require_csrf)])
async def update_member(
    family_id: str,
    member_user_id: str,
    body: UpdateMemberRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    actor = await executor.run(_require_active_member, repo, family_id, user["id"])
    patch: dict[str, Any] = {}
    if member_user_id == user["id"] and body.displayName:
        patch["displayName"] = body.displayName
    if body.role is not None or body.status is not None:
        if actor["role"] not in {"owner", "admin"}:
            raise ApiError(403, "FORBIDDEN", "Only owner or administrator can update member roles.")
        if body.role is not None:
            patch["role"] = body.role
        if body.status is not None:
            patch["status"] = body.status
    if not patch:
        raise ApiError(400, "INVALID_UPDATE", "No valid member changes provided.")
    return await executor.run(repo.update_membership, family_id, member_user_id, patch)


@router.delete("/families/{family_id}/members/{member_user_id}", dependencies=[Depends(require_csrf)])
async def remove_member(
    request: Request,
    family_id: str,
    member_user_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    actor = await executor.run(_require_active_member, repo, family_id, user["id"])
    is_self = member_user_id == user["id"]
    if not is_self and actor["role"] not in {"owner", "admin"}:
        raise ApiError(403, "FORBIDDEN", "You do not have permission to remove this member.")
    target = await executor.run(repo.get_membership, family_id, member_user_id)
    if not target:
        raise ApiError(404, "NOT_FOUND", "Member not found.")
    if target["role"] == "owner":
        raise ApiError(409, "OWNER_CANNOT_LEAVE", "Transfer group ownership before leaving or removing the owner.")
    await executor.run(repo.remove_member, family_id, member_user_id)
    await _hub(request).disconnect_user(family_id, member_user_id)
    await _hub(request).broadcast(family_id, "location_stopped", {"userId": member_user_id})
    return {"removed": True, "userId": member_user_id}


@router.post("/families/{family_id}/transfer", dependencies=[Depends(require_csrf)])
async def transfer_ownership(
    family_id: str,
    body: TransferOwnershipRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    actor = await executor.run(_require_active_member, repo, family_id, user["id"])
    if actor["role"] != "owner":
        raise ApiError(403, "FORBIDDEN", "Only the current owner can transfer ownership.")
    target = await executor.run(repo.get_membership, family_id, body.newOwnerUserId)
    if not target or target.get("status") != "active":
        raise ApiError(404, "NOT_FOUND", "Selected member is not active in this group.")
    await executor.run(repo.update_family, family_id, {"ownerId": body.newOwnerUserId})
    await executor.run(repo.update_membership, family_id, body.newOwnerUserId, {"role": "owner"})
    await executor.run(repo.update_membership, family_id, user["id"], {"role": "admin"})
    return {"transferred": True, "newOwnerUserId": body.newOwnerUserId}


# ------------------------------------------------------------------ #
# Real-Time Location Sharing (Opt-In, Individual Consent Only)
# ------------------------------------------------------------------ #
@router.get("/locations/me")
async def get_my_location_share(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    share = await executor.run(repo.get_location_share, user["id"], is_demo=False)
    loc = await executor.run(repo.get_current_location, user["id"], is_demo=False)
    return {"share": share, "location": loc}


@router.post("/locations/share", dependencies=[Depends(require_csrf)])
async def start_location_share(
    request: Request,
    body: LocationShareRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    if not body.consentGranted:
        raise ApiError(400, "CONSENT_REQUIRED", "Explicit location-sharing consent is required.")
    repo = _safety(store)
    # Verify caller actually belongs to every requested family group
    valid_family_ids: list[str] = []
    for fid in body.familyIds:
        mem = await executor.run(repo.get_membership, fid, user["id"])
        if mem and mem.get("status") == "active":
            valid_family_ids.append(fid)

    expires_at = _duration_to_expiry(body.duration)
    share = await executor.run(
        repo.set_location_share,
        user["id"],
        valid_family_ids,
        precision=body.precision,
        paused=body.paused,
        duration_mode=body.duration,
        expires_at=expires_at,
        is_demo=False,
    )
    await executor.run(
        repo.record_consent,
        user["id"],
        "family_location_share",
        True,
        {"familyCount": len(valid_family_ids), "precision": body.precision, "duration": body.duration},
    )
    if body.paused:
        for fid in valid_family_ids:
            await _hub(request).broadcast(fid, "location_stopped", {"userId": user["id"], "paused": True})
    return share


@router.patch("/locations/current", dependencies=[Depends(require_csrf)])
async def update_current_location(
    request: Request,
    body: UpdateLocationRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    share = await executor.run(repo.get_location_share, user["id"], is_demo=False)
    if not share:
        raise ApiError(403, "SHARING_DISABLED", "Enable location sharing with consent before sending updates.")
    if share.get("paused"):
        raise ApiError(409, "SHARING_PAUSED", "Location sharing is paused.")
    lon, lat = validate_lon_lat(body.lon, body.lat)
    if share.get("precision") == "approximate":
        lon, lat = approximate_lon_lat(lon, lat)

    loc = await executor.run(
        repo.upsert_current_location,
        user["id"],
        lon,
        lat,
        accuracy_meters=body.accuracyMeters,
        precision=share.get("precision", "approximate"),
        expires_at=share["expiresAt"],
        is_demo=False,
    )
    display_name = user.get("name") or user["email"].split("@")[0]
    for fid in share.get("familyIds") or []:
        await _hub(request).broadcast(
            fid,
            "location_update",
            {
                "userId": user["id"],
                "displayName": display_name,
                "lon": lon,
                "lat": lat,
                "accuracyMeters": body.accuracyMeters,
                "precision": share.get("precision", "approximate"),
                "updatedAt": loc["updatedAt"],
                "isDemo": False,
            },
        )
    # Run geofencing evaluation against active official alerts
    matches = await _engine(request).evaluate_point_against_alerts(
        store,
        user_id=user["id"],
        display_name=display_name,
        lon=lon,
        lat=lat,
        accuracy_meters=body.accuracyMeters,
        target_type="current",
        target_id="current",
    )
    return {"location": loc, "alertMatches": matches}


@router.delete("/locations/share", dependencies=[Depends(require_csrf)])
async def stop_location_share(
    request: Request,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    share = await executor.run(repo.get_location_share, user["id"], is_demo=False)
    fam_ids = (share or {}).get("familyIds") or []
    await executor.run(repo.stop_location_share, user["id"], is_demo=False)
    await executor.run(repo.record_consent, user["id"], "family_location_share", False, {})
    for fid in fam_ids:
        await _hub(request).broadcast(fid, "location_stopped", {"userId": user["id"]})
    return {"stopped": True}


@router.get("/families/{family_id}/locations")
async def get_family_locations(
    family_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    await executor.run(_require_active_member, repo, family_id, user["id"])
    items = await executor.run(repo.list_family_shared_locations, family_id)
    return {"items": items, "note": "Browser location updates pause when a page is closed or suspended."}


# ------------------------------------------------------------------ #
# Saved Location Monitoring
# ------------------------------------------------------------------ #
@router.post("/saved-locations", status_code=201, dependencies=[Depends(require_csrf)])
async def create_saved_location(
    request: Request,
    body: SavedLocationRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    validate_lon_lat(body.lon, body.lat)
    saved = await executor.run(repo.create_saved_location, user["id"], body.model_dump())
    matches = []
    if body.monitoringEnabled:
        matches = await _engine(request).evaluate_point_against_alerts(
            store,
            user_id=user["id"],
            display_name=user.get("name") or user["email"].split("@")[0],
            lon=body.lon,
            lat=body.lat,
            target_type="saved",
            target_id=saved["id"],
            label=saved["label"],
            district_hint=body.district or body.areaName,
        )
    return {**saved, "activeMatches": matches}


@router.get("/saved-locations")
async def list_saved_locations(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    items = await executor.run(repo.list_saved_locations, user["id"], include_demo=False)
    return {"items": items}


@router.patch("/saved-locations/{loc_id}", dependencies=[Depends(require_csrf)])
async def update_saved_location(
    loc_id: str,
    body: SavedLocationPatch,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    return await executor.run(repo.update_saved_location, user["id"], loc_id, body.model_dump(exclude_none=True))


@router.delete("/saved-locations/{loc_id}", dependencies=[Depends(require_csrf)])
async def delete_saved_location(
    loc_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    ok = await executor.run(repo.delete_saved_location, user["id"], loc_id)
    if not ok:
        raise ApiError(404, "NOT_FOUND", "Saved location not found.")
    return {"deleted": True, "id": loc_id}


# ------------------------------------------------------------------ #
# Disaster Monitoring & Nearby Emergency Facilities
# ------------------------------------------------------------------ #
@router.get("/alerts/current")
async def get_current_official_alerts(
    request: Request,
    includeDemo: bool = Query(default=False),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    repo = _safety(store)
    eng = _engine(request)
    allow_demo = includeDemo and not settings.is_production and settings.demo_mode_enabled
    items = await executor.run(repo.list_active_alerts, include_demo=allow_demo)
    sync_status = eng.last_alert_sync_status
    if sync_status == "idle" and settings.sachet_enabled:
        status = "unavailable"
    elif sync_status in {"ok", "not_modified"}:
        status = "ok"
    else:
        status = "unavailable"
    return {
        "status": status,
        "items": items,
        "source": "NDMA SACHET (CAP v1.2)",
        "sourceUrl": "https://sachet.ndma.gov.in/",
        "lastRetrievedAt": eng.last_alert_sync_at,
        "message": (
            None
            if status == "ok"
            else "Official alert information is currently unavailable. Check sachet.ndma.gov.in directly; absence of alerts never guarantees safety."
        ),
    }


@router.post("/alerts/refresh", dependencies=[Depends(require_csrf)])
async def refresh_official_alerts(
    request: Request,
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    return await _engine(request).sync_sachet_alerts(store)


@router.get("/alerts/nearby")
async def get_nearby_alerts(
    request: Request,
    lon: float = Query(ge=-180, le=180),
    lat: float = Query(ge=-90, le=90),
    district: str | None = Query(default=None),
    includeDemo: bool = Query(default=False),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    from saathi_api.services.geofence import find_matching_alerts

    repo = _safety(store)
    allow_demo = includeDemo and not settings.is_production and settings.demo_mode_enabled
    alerts = await executor.run(repo.list_active_alerts, include_demo=allow_demo)
    matches = find_matching_alerts(lon, lat, alerts, district_hint=district)
    return {
        "status": "ok" if _engine(request).last_alert_sync_status in {"ok", "not_modified"} or allow_demo else "unavailable",
        "matches": [
            {
                "alert": m["alert"],
                "matchLevel": m["matchLevel"],
                "uncertain": m["uncertain"],
                "distanceMeters": m["distanceMeters"],
            }
            for m in matches
        ],
    }


@router.get("/alerts/{alert_id}/precautions")
async def get_alert_precautions(
    request: Request,
    alert_id: str,
    lang: Literal["en", "hi", "te"] = Query(default="en"),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    alert = await executor.run(repo.get_alert, alert_id)
    if not alert:
        raise ApiError(404, "NOT_FOUND", "Alert not found.")
    user = getattr(request.state, "user", None)
    plan = None
    if user:
        plans_res = await executor.run(store.list_plans, user["id"], 1, 1)
        items = plans_res.get("items") or []
        if items:
            plan = items[0]
    return _engine(request).build_alert_precautions(alert, plan=plan, lang=lang)


@router.get("/emergency-facilities")
async def get_emergency_facilities(
    request: Request,
    lon: float = Query(ge=-180, le=180),
    lat: float = Query(ge=-90, le=90),
    radiusMeters: int = Query(default=5000, ge=500, le=15000),
    facilityType: str | None = Query(default=None),
) -> dict[str, Any]:
    return await _facilities(request).find_nearby(
        lon=lon,
        lat=lat,
        radius_meters=radiusMeters,
        facility_type=facilityType,
    )


# ------------------------------------------------------------------ #
# One-Tap SOS Assistance
# ------------------------------------------------------------------ #
@router.post("/sos", status_code=201, dependencies=[Depends(require_csrf)])
async def trigger_sos(
    request: Request,
    body: SosCreateRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    fams = await executor.run(repo.list_user_families, user["id"], include_demo=False)
    my_fam_ids = {f["id"] for f in fams}
    target_fams = [fid for fid in body.familyIds if fid in my_fam_ids] if body.familyIds else list(my_fam_ids)

    display_name = user.get("name") or user["email"].split("@")[0]
    event = await executor.run(
        repo.create_sos_event,
        {
            "requesterId": user["id"],
            "requesterName": display_name,
            "familyIds": target_fams,
            "message": body.message,
            "lon": body.lon,
            "lat": body.lat,
            "accuracyMeters": body.accuracyMeters,
            "notificationStatus": "in_app_broadcast" if target_fams else "no_family_members",
            "isDemo": False,
        },
    )
    eng = _engine(request)
    for fid in target_fams:
        members = await executor.run(repo.list_family_members, fid)
        for mem in members:
            if mem["userId"] == user["id"]:
                continue
            await executor.run(
                repo.add_notification,
                {
                    "userId": mem["userId"],
                    "familyId": fid,
                    "category": "family_sos",
                    "title": f"SOS Assistance Request — {display_name}",
                    "body": f"{display_name} requested assistance. {body.message or 'Please respond immediately.'} (Family alert only — does not contact 112.)",
                    "severity": "extreme",
                    "metadata": {"sosId": event["id"]},
                },
            )
            msg = render_sms_template("family_sos", "en", {"member": display_name, "note": body.message or "Urgent help requested"})
            await executor.run(
                repo.enqueue_outbox,
                {
                    "dedupeKey": f"sos:{event['id']}:{mem['userId']}",
                    "userId": mem["userId"],
                    "category": "family_sos",
                    "channel": "sms",
                    "provider": eng.sms.provider,
                    "status": "demo_only" if not eng.sms.is_live_configured else "queued",
                    "recipientMasked": "Family contact",
                    "message": msg,
                },
            )
        await _hub(request).broadcast(fid, "sos_event", event)
    return {
        **event,
        "disclaimer": "Family SOS notifications do not automatically contact police, ambulance, or rescue agencies. Call 112 directly in immediate danger.",
    }


@router.get("/sos/active")
async def list_active_sos(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    fams = await executor.run(repo.list_user_families, user["id"], include_demo=True)
    fam_ids = [f["id"] for f in fams]
    items = await executor.run(repo.list_active_sos_for_user, user["id"], fam_ids)
    return {"items": items}


@router.post("/sos/{sos_id}/acknowledge", dependencies=[Depends(require_csrf)])
async def ack_sos(
    request: Request,
    sos_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    event = await executor.run(repo.get_sos_event, sos_id)
    if not event:
        raise ApiError(404, "NOT_FOUND", "SOS event not found.")
    authorized = event["requesterId"] == user["id"]
    if not authorized:
        for fid in event.get("familyIds") or []:
            mem = await executor.run(repo.get_membership, fid, user["id"])
            if mem and mem.get("status") == "active":
                authorized = True
                break
    if not authorized:
        raise ApiError(403, "FORBIDDEN", "Not authorized to acknowledge this SOS event.")
    display_name = user.get("name") or user["email"].split("@")[0]
    updated = await executor.run(repo.acknowledge_sos, sos_id, user["id"], display_name)
    for fid in updated.get("familyIds") or []:
        await _hub(request).broadcast(fid, "sos_ack", updated)
    return updated


@router.post("/sos/{sos_id}/resolve", dependencies=[Depends(require_csrf)])
async def resolve_sos(
    request: Request,
    sos_id: str,
    body: SosResolveRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    event = await executor.run(repo.get_sos_event, sos_id)
    if not event:
        raise ApiError(404, "NOT_FOUND", "SOS event not found.")
    if event["requesterId"] != user["id"]:
        raise ApiError(403, "FORBIDDEN", "Only the requesting member can resolve or cancel their SOS.")
    updated = await executor.run(repo.resolve_sos, sos_id, body.status)
    for fid in updated.get("familyIds") or []:
        await _hub(request).broadcast(fid, "sos_resolved", updated)
    return updated


# ------------------------------------------------------------------ #
# Smart Family Safety Check-In
# ------------------------------------------------------------------ #
@router.post("/checkins/request", status_code=201, dependencies=[Depends(require_csrf)])
async def request_checkin(
    request: Request,
    body: CheckinRequestBody,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    await executor.run(_require_active_member, repo, body.familyId, user["id"])
    members = await executor.run(repo.list_family_members, body.familyId)
    targets = [m for m in members if m["userId"] != user["id"]]
    if body.targetUserId:
        targets = [m for m in targets if m["userId"] == body.targetUserId]
    requester_name = user.get("name") or user["email"].split("@")[0]
    created: list[dict[str, Any]] = []
    for m in targets:
        ci = await executor.run(
            repo.create_checkin,
            {
                "familyId": body.familyId,
                "userId": m["userId"],
                "displayName": m.get("displayName", "Member"),
                "requestedBy": user["id"],
                "alertId": body.alertId,
                "status": "awaiting",
                "note": f"Requested by {requester_name}",
            },
        )
        created.append(ci)
        await executor.run(
            repo.add_notification,
            {
                "userId": m["userId"],
                "familyId": body.familyId,
                "category": "checkin_request",
                "title": f"Safety check-in requested by {requester_name}",
                "body": "Please confirm your status inside Saathi (I'm Safe / I Need Help / Contact Me).",
                "severity": "moderate",
            },
        )
        await _hub(request).broadcast(body.familyId, "checkin_update", ci)
    return {"items": created}


@router.post("/checkins/respond", status_code=201, dependencies=[Depends(require_csrf)])
async def respond_checkin(
    request: Request,
    body: CheckinRespondBody,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    member = await executor.run(_require_active_member, repo, body.familyId, user["id"])
    ci = await executor.run(
        repo.create_checkin,
        {
            "familyId": body.familyId,
            "userId": user["id"],
            "displayName": member.get("displayName") or user.get("name") or "Member",
            "alertId": body.alertId,
            "status": body.status,
            "note": body.note,
            "isDemo": bool(member.get("isDemo", False)),
        },
    )
    await _hub(request).broadcast(body.familyId, "checkin_update", ci)
    return ci


@router.get("/families/{family_id}/checkins")
async def list_checkins(
    family_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    await executor.run(_require_active_member, repo, family_id, user["id"])
    items = await executor.run(repo.list_family_checkins, family_id)
    members = await executor.run(repo.list_family_members, family_id)
    latest_by_user: dict[str, dict[str, Any]] = {}
    for c in items:
        latest_by_user.setdefault(c["userId"], c)
    summary = {
        "safe": 0,
        "help_needed": 0,
        "awaiting": 0,
        "unavailable": 0,
    }
    for m in members:
        ci = latest_by_user.get(m["userId"])
        if not ci:
            summary["unavailable"] += 1
        elif ci["status"] == "safe":
            summary["safe"] += 1
        elif ci["status"] in {"help_needed", "cannot_move", "contact_me"}:
            summary["help_needed"] += 1
        else:
            summary["awaiting"] += 1
    return {"items": items, "summary": summary}


# ------------------------------------------------------------------ #
# Notifications, Outbox, Preferences & Consents
# ------------------------------------------------------------------ #
@router.get("/notifications")
async def list_notifications(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    items = await executor.run(repo.list_notifications, user["id"])
    return {"items": items}


@router.patch("/notifications/{notif_id}/read", dependencies=[Depends(require_csrf)])
async def mark_read(
    notif_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    return await executor.run(repo.mark_notification_read, user["id"], notif_id)


@router.get("/notifications/outbox")
async def list_outbox(
    request: Request,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    items = await executor.run(repo.list_outbox, user["id"])
    return {"items": items, "smsStatus": _engine(request).sms.status_summary()}


@router.get("/notification-preferences")
async def get_prefs(
    request: Request,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    prefs = await executor.run(repo.get_notification_prefs, user["id"])
    prefs.pop("phoneHash", None)
    return {**prefs, "smsProviderStatus": _engine(request).sms.status_summary()}


@router.patch("/notification-preferences", dependencies=[Depends(require_csrf)])
async def patch_prefs(
    request: Request,
    body: NotificationPrefsPatch,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    patch = body.model_dump(exclude_none=True)
    raw_phone = patch.pop("phoneNumber", None)
    verify_confirm = patch.pop("verifyPhoneConfirm", None)
    if raw_phone is not None:
        if raw_phone.strip() == "":
            patch["phoneMasked"] = None
            patch["phoneHash"] = None
            patch["phoneVerified"] = False
            patch["smsEnabled"] = False
        else:
            try:
                norm = normalize_indian_phone(raw_phone)
            except ValueError as exc:
                raise ApiError(400, "INVALID_PHONE", str(exc)) from exc
            patch["phoneMasked"] = mask_phone(norm)
            patch["phoneHash"] = hash_phone(norm)
            # Without live SMS OTP gateway, mark verified only when user confirms demo/test verification
            patch["phoneVerified"] = bool(verify_confirm)
    updated = await executor.run(repo.upsert_notification_prefs, user["id"], patch)
    if "smsEnabled" in patch:
        await executor.run(repo.record_consent, user["id"], "sms_alerts", bool(patch["smsEnabled"]), {})
    if "shareWarningsWithFamily" in patch:
        await executor.run(repo.record_consent, user["id"], "family_warning_alerts", bool(patch["shareWarningsWithFamily"]), {})
    return {**updated, "smsProviderStatus": _engine(request).sms.status_summary()}


@router.get("/consents")
async def list_consents(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    return {"items": await executor.run(repo.list_consents, user["id"])}


@router.post("/consents", status_code=201, dependencies=[Depends(require_csrf)])
async def save_consent(
    body: ConsentUpdateRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _safety(store)
    return await executor.run(repo.record_consent, user["id"], body.scope, body.granted, {})


# ------------------------------------------------------------------ #
# Isolated Evaluator Simulation Mode (Disabled in Production!)
# ------------------------------------------------------------------ #
def _demo_cyclone_polygon() -> dict[str, Any]:
    # Fictional coastal polygon covering part of Visakhapatnam coast for real Shapely testing
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [83.24, 17.65],
                [83.38, 17.65],
                [83.38, 17.78],
                [83.24, 17.78],
                [83.24, 17.65],
            ]
        ],
    }


@router.post("/demo/setup", status_code=201, dependencies=[Depends(require_csrf)])
async def demo_setup(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Create isolated fictional family circle & members strictly tagged ``isDemo: True``."""
    _require_demo_enabled(settings)
    repo = _safety(store)
    await executor.run(repo.reset_demo_data, user["id"])

    fam = await executor.run(
        repo.create_family,
        user["id"],
        (user.get("name") or "Evaluator") + " (Demo)",
        "Rao Family Circle (SIMULATION)",
        is_demo=True,
    )
    demo_members = [
        ("demo-arjun-" + user["id"][:8], "Arjun Rao (Demo)", 83.18, 17.71),
        ("demo-meera-" + user["id"][:8], "Meera Rao (Demo)", 83.21, 17.74),
        ("demo-lakshmi-" + user["id"][:8], "Lakshmi Devi (Demo)", 83.22, 17.68),
    ]
    exp = datetime.now(timezone.utc) + timedelta(hours=4)
    for uid, name, lon, lat in demo_members:
        await executor.run(repo.upsert_membership, fam["id"], uid, name, role="member", status="active", is_demo=True)
        await executor.run(repo.set_location_share, uid, [fam["id"]], precision="precise", paused=False, duration_mode="manual", expires_at=exp, is_demo=True)
        await executor.run(repo.upsert_current_location, uid, lon, lat, accuracy_meters=25.0, precision="precise", expires_at=exp, is_demo=True)
    return {"label": "SIMULATION MODE — NO REAL EMERGENCY", "family": fam, "members": demo_members}


@router.get("/demo/state")
async def demo_state(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _require_demo_enabled(settings)
    repo = _safety(store)
    fams = [f for f in await executor.run(repo.list_user_families, user["id"], include_demo=True) if f.get("isDemo")]
    fam = fams[0] if fams else None
    locations = await executor.run(repo.list_family_shared_locations, fam["id"]) if fam else []
    alerts = await executor.run(repo.list_active_alerts, demo_only=True)
    checkins = await executor.run(repo.list_family_checkins, fam["id"]) if fam else []
    sos = await executor.run(repo.list_active_sos_for_user, user["id"], [fam["id"]] if fam else [])
    notifs = [n for n in await executor.run(repo.list_notifications, user["id"]) if n.get("isDemo")]
    outbox = [o for o in await executor.run(repo.list_outbox, user["id"]) if o.get("isDemo")]
    return {
        "label": "SIMULATION MODE — NO REAL EMERGENCY",
        "family": fam,
        "locations": locations,
        "alerts": alerts,
        "checkins": checkins,
        "sos": [s for s in sos if s.get("isDemo")],
        "notifications": notifs,
        "outbox": outbox,
    }


@router.post("/demo/trigger-cyclone", status_code=201, dependencies=[Depends(require_csrf)])
async def demo_trigger_cyclone(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _require_demo_enabled(settings)
    repo = _safety(store)
    now = datetime.now(timezone.utc)
    alert = await executor.run(
        repo.upsert_alert,
        {
            "officialId": f"SIM-CYCLONE-{user['id'][:8]}",
            "source": "simulation",
            "issuer": "SIMULATION ONLY — NOT NDMA/IMD",
            "hazardType": "cyclone",
            "headline": "SIMULATION: Fictional Cyclone Warning — Coastal Visakhapatnam",
            "description": "Demonstration polygon created solely to test real Shapely geofencing, notification deduplication, and demo SMS generation.",
            "severity": "severe",
            "urgency": "expected",
            "certainty": "likely",
            "msgType": "Alert",
            "status": "Exercise",
            "issuedAt": now,
            "effectiveAt": now,
            "expiresAt": now + timedelta(hours=6),
            "areas": ["Visakhapatnam Coastal Zone (SIMULATION)"],
            "geometry": _demo_cyclone_polygon(),
            "instructions": "SIMULATION ONLY: Follow official NDMA/APSDMA advisories during real events.",
            "sourceUrl": "https://sachet.ndma.gov.in/",
            "isDemo": True,
        },
    )
    return {"label": "SIMULATION MODE — NO REAL EMERGENCY", "alert": alert}


@router.post("/demo/move-member", dependencies=[Depends(require_csrf)])
async def demo_move_member(
    request: Request,
    body: DemoMoveMemberRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _require_demo_enabled(settings)
    repo = _safety(store)
    exp = datetime.now(timezone.utc) + timedelta(hours=4)
    loc = await executor.run(repo.upsert_current_location, body.memberUserId, body.lon, body.lat, accuracy_meters=20.0, precision="precise", expires_at=exp, is_demo=True)
    fams = [f for f in await executor.run(repo.list_user_families, user["id"], include_demo=True) if f.get("isDemo")]
    display_name = "Family Member (Demo)"
    if fams:
        m = await executor.run(repo.get_membership, fams[0]["id"], body.memberUserId)
        if m:
            display_name = m.get("displayName", display_name)
        await _hub(request).broadcast(
            fams[0]["id"],
            "location_update",
            {"userId": body.memberUserId, "displayName": display_name, "lon": body.lon, "lat": body.lat, "accuracyMeters": 20.0, "isDemo": True},
        )
    matches = await _engine(request).evaluate_point_against_alerts(
        store,
        user_id=user["id"],
        display_name=display_name,
        lon=body.lon,
        lat=body.lat,
        accuracy_meters=20.0,
        target_type="current",
        target_id=body.memberUserId,
        demo_only=True,
    )
    return {"label": "SIMULATION MODE — NO REAL EMERGENCY", "location": loc, "alertMatches": matches}


@router.post("/demo/checkin", status_code=201, dependencies=[Depends(require_csrf)])
async def demo_checkin(
    request: Request,
    body: DemoCheckinRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _require_demo_enabled(settings)
    repo = _safety(store)
    fams = [f for f in await executor.run(repo.list_user_families, user["id"], include_demo=True) if f.get("isDemo")]
    if not fams:
        raise ApiError(404, "DEMO_NOT_SETUP", "Start simulation setup first.")
    m = await executor.run(repo.get_membership, fams[0]["id"], body.memberUserId)
    ci = await executor.run(
        repo.create_checkin,
        {
            "familyId": fams[0]["id"],
            "userId": body.memberUserId,
            "displayName": m.get("displayName", "Demo Member") if m else "Demo Member",
            "status": body.status,
            "note": body.note,
            "isDemo": True,
        },
    )
    await _hub(request).broadcast(fams[0]["id"], "checkin_update", ci)
    return ci


@router.post("/demo/sos", status_code=201, dependencies=[Depends(require_csrf)])
async def demo_sos(
    request: Request,
    body: DemoSosRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _require_demo_enabled(settings)
    repo = _safety(store)
    fams = [f for f in await executor.run(repo.list_user_families, user["id"], include_demo=True) if f.get("isDemo")]
    if not fams:
        raise ApiError(404, "DEMO_NOT_SETUP", "Start simulation setup first.")
    m = await executor.run(repo.get_membership, fams[0]["id"], body.memberUserId)
    event = await executor.run(
        repo.create_sos_event,
        {
            "requesterId": body.memberUserId,
            "requesterName": (m.get("displayName", "Demo Member") if m else "Demo Member"),
            "familyIds": [fams[0]["id"]],
            "message": f"[SIMULATION] {body.message}",
            "lon": 83.31,
            "lat": 17.72,
            "accuracyMeters": 25.0,
            "notificationStatus": "demo_only",
            "isDemo": True,
        },
    )
    await _hub(request).broadcast(fams[0]["id"], "sos_event", event)
    return event


@router.delete("/demo/reset", dependencies=[Depends(require_csrf)])
async def demo_reset(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _require_demo_enabled(settings)
    repo = _safety(store)
    counts = await executor.run(repo.reset_demo_data, user["id"])
    return {"label": "SIMULATION MODE — NO REAL EMERGENCY", "reset": True, "removed": counts}


# ------------------------------------------------------------------ #
# Authenticated WebSocket Endpoint (Short-lived Ticket OR Same-Origin Cookie)
# ------------------------------------------------------------------ #
@router.post("/ws/tickets/family/{family_id}", dependencies=[Depends(require_csrf)])
async def issue_family_ws_ticket(
    request: Request,
    family_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Issue a 30-second single-use ticket for direct WSS family updates."""
    repo = _safety(store)
    await executor.run(_require_active_member, repo, family_id, user["id"])
    tickets = request.app.state.ws_tickets
    ticket, ttl = tickets.issue(user_id=user["id"], role=user.get("role", "USER"), scope=f"family:{family_id}")
    return {"ticket": ticket, "expiresIn": ttl}


@router.websocket("/ws/families/{family_id}")
async def family_ws(websocket: WebSocket, family_id: str) -> None:
    app = websocket.app
    settings: Settings = app.state.settings
    store = getattr(app.state, "store", None)
    executor: BoundedExecutor = app.state.executor
    hub: FamilyRealtimeHub = app.state.realtime_hub
    tickets = getattr(app.state, "ws_tickets", None)

    # Origin validation
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.cors_origins:
        await websocket.close(code=4403, reason="Origin not allowed")
        return

    if store is None:
        await websocket.close(code=4503, reason="Store unavailable")
        return

    user_id: str | None = None
    raw_ticket = websocket.query_params.get("ticket")
    if raw_ticket and tickets is not None:
        consumed = tickets.consume(raw_ticket, expected_scope=f"family:{family_id}")
        if consumed is None:
            await websocket.close(code=4401, reason="Invalid or expired ticket")
            return
        user_id = consumed[0]
    else:
        token = websocket.cookies.get(settings.session_cookie_name)
        if not token:
            await websocket.close(code=4401, reason="Authentication required")
            return
        session = await executor.run(store.get_session, hash_token(token))
        if not session or not session.get("userId"):
            await websocket.close(code=4401, reason="Invalid session")
            return
        user_id = str(session["userId"])

    repo = getattr(store, "safety", None)
    if repo is None:
        await websocket.close(code=4503, reason="Safety store unavailable")
        return

    mem = await executor.run(repo.get_membership, family_id, user_id)
    if not mem or mem.get("status") != "active":
        await websocket.close(code=4403, reason="Not a member of this family")
        return

    await hub.connect(family_id, user_id, websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "familyId": family_id})
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(family_id, websocket)
