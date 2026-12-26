"""Administrator Disaster Control Panel, Controlled Exercises & FCM Push APIs."""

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
    require_admin,
    require_csrf,
)
from saathi_api.exceptions import ApiError
from saathi_api.security import hash_token
from saathi_api.services.catalog import CatalogService
from saathi_api.services.executor import BoundedExecutor
from saathi_api.services.fcm import FcmPushService, render_sim_push
from saathi_api.services.geofence import haversine_meters, match_point_to_alert, validate_lon_lat
from saathi_api.services.realtime import FamilyRealtimeHub
from saathi_api.services.sms import render_sms_template
from saathi_api.settings import Settings

logger = logging.getLogger("saathi_api.admin_portal")

router = APIRouter(tags=["admin-portal"])

ADMIN_WS_ROOM = "__admin_dashboard__"


def _admin_sim(store: Any):
    repo = getattr(store, "admin_sim", None)
    if repo is None:
        raise ApiError(503, "ADMIN_SIM_UNAVAILABLE", "Admin simulation storage is unavailable.")
    return repo


def _safety(store: Any):
    return getattr(store, "safety", None)


def _fcm(request: Request) -> FcmPushService:
    return request.app.state.fcm_service


def _hub(request: Request) -> FamilyRealtimeHub:
    return request.app.state.realtime_hub


def _catalog(request: Request) -> CatalogService:
    return request.app.state.catalog


def _exercise_to_alert_shape(ex: dict[str, Any]) -> dict[str, Any]:
    coords = (ex.get("center") or {}).get("coordinates") or [0.0, 0.0]
    radius_m = ex.get("radiusMeters")
    circle = (
        {"lon": coords[0], "lat": coords[1], "radiusKm": float(radius_m) / 1000.0}
        if radius_m and float(radius_m) > 0
        else None
    )
    return {
        "id": ex["id"],
        "hazardType": ex.get("hazardType", "flood"),
        "geometry": ex.get("geometry"),
        "circle": circle,
        "areas": [ex.get("locationName") or "Exercise area"],
    }


def _reviewed_precautions_with_sources(
    catalog: CatalogService, hazard: str, lang: str
) -> tuple[list[str], list[dict[str, Any]]]:
    """Extract verified hazard-specific guidance ``text`` entries and source metadata."""
    guide = catalog.get_guide(hazard, "IN-GENERAL", lang) or {}
    steps: list[str] = []
    seen: set[str] = set()
    for key in ("before", "during", "evacuation", "firstAid"):
        items = guide.get(key)
        if isinstance(items, list):
            for s in items:
                text = ""
                if isinstance(s, str):
                    text = s.strip()
                elif isinstance(s, dict):
                    text = str(s.get("text") or s.get("body") or "").strip()
                if text and text not in seen:
                    seen.add(text)
                    steps.append(text)
                if len(steps) >= 6:
                    break
        if len(steps) >= 6:
            break
    if not steps:
        for sec in guide.get("sections") or []:
            body = str(sec.get("body") or "").strip() if isinstance(sec, dict) else ""
            if body and body not in seen:
                seen.add(body)
                steps.append(body[:320])
            if len(steps) >= 6:
                break
    if not steps:
        steps = [
            f"Follow official instructions from NDMA / SDMA for {hazard.replace('_', ' ')} emergencies.",
            "Keep essential emergency supplies ready and follow local authority instructions.",
        ]
    sources = [
        {
            "id": str(src.get("id") or ""),
            "publisher": str(src.get("publisher") or ""),
            "title": str(src.get("title") or ""),
            "url": str(src.get("url") or ""),
        }
        for src in (guide.get("sources") or [])
        if isinstance(src, dict) and src.get("url")
    ][:6]
    return steps[:6], sources


def _household_reminders_for_user(store: Any, user_id: str) -> list[str]:
    """Build optional personal reminders from the user's saved plan (separate from official rules)."""
    reminders: list[str] = []
    try:
        plans_resp = store.list_plans(user_id, 1, 1)
        items = (plans_resp or {}).get("items") or []
        if not items:
            return reminders
        plan = items[0]
        inp = plan.get("input") or {}
        hh = inp.get("household")
        if isinstance(hh, dict):
            if int(hh.get("children") or 0) > 0:
                reminders.append("Children in household: keep identity cards, water, snacks, and comfort items accessible.")
            if int(hh.get("olderAdults") or 0) > 0:
                reminders.append("Older adults in household: prepare mobility aids, spare spectacles, and essential medicines.")
            if hh.get("mobilitySupport"):
                reminders.append("Mobility support noted: verify an accessible exit route and backup helper contact.")
            if hh.get("medicationReminder"):
                reminders.append("Medication reminder noted: carry a written prescription list and 3–7 days of essential doses.")
            if int(hh.get("pets") or 0) > 0:
                reminders.append("Pets in household: prepare carrier/leash, drinking water, and vaccination records.")
        if int(plan.get("doneCount") or 0) < int(plan.get("totalCount") or 0):
            rem = int(plan.get("totalCount") or 0) - int(plan.get("doneCount") or 0)
            reminders.append(f"Checklist reminder: {rem} emergency supply/task item(s) remain incomplete in your saved plan.")
    except Exception:
        pass
    return reminders


def _record_diag(repo: Any, entry: dict[str, Any]) -> None:
    fn = getattr(repo, "record_diagnostic", None)
    if callable(fn):
        try:
            fn(entry)
        except Exception:
            pass


def _is_location_stale(updated_at: Any, max_age_minutes: int = 30) -> bool:
    if not updated_at:
        return True
    try:
        if isinstance(updated_at, str):
            raw = updated_at.strip()
            if raw.endswith("Z"):
                raw = raw[:-1] + "+00:00"
            dt = datetime.fromisoformat(raw)
        elif isinstance(updated_at, datetime):
            dt = updated_at
        else:
            return False
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt) > timedelta(minutes=max_age_minutes)
    except Exception:
        return False


def _validate_exercise_bounds(
    *,
    location_name: str,
    radius_meters: float | None,
    geometry: dict[str, Any] | None,
    starts_at: str | None,
    expires_at: str | None,
) -> None:
    if not (location_name or "").strip():
        raise ApiError(422, "LOCATION_REQUIRED", "A location label is required for the simulation.")
    if starts_at and expires_at:
        s_dt = datetime.fromisoformat(starts_at.replace("Z", "+00:00"))
        e_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if e_dt <= s_dt:
            raise ApiError(422, "INVALID_TIME_RANGE", "Expiration time must be after start time.")
    if geometry is not None:
        if not isinstance(geometry, dict) or geometry.get("type") not in {"Polygon", "MultiPolygon"}:
            raise ApiError(422, "INVALID_POLYGON", "Geometry must be a valid GeoJSON Polygon or MultiPolygon.")
        coords = geometry.get("coordinates")
        if geometry["type"] == "Polygon":
            if not isinstance(coords, list) or not coords or not isinstance(coords[0], list) or len(coords[0]) < 4:
                raise ApiError(422, "INVALID_POLYGON", "Polygon must contain at least 3 distinct vertices (4 closed coordinates).")
            try:
                from shapely.geometry import shape
                geom = shape(geometry)
                if geom.is_empty or geom.area <= 0:
                    raise ApiError(422, "INVALID_POLYGON", "Polygon has zero or invalid area.")
            except ApiError:
                raise
            except Exception as exc:
                raise ApiError(422, "INVALID_POLYGON", f"Invalid polygon geometry: {exc}") from exc
    elif radius_meters is None or float(radius_meters) <= 0:
        raise ApiError(422, "INVALID_RADIUS", "Provide a positive circular radius or a valid polygon boundary.")


async def _notify_authorized_family_members(
    request: Request,
    store: Any,
    *,
    actor_user_id: str,
    actor_name: str,
    title: str,
    body: str,
    category: str,
    severity: str = "moderate",
    exercise_id: str | None = None,
) -> int:
    """Notify authorized active members in the participant's family groups (zero raw GPS)."""
    safety_repo = _safety(store)
    if safety_repo is None or not hasattr(safety_repo, "list_user_families"):
        return 0
    executor: BoundedExecutor = request.app.state.executor
    hub = _hub(request)
    notified_users: set[str] = set()
    try:
        families = await executor.run(safety_repo.list_user_families, actor_user_id)
        for fam in families or []:
            fid = str(fam.get("id") or fam.get("_id") or "")
            if not fid:
                continue
            members = await executor.run(safety_repo.list_family_members, fid)
            for m in members or []:
                uid = str(m.get("userId") or "")
                if not uid or uid == actor_user_id or m.get("status") != "active" or uid in notified_users:
                    continue
                notified_users.add(uid)
                await executor.run(
                    safety_repo.add_notification,
                    {
                        "userId": uid,
                        "category": category,
                        "title": title,
                        "body": body,
                        "severity": severity,
                        "isDemo": True,
                        "metadata": {"exerciseId": exercise_id, "familyId": fid, "actorName": actor_name},
                    },
                )
            await hub.broadcast(
                fid,
                "family_simulation_update",
                {"exerciseId": exercise_id, "title": title, "body": body, "actorName": actor_name, "category": category},
            )
    except Exception as exc:
        logger.warning("Family simulation notification failed: %s", exc)
    return len(notified_users)


async def _notify_enrolled_lifecycle(
    request: Request,
    store: Any,
    *,
    exercise: dict[str, Any],
    event_kind: str,
) -> int:
    """Notify enrolled participants when an exercise is ended or cancelled (never an official all-clear)."""
    admin_repo = _admin_sim(store)
    safety_repo = _safety(store)
    if safety_repo is None:
        return 0
    executor: BoundedExecutor = request.app.state.executor
    enrollments = await executor.run(admin_repo.list_enrollments, exercise["id"])
    title = (
        f"SIMULATION — Exercise Cancelled"
        if event_kind == "cancelled"
        else f"SIMULATION — Exercise Ended"
    )
    body = (
        f"The administrator has cancelled '{exercise.get('name', 'Disaster Exercise')}'. This is NOT an official all-clear message."
        if event_kind == "cancelled"
        else f"The administrator has ended '{exercise.get('name', 'Disaster Exercise')}'. This is NOT an official all-clear message."
    )
    count = 0
    for enr in enrollments:
        await executor.run(
            safety_repo.add_notification,
            {
                "userId": enr["userId"],
                "category": "warning_cancel",
                "title": title,
                "body": body,
                "severity": "info",
                "isDemo": True,
                "metadata": {"exerciseId": exercise["id"], "lifecycleEvent": event_kind},
            },
        )
        count += 1
    return count


async def _notify_affected_participant(
    request: Request,
    store: Any,
    *,
    exercise: dict[str, Any],
    user_id: str,
    enrollment: dict[str, Any],
    match_level: str,
) -> dict[str, Any]:
    """Send deduplicated in-app, Demo SMS Inbox, and FCM web push for a matched simulation."""
    admin_repo = _admin_sim(store)
    safety_repo = _safety(store)
    executor: BoundedExecutor = request.app.state.executor
    fcm = _fcm(request)

    ex_id = exercise["id"]
    hazard = exercise.get("hazardType", "flood")
    lang = exercise.get("language", "en")
    channels = set(exercise.get("channels") or ["in_app", "fcm", "demo_sms"])
    dedupe_key = f"sim:{ex_id}:{user_id}"

    # 1. In-app notification + Demo SMS Inbox (reusing existing collections)
    if safety_repo is not None:
        if "in_app" in channels:
            await executor.run(
                safety_repo.add_notification,
                {
                    "userId": user_id,
                    "category": "official_warning",
                    "title": f"SIMULATION — {exercise.get('name', 'Disaster Exercise')}",
                    "body": f"Your enrolled location matches the simulated {hazard.replace('_', ' ')} area ({match_level}). No real emergency.",
                    "severity": exercise.get("severity", "moderate"),
                    "isDemo": True,
                    "metadata": {"exerciseId": ex_id, "matchLevel": match_level},
                },
            )
        if "demo_sms" in channels:
            sms_body = render_sms_template(
                "official_warning",
                lang,
                {
                    "hazard": f"SIMULATION {hazard}",
                    "area": exercise.get("locationName") or "exercise area",
                    "issuer": "SAATHI DRILL (NO REAL EMERGENCY)",
                    "instruction": "Review drill precautions inside Saathi.",
                    "url": f"/exercise/{ex_id}",
                },
            )
            await executor.run(
                safety_repo.enqueue_outbox,
                {
                    "dedupeKey": f"sms:{dedupe_key}",
                    "userId": user_id,
                    "category": "official_warning",
                    "channel": "sms",
                    "provider": "demo",
                    "status": "demo_only",
                    "recipientMasked": "Enrolled participant",
                    "message": sms_body,
                    "isDemo": True,
                },
            )

    # 2. Firebase Cloud Messaging Web Push (strictly consent-gated & deduplicated)
    push_doc = None
    if "fcm" in channels and enrollment.get("consentNotifications"):
        title, body = render_sim_push(lang, hazard)
        push_doc = await executor.run(
            admin_repo.record_push_notification,
            {
                "dedupeKey": f"fcm:{dedupe_key}",
                "userId": user_id,
                "exerciseId": ex_id,
                "title": title,
                "body": body,
                "lang": lang,
                "status": "queued" if not fcm.is_configured else "submitted",
            },
        )
        if push_doc is not None and fcm.is_configured:
            tokens = await executor.run(admin_repo.list_user_push_tokens, user_id, include_raw=True)
            any_accepted = False
            last_err: str | None = None
            last_msg_id: str | None = None
            for t in tokens:
                status, msg_id, err, invalid = await executor.run(
                    lambda tok=t["token"]: fcm.send_web_push(
                        token=tok,
                        title=title,
                        body=body,
                        click_url=f"/exercise/{ex_id}?notif={push_doc['id']}",
                        notification_id=push_doc["id"],
                        exercise_id=ex_id,
                    )
                )
                if status == "provider_accepted":
                    any_accepted = True
                    last_msg_id = msg_id
                else:
                    last_err = err
                    if invalid:
                        await executor.run(admin_repo.deactivate_push_token, t["token"])
            await executor.run(
                admin_repo.update_push_status,
                push_doc["id"],
                "provider_accepted" if any_accepted else ("failed" if tokens else "queued"),
                provider_message_id=last_msg_id,
                last_error=None if any_accepted else (last_err or "No registered device tokens"),
            )
    fcm_eligible = "fcm" in channels and bool(enrollment.get("consentNotifications"))
    return {
        "pushNotificationId": push_doc["id"] if push_doc else None,
        "deduplicated": bool(fcm_eligible and push_doc is None),
        "pushStatus": push_doc["status"] if push_doc else ("suppressed_duplicate" if fcm_eligible else "skipped_no_consent"),
        "fcmConfigured": fcm.is_configured,
    }


async def _evaluate_exercise_for_point(
    request: Request,
    store: Any,
    *,
    exercise: dict[str, Any],
    enrollment: dict[str, Any],
    lon: float,
    lat: float,
    accuracy_meters: float | None,
    source: str,
) -> dict[str, Any]:
    admin_repo = _admin_sim(store)
    executor: BoundedExecutor = request.app.state.executor
    validate_lon_lat(lon, lat)
    center_coords = (exercise.get("center") or {}).get("coordinates") or [lon, lat]
    exact_center_dist_m = round(haversine_meters(lon, lat, float(center_coords[0]), float(center_coords[1])), 1)
    alert_shape = _exercise_to_alert_shape(exercise)
    match = match_point_to_alert(
        lon,
        lat,
        alert_shape,
        accuracy_meters=accuracy_meters,
    )
    is_affected = match is not None
    ex_status = str(exercise.get("status") or "draft")
    await executor.run(
        admin_repo.upsert_exercise_location,
        exercise["id"],
        enrollment["userId"],
        lon,
        lat,
        accuracy_meters=accuracy_meters,
        source=source,
        is_affected=is_affected,
        match_level=match["matchLevel"] if match else None,
        distance_meters=exact_center_dist_m,
        expires_at=exercise["expiresAt"],
    )

    notify_info = None
    family_notified = 0
    reason = "outside_boundary"
    if ex_status == "expired":
        reason = "simulation_expired"
    elif ex_status == "cancelled":
        reason = "simulation_cancelled"
    elif ex_status != "active":
        reason = f"simulation_{ex_status}"
    elif is_affected:
        notify_info = await _notify_affected_participant(
            request,
            store,
            exercise=exercise,
            user_id=enrollment["userId"],
            enrollment=enrollment,
            match_level=match["matchLevel"],
        )
        if not enrollment.get("consentNotifications"):
            reason = "notifications_disabled"
        elif notify_info.get("deduplicated"):
            reason = "duplicate_suppressed"
        elif not notify_info.get("fcmConfigured"):
            reason = "matched_fcm_not_configured"
        else:
            reason = "matched_and_notified"
        if not notify_info.get("deduplicated"):
            family_notified = await _notify_authorized_family_members(
                request,
                store,
                actor_user_id=enrollment["userId"],
                actor_name=enrollment.get("displayName", "Family member"),
                title="SIMULATION — Family Safety Update",
                body=f"{enrollment.get('displayName', 'A participating family member')}'s recently shared location matches the simulated {exercise.get('hazardType', 'disaster').replace('_', ' ')} area in {exercise.get('locationName') or 'the exercise area'}. No real emergency.",
                category="family_assistance",
                severity=exercise.get("severity", "moderate"),
                exercise_id=exercise["id"],
            )

    await executor.run(
        _record_diag,
        admin_repo,
        {
            "exerciseId": exercise["id"],
            "hazardType": exercise.get("hazardType"),
            "boundaryType": "polygon" if exercise.get("geometry") else "circle",
            "radiusMeters": exercise.get("radiusMeters"),
            "participantId": enrollment["userId"],
            "displayName": enrollment.get("displayName"),
            "locationSource": source,
            "accuracyMeters": accuracy_meters,
            "calculatedDistanceMeters": exact_center_dist_m,
            "inside": is_affected,
            "matchLevel": match["matchLevel"] if match else None,
            "uncertain": bool(match and match.get("uncertain")),
            "eligible": ex_status == "active" and bool(enrollment.get("consentLocation")),
            "notificationGenerated": bool(notify_info and not notify_info.get("deduplicated")),
            "familyNotifiedCount": family_notified,
            "providerStatus": notify_info.get("pushStatus") if notify_info else None,
            "reason": reason,
        },
    )

    await _hub(request).broadcast(
        ADMIN_WS_ROOM,
        "admin_update",
        {"event": "participant_location_evaluated", "exerciseId": exercise["id"], "affected": is_affected},
    )
    return {
        "affected": is_affected,
        "matchLevel": match["matchLevel"] if match else None,
        "uncertain": match["uncertain"] if match else False,
        "distanceMeters": match["distanceMeters"] if match else exact_center_dist_m,
        "centerDistanceMeters": exact_center_dist_m,
        "boundaryRule": "inclusive (distance <= radius)" if not exercise.get("geometry") else "GeoJSON polygon covers()",
        "safetyAssumptionNote": "Being outside a simulation boundary never confirms safety.",
        "notification": notify_info,
        "familyNotifiedCount": family_notified,
        "diagnosticReason": reason,
    }


# ------------------------------------------------------------------ #
# Schemas
# ------------------------------------------------------------------ #
class CreateExerciseRequest(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    hazardType: Literal["flood", "cyclone", "earthquake", "fire", "landslide", "severe_storm"]
    locationName: str = Field(default="", max_length=160)
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    radiusMeters: float | None = Field(default=2000, gt=0, le=200000)
    geometry: dict[str, Any] | None = None
    severity: Literal["low", "moderate", "high", "severe"] = "moderate"
    startsAt: str | None = None
    expiresAt: str | None = None
    language: Literal["en", "hi", "te"] = "en"
    channels: list[Literal["in_app", "fcm", "demo_sms"]] = Field(default_factory=lambda: ["in_app", "fcm", "demo_sms"])
    precautionSet: list[str] = Field(default_factory=list)
    status: Literal["draft", "scheduled", "active"] = "draft"


class UpdateExerciseRequest(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    locationName: str | None = None
    radiusMeters: float | None = Field(default=None, gt=0, le=200000)
    geometry: dict[str, Any] | None = None
    severity: Literal["low", "moderate", "high", "severe"] | None = None
    expiresAt: str | None = None
    language: Literal["en", "hi", "te"] | None = None


class PushRegisterRequest(BaseModel):
    token: str = Field(min_length=16, max_length=512)
    deviceLabel: str = Field(default="Web browser", max_length=80)
    platform: str = Field(default="web", max_length=20)


class ExerciseJoinRequest(BaseModel):
    token: str | None = None
    exerciseId: str | None = None
    consentLocation: bool = False
    consentNotifications: bool = False
    displayName: str | None = None


class ExerciseLocationRequest(BaseModel):
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    accuracyMeters: float | None = Field(default=None, ge=0, le=50000)
    source: Literal["gps", "simulated"] = "gps"


class ExerciseResponseRequest(BaseModel):
    status: Literal["safe", "help_needed", "cannot_move", "contact_me"]
    note: str = Field(default="", max_length=300)


class ExerciseSosRequest(BaseModel):
    message: str = Field(default="Simulated assistance request during exercise", max_length=400)


# ------------------------------------------------------------------ #
# Admin Endpoints (Strictly PLATFORM ADMIN role!)
# ------------------------------------------------------------------ #
@router.get("/admin/dashboard")
async def admin_dashboard(
    request: Request,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    stats = await executor.run(repo.get_dashboard_stats)
    exercises = await executor.run(repo.list_exercises, limit=25)
    audit = await executor.run(repo.list_audit_logs, limit=15)
    responses = await executor.run(repo.list_responses, limit=20)
    sos = await executor.run(repo.list_exercise_sos, status="active")
    return {
        "stats": stats,
        "exercises": exercises,
        "recentResponses": responses,
        "activeSos": sos,
        "recentAudit": audit,
        "fcmStatus": _fcm(request).status_summary(),
    }


@router.get("/admin/exercises")
async def admin_list_exercises(
    status: str | None = Query(default=None),
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    await executor.run(repo.expire_stale_exercises)
    return {"items": await executor.run(repo.list_exercises, status=status)}


@router.post("/admin/exercises", status_code=201, dependencies=[Depends(require_csrf)])
async def admin_create_exercise(
    request: Request,
    body: CreateExerciseRequest,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    validate_lon_lat(body.lon, body.lat)
    _validate_exercise_bounds(
        location_name=body.locationName or "Selected exercise area",
        radius_meters=body.radiusMeters,
        geometry=body.geometry,
        starts_at=body.startsAt,
        expires_at=body.expiresAt,
    )
    reviewed_steps, reviewed_sources = _reviewed_precautions_with_sources(_catalog(request), body.hazardType, body.language)
    precautions = body.precautionSet or reviewed_steps
    raw_token = secrets.token_urlsafe(24)
    data = body.model_dump()
    data["precautionSet"] = precautions
    data["precautionSources"] = reviewed_sources
    data["inviteTokenHash"] = hash_token(raw_token)
    data["inviteExpiresAt"] = body.expiresAt or (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
    created = await executor.run(repo.create_exercise, admin["id"], data)
    await executor.run(
        repo.log_admin_action,
        admin["id"],
        admin["email"],
        "create_exercise",
        target_id=created["id"],
        summary=f"Created simulation '{created['name']}' ({created['hazardType']}, status={created['status']})",
    )
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "exercise_created", "exerciseId": created["id"]})
    return {**created, "inviteToken": raw_token}


@router.patch("/admin/exercises/{exercise_id}", dependencies=[Depends(require_csrf)])
async def admin_update_exercise(
    request: Request,
    exercise_id: str,
    body: UpdateExerciseRequest,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    patch = body.model_dump(exclude_none=True)
    if "geometry" in patch or "radiusMeters" in patch:
        _validate_exercise_bounds(
            location_name=patch.get("locationName") or "Updated area",
            radius_meters=patch.get("radiusMeters"),
            geometry=patch.get("geometry"),
            starts_at=None,
            expires_at=patch.get("expiresAt"),
        )
    updated = await executor.run(repo.update_exercise, exercise_id, patch)
    if not updated:
        raise ApiError(404, "NOT_FOUND", "Simulation exercise not found.")
    await executor.run(
        repo.log_admin_action,
        admin["id"],
        admin["email"],
        "update_exercise",
        target_id=exercise_id,
        summary=f"Updated simulation '{updated['name']}'",
    )
    reevaluated = 0
    if updated.get("status") == "active" and ({"radiusMeters", "geometry"} & set(patch.keys())):
        enrollments = {e["userId"]: e for e in await executor.run(repo.list_enrollments, exercise_id)}
        for loc in await executor.run(repo.list_exercise_locations_internal, exercise_id):
            enr = enrollments.get(loc["userId"])
            coords = (loc.get("location") or {}).get("coordinates") or []
            if enr and enr.get("consentLocation") and len(coords) == 2:
                await _evaluate_exercise_for_point(
                    request,
                    store,
                    exercise=updated,
                    enrollment=enr,
                    lon=coords[0],
                    lat=coords[1],
                    accuracy_meters=loc.get("accuracyMeters"),
                    source=loc.get("source", "gps"),
                )
                reevaluated += 1
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "exercise_updated", "exerciseId": exercise_id, "reevaluated": reevaluated})
    return {**updated, "reevaluatedParticipants": reevaluated}


@router.post("/admin/exercises/{exercise_id}/invite", status_code=201, dependencies=[Depends(require_csrf)])
async def admin_rotate_invite(
    exercise_id: str,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    raw_token = secrets.token_urlsafe(24)
    exp = datetime.now(timezone.utc) + timedelta(hours=6)
    await executor.run(
        repo.update_exercise,
        exercise_id,
        {"inviteTokenHash": hash_token(raw_token), "inviteExpiresAt": exp},
    )
    await executor.run(
        repo.log_admin_action,
        admin["id"],
        admin["email"],
        "generate_invite",
        target_id=exercise_id,
        summary="Generated new participant enrollment QR token",
    )
    return {"exerciseId": exercise_id, "token": raw_token, "expiresAt": exp.isoformat().replace("+00:00", "Z")}


@router.post("/admin/exercises/{exercise_id}/activate", dependencies=[Depends(require_csrf)])
async def admin_activate_exercise(
    request: Request,
    exercise_id: str,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    now = datetime.now(timezone.utc)
    updated = await executor.run(repo.update_exercise, exercise_id, {"status": "active", "activatedAt": now})
    await executor.run(
        repo.log_admin_action,
        admin["id"],
        admin["email"],
        "activate_exercise",
        target_id=exercise_id,
        summary=f"Activated simulation '{updated['name']}'",
    )
    # Re-evaluate all already-enrolled participants with consented locations
    enrollments = {e["userId"]: e for e in await executor.run(repo.list_enrollments, exercise_id)}
    locations = await executor.run(repo.list_exercise_locations_internal, exercise_id)
    matched = 0
    for loc in locations:
        enr = enrollments.get(loc["userId"])
        if not enr or not enr.get("consentLocation"):
            continue
        coords = (loc.get("location") or {}).get("coordinates") or []
        if len(coords) == 2:
            res = await _evaluate_exercise_for_point(
                request,
                store,
                exercise=updated,
                enrollment=enr,
                lon=coords[0],
                lat=coords[1],
                accuracy_meters=loc.get("accuracyMeters"),
                source=loc.get("source", "gps"),
            )
            if res["affected"]:
                matched += 1
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "exercise_activated", "exerciseId": exercise_id})
    return {**updated, "matchedOnActivation": matched}


@router.post("/admin/exercises/{exercise_id}/end", dependencies=[Depends(require_csrf)])
async def admin_end_exercise(
    request: Request,
    exercise_id: str,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    updated = await executor.run(repo.update_exercise, exercise_id, {"status": "ended", "endedAt": datetime.now(timezone.utc)})
    notified = await _notify_enrolled_lifecycle(request, store, exercise=updated, event_kind="ended")
    await executor.run(repo.log_admin_action, admin["id"], admin["email"], "end_exercise", target_id=exercise_id, summary=f"Ended simulation '{updated['name']}' (notified={notified})")
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "exercise_ended", "exerciseId": exercise_id})
    return {**updated, "notifiedParticipants": notified}


@router.post("/admin/exercises/{exercise_id}/cancel", dependencies=[Depends(require_csrf)])
async def admin_cancel_exercise(
    request: Request,
    exercise_id: str,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    updated = await executor.run(repo.update_exercise, exercise_id, {"status": "cancelled", "endedAt": datetime.now(timezone.utc)})
    notified = await _notify_enrolled_lifecycle(request, store, exercise=updated, event_kind="cancelled")
    await executor.run(repo.log_admin_action, admin["id"], admin["email"], "cancel_exercise", target_id=exercise_id, summary=f"Cancelled simulation '{updated['name']}' (notified={notified})")
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "exercise_cancelled", "exerciseId": exercise_id})
    return {**updated, "notifiedParticipants": notified}


@router.get("/admin/participants")
async def admin_participants(
    exerciseId: str | None = Query(default=None),
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Return enrolled participants & affected flags (NO raw private GPS coordinates)."""
    repo = _admin_sim(store)
    exercises = [await executor.run(repo.get_exercise, exerciseId)] if exerciseId else await executor.run(repo.list_exercises, limit=25)
    items: list[dict[str, Any]] = []
    for ex in [e for e in exercises if e]:
        enrs = await executor.run(repo.list_enrollments, ex["id"])
        locs = {l["userId"]: l for l in await executor.run(repo.list_exercise_locations_internal, ex["id"])}
        resps: dict[str, dict[str, Any]] = {}
        for r in await executor.run(repo.list_responses, ex["id"]):
            resps.setdefault(r["userId"], r)
        for e in enrs:
            lo = locs.get(e["userId"])
            rp = resps.get(e["userId"])
            items.append(
                {
                    "exerciseId": ex["id"],
                    "exerciseName": ex["name"],
                    "userId": e["userId"],
                    "displayName": e["displayName"],
                    "consentLocation": e["consentLocation"],
                    "consentNotifications": e["consentNotifications"],
                    "isAffected": bool(lo and lo.get("isAffected")),
                    "matchLevel": lo.get("matchLevel") if lo else None,
                    "calculatedDistanceMeters": lo.get("distanceMeters") if lo else None,
                    "locationSource": lo.get("source") if lo else None,
                    "locationStale": _is_location_stale(lo.get("updatedAt")) if lo else True,
                    "latestResponse": rp.get("status") if rp else "awaiting",
                    "respondedAt": rp.get("respondedAt") if rp else None,
                }
            )
    return {"items": items, "privacyNote": "Precise participant GPS coordinates are not exposed to administrators."}


@router.get("/admin/diagnostics")
async def admin_diagnostics(
    exerciseId: str | None = Query(default=None),
    limit: int = Query(default=150, ge=1, le=500),
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Authorized admin/demo diagnostics showing distance, match, eligibility, and skip reasons."""
    repo = _admin_sim(store)
    fn = getattr(repo, "list_diagnostics", None)
    items = await executor.run(fn, exercise_id=exerciseId, limit=limit) if callable(fn) else []
    return {"items": items, "privacyNote": "Raw participant GPS coordinates and credentials are omitted."}


@router.get("/admin/checkins")
async def admin_checkins(
    exerciseId: str | None = Query(default=None),
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    return {"items": await executor.run(_admin_sim(store).list_responses, exerciseId)}


@router.get("/admin/sos")
async def admin_sos(
    exerciseId: str | None = Query(default=None),
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    return {"items": await executor.run(_admin_sim(store).list_exercise_sos, exerciseId)}


@router.post("/admin/sos/{sos_id}/acknowledge", dependencies=[Depends(require_csrf)])
async def admin_ack_sos(
    request: Request,
    sos_id: str,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    updated = await executor.run(repo.acknowledge_exercise_sos, sos_id, admin["id"], admin.get("name") or admin["email"])
    await executor.run(repo.log_admin_action, admin["id"], admin["email"], "ack_sos", target_type="sos", target_id=sos_id, summary="Acknowledged simulated SOS")
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "sos_acknowledged", "sosId": sos_id})
    return updated


@router.get("/admin/push-history")
async def admin_push_history(
    exerciseId: str | None = Query(default=None),
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    return {"items": await executor.run(_admin_sim(store).list_push_notifications, exercise_id=exerciseId)}


@router.get("/admin/audit-logs")
async def admin_audit_logs(
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    return {"items": await executor.run(_admin_sim(store).list_audit_logs)}


@router.get("/admin/system-status")
async def admin_system_status(
    request: Request,
    admin: dict[str, str] = Depends(require_admin),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    safety_engine = request.app.state.safety_engine
    db_health = await executor.run(store.health)
    ai_engine = getattr(request.app.state, "engine", None)
    ai_health = await executor.run(ai_engine.health) if ai_engine else {"status": "unavailable"}
    return {
        "database": db_health,
        "ai": ai_health,
        "fcm": _fcm(request).status_summary(),
        "sms": safety_engine.sms.status_summary(),
        "sachet": {
            "status": safety_engine.last_alert_sync_status,
            "lastRetrievedAt": safety_engine.last_alert_sync_at,
        },
        "adminWsConnections": _hub(request).connection_count(ADMIN_WS_ROOM),
    }


# ------------------------------------------------------------------ #
# Push Notification Device Registration & Test (Authenticated User)
# ------------------------------------------------------------------ #
@router.get("/push/status")
async def push_status(
    request: Request,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    devices = await executor.run(repo.list_user_push_tokens, user["id"], include_raw=False)
    return {"fcm": _fcm(request).status_summary(), "devices": devices}


@router.post("/push/register", status_code=201, dependencies=[Depends(require_csrf)])
async def push_register(
    body: PushRegisterRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    reg = await executor.run(repo.register_push_token, user["id"], body.token, device_label=body.deviceLabel, platform=body.platform)
    safety = _safety(store)
    if safety:
        await executor.run(safety.record_consent, user["id"], "push_notifications", True, {"platform": body.platform})
    return reg


@router.delete("/push/unregister", dependencies=[Depends(require_csrf)])
async def push_unregister(
    token: str | None = Query(default=None),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    removed = await executor.run(_admin_sim(store).unregister_push_token, user["id"], token)
    return {"removed": removed}


@router.post("/push/test", dependencies=[Depends(require_csrf)])
async def push_test_self(
    request: Request,
    lang: Literal["en", "hi", "te"] = Query(default="en"),
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    """Send a test simulation push strictly to the requesting user's OWN registered device(s)."""
    repo = _admin_sim(store)
    fcm = _fcm(request)
    title, body = render_sim_push(lang, "test", is_test=True)
    doc = await executor.run(
        repo.record_push_notification,
        {
            "dedupeKey": f"test:{user['id']}:{secrets.token_hex(6)}",
            "userId": user["id"],
            "exerciseId": None,
            "title": title,
            "body": body,
            "lang": lang,
            "status": "queued" if not fcm.is_configured else "submitted",
        },
    )
    if not fcm.is_configured:
        return {"status": "unconfigured", "notification": doc, "message": "Firebase credentials are not configured on the backend yet."}
    tokens = await executor.run(repo.list_user_push_tokens, user["id"], include_raw=True)
    if not tokens:
        await executor.run(repo.update_push_status, doc["id"], "failed", last_error="No registered devices for this account")
        return {"status": "no_devices", "notification": doc, "message": "Enable notifications on this device first."}
    accepted = 0
    for t in tokens:
        st, mid, err, invalid = await executor.run(
            lambda tok=t["token"]: fcm.send_web_push(
                token=tok,
                title=title,
                body=body,
                click_url="/settings",
                notification_id=doc["id"],
            )
        )
        if st == "provider_accepted":
            accepted += 1
            await executor.run(repo.update_push_status, doc["id"], "provider_accepted", provider_message_id=mid)
        elif invalid:
            await executor.run(repo.deactivate_push_token, t["token"])
    return {"status": "provider_accepted" if accepted else "failed", "acceptedCount": accepted, "notification": doc}


@router.post("/push/{notif_id}/ack", dependencies=[Depends(require_csrf)])
async def push_ack(
    request: Request,
    notif_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    updated = await executor.run(_admin_sim(store).update_push_status, notif_id, "device_acknowledged", user_id=user["id"])
    if not updated:
        raise ApiError(404, "NOT_FOUND", "Notification not found.")
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "push_acknowledged", "notifId": notif_id})
    return updated


@router.post("/push/{notif_id}/opened", dependencies=[Depends(require_csrf)])
async def push_opened(
    request: Request,
    notif_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    updated = await executor.run(_admin_sim(store).update_push_status, notif_id, "opened", user_id=user["id"])
    if not updated:
        raise ApiError(404, "NOT_FOUND", "Notification not found.")
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "push_opened", "notifId": notif_id})
    return updated


# ------------------------------------------------------------------ #
# Participant Exercise Enrollment, Geofencing & Response Endpoints
# ------------------------------------------------------------------ #
@router.post("/exercises/join", dependencies=[Depends(require_csrf)])
async def join_exercise(
    request: Request,
    body: ExerciseJoinRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    ex = None
    if body.token:
        ex = await executor.run(repo.find_exercise_by_invite_hash, hash_token(body.token.strip()))
    elif body.exerciseId:
        ex = await executor.run(repo.get_exercise, body.exerciseId)
    if not ex:
        raise ApiError(404, "NOT_FOUND", "Simulation exercise invitation is invalid or expired.")

    display = body.displayName or user.get("name") or user["email"].split("@")[0]
    enrollment = await executor.run(
        repo.enroll_participant,
        ex["id"],
        user["id"],
        display,
        consent_location=body.consentLocation,
        consent_notifications=body.consentNotifications,
    )
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "participant_joined", "exerciseId": ex["id"]})
    return {"exercise": ex, "enrollment": enrollment}


@router.get("/exercises/my")
async def my_exercises(
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    enrs = await executor.run(repo.list_user_enrollments, user["id"])
    items = []
    for e in enrs:
        ex = await executor.run(repo.get_exercise, e["exerciseId"])
        if ex:
            items.append({"exercise": ex, "enrollment": e})
    return {"items": items}


@router.get("/exercises/{exercise_id}")
async def get_exercise_detail(
    exercise_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    ex = await executor.run(repo.get_exercise, exercise_id)
    if not ex:
        raise ApiError(404, "NOT_FOUND", "Simulation exercise not found.")
    enr = await executor.run(repo.get_enrollment, exercise_id, user["id"])
    if not enr and user.get("role") != "ADMIN":
        raise ApiError(403, "FORBIDDEN", "Enroll in this exercise to view its alert details.")
    responses = [r for r in await executor.run(repo.list_responses, exercise_id) if r["userId"] == user["id"]]
    household_reminders = await executor.run(_household_reminders_for_user, store, user["id"])
    return {
        "exercise": ex,
        "enrollment": enr,
        "myResponses": responses[:10],
        "householdReminders": household_reminders,
    }


@router.post("/exercises/{exercise_id}/location", dependencies=[Depends(require_csrf)])
async def submit_exercise_location(
    request: Request,
    exercise_id: str,
    body: ExerciseLocationRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    enr = await executor.run(repo.get_enrollment, exercise_id, user["id"])
    if not enr or enr.get("status") != "enrolled":
        raise ApiError(403, "NOT_ENROLLED", "Join this exercise before checking your location.")
    if not enr.get("consentLocation"):
        raise ApiError(403, "CONSENT_REQUIRED", "Location consent is required for this exercise.")
    ex = await executor.run(repo.get_exercise, exercise_id)
    if not ex:
        raise ApiError(404, "NOT_FOUND", "Simulation exercise not found.")
    return await _evaluate_exercise_for_point(
        request,
        store,
        exercise=ex,
        enrollment=enr,
        lon=body.lon,
        lat=body.lat,
        accuracy_meters=body.accuracyMeters,
        source=body.source,
    )


@router.post("/exercises/{exercise_id}/respond", status_code=201, dependencies=[Depends(require_csrf)])
async def respond_exercise(
    request: Request,
    exercise_id: str,
    body: ExerciseResponseRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    enr = await executor.run(repo.get_enrollment, exercise_id, user["id"])
    if not enr or enr.get("status") != "enrolled":
        raise ApiError(403, "NOT_ENROLLED", "Join this exercise before responding.")
    doc = await executor.run(repo.record_response, exercise_id, user["id"], enr.get("displayName", "Participant"), body.status, body.note)
    if body.status == "safe":
        ftitle, fbody = "SIMULATION — Safety Confirmed", f"{enr.get('displayName', 'A family member')} confirmed they are safe during the exercise ({doc.get('respondedAt', '')}). No real emergency."
    else:
        ftitle, fbody = "SIMULATION — Assistance Requested", f"{enr.get('displayName', 'A family member')} reported '{body.status.replace('_', ' ')}' during the exercise. No real emergency."
    await _notify_authorized_family_members(
        request,
        store,
        actor_user_id=user["id"],
        actor_name=enr.get("displayName", "Participant"),
        title=ftitle,
        body=fbody,
        category="family_assistance",
        severity="moderate" if body.status == "safe" else "high",
        exercise_id=exercise_id,
    )
    await _hub(request).broadcast(
        ADMIN_WS_ROOM,
        "admin_update",
        {"event": "participant_response", "exerciseId": exercise_id, "status": body.status},
    )
    return doc


@router.post("/exercises/{exercise_id}/sos", status_code=201, dependencies=[Depends(require_csrf)])
async def trigger_exercise_sos(
    request: Request,
    exercise_id: str,
    body: ExerciseSosRequest,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    repo = _admin_sim(store)
    enr = await executor.run(repo.get_enrollment, exercise_id, user["id"])
    if not enr or enr.get("status") != "enrolled":
        raise ApiError(403, "NOT_ENROLLED", "Join this exercise before sending a simulated SOS.")
    doc = await executor.run(repo.create_exercise_sos, exercise_id, user["id"], enr.get("displayName", "Participant"), body.message)
    await _notify_authorized_family_members(
        request,
        store,
        actor_user_id=user["id"],
        actor_name=enr.get("displayName", "Participant"),
        title="SIMULATION — Assistance Requested (SOS)",
        body=f"{enr.get('displayName', 'A family member')} sent a simulated SOS: {body.message}. Does NOT contact 112.",
        category="family_sos",
        severity="severe",
        exercise_id=exercise_id,
    )
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "exercise_sos", "exerciseId": exercise_id, "sosId": doc["id"]})
    return {**doc, "disclaimer": "SIMULATION ONLY — does NOT contact 112 or real emergency services."}


@router.post("/exercises/{exercise_id}/withdraw", dependencies=[Depends(require_csrf)])
async def withdraw_exercise(
    request: Request,
    exercise_id: str,
    user: dict[str, str] = Depends(get_current_user),
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
) -> dict[str, Any]:
    await executor.run(_admin_sim(store).withdraw_participant, exercise_id, user["id"])
    await _hub(request).broadcast(ADMIN_WS_ROOM, "admin_update", {"event": "participant_withdrawn", "exerciseId": exercise_id})
    return {"withdrawn": True}


# ------------------------------------------------------------------ #
# Authenticated Admin WebSocket (Short-lived Ticket OR Same-Origin Cookie)
# ------------------------------------------------------------------ #
@router.post("/ws/tickets/admin", dependencies=[Depends(require_csrf)])
async def issue_admin_ws_ticket(
    request: Request,
    admin: dict[str, str] = Depends(require_admin),
) -> dict[str, Any]:
    """Issue a 30-second single-use ticket for direct WSS admin dashboard sync."""
    tickets = request.app.state.ws_tickets
    ticket, ttl = tickets.issue(user_id=admin["id"], role="ADMIN", scope="admin_dashboard")
    return {"ticket": ticket, "expiresIn": ttl}


@router.websocket("/ws/admin/dashboard")
async def admin_dashboard_ws(websocket: WebSocket) -> None:
    app = websocket.app
    settings: Settings = app.state.settings
    store = getattr(app.state, "store", None)
    executor: BoundedExecutor = app.state.executor
    hub: FamilyRealtimeHub = app.state.realtime_hub
    tickets = getattr(app.state, "ws_tickets", None)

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
        consumed = tickets.consume(raw_ticket, expected_scope="admin_dashboard")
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

    user = await executor.run(store.get_user, user_id)
    if not user or str(user.get("role") or "USER").upper() != "ADMIN":
        await websocket.close(code=4403, reason="Admin role required")
        return

    await hub.connect(ADMIN_WS_ROOM, str(user.get("id") or user.get("_id")), websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(ADMIN_WS_ROOM, websocket)
