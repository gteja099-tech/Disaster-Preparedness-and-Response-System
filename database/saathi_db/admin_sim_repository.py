"""MongoDB repositories for Admin Disaster Control Panel, Exercises, Push Tokens & Audit Logs.

Every simulated exercise is strictly isolated inside ``disaster_exercises`` and
permanently marked ``isSimulation: True``. Real official warnings in
``disaster_alerts`` are never modified or mixed with exercises.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo import ASCENDING, DESCENDING, GEOSPHERE, IndexModel, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from .exceptions import CONFLICT, INVALID, NOT_FOUND, StoreError, map_mongo_error
from .validators import new_id, serialize_doc as _raw_serialize_doc, utc_now

ADMIN_SIM_COLLECTION_NAMES: tuple[str, ...] = (
    "disaster_exercises",
    "exercise_enrollments",
    "exercise_locations",
    "exercise_responses",
    "exercise_sos",
    "push_tokens",
    "push_notifications",
    "admin_audit_logs",
    "exercise_diagnostics",
)


def _ser(doc: dict[str, Any]) -> dict[str, Any]:
    out = _raw_serialize_doc(doc)
    if "_id" in out and "id" not in out:
        out["id"] = str(out["_id"])
    return out


def _as_utc(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        raw = value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return None


def ensure_admin_sim_indexes(db: Database[dict[str, Any]]) -> dict[str, list[str]]:
    specs: dict[str, list[IndexModel]] = {
        "disaster_exercises": [
            IndexModel([("status", ASCENDING), ("createdAt", DESCENDING)], name="idx_de_status_created"),
            IndexModel([("expiresAt", ASCENDING)], name="idx_de_expires_at"),
            IndexModel([("inviteTokenHash", ASCENDING)], name="idx_de_invite_hash", sparse=True),
            IndexModel([("geometry", GEOSPHERE)], name="geo_de_geometry", sparse=True),
        ],
        "exercise_enrollments": [
            IndexModel([("exerciseId", ASCENDING), ("userId", ASCENDING)], name="uniq_ee_ex_user", unique=True),
            IndexModel([("userId", ASCENDING), ("status", ASCENDING)], name="idx_ee_user_status"),
        ],
        "exercise_locations": [
            IndexModel([("exerciseId", ASCENDING), ("userId", ASCENDING)], name="uniq_el_ex_user", unique=True),
            IndexModel([("location", GEOSPHERE)], name="geo_el_location"),
            IndexModel([("expiresAt", ASCENDING)], name="ttl_el_expires_at", expireAfterSeconds=0),
        ],
        "exercise_responses": [
            IndexModel([("exerciseId", ASCENDING), ("createdAt", DESCENDING)], name="idx_er_ex_created"),
            IndexModel([("exerciseId", ASCENDING), ("userId", ASCENDING)], name="idx_er_ex_user"),
        ],
        "exercise_sos": [
            IndexModel([("exerciseId", ASCENDING), ("status", ASCENDING), ("createdAt", DESCENDING)], name="idx_esos_ex_status"),
        ],
        "push_tokens": [
            IndexModel([("token", ASCENDING)], name="uniq_pt_token", unique=True),
            IndexModel([("userId", ASCENDING), ("active", ASCENDING)], name="idx_pt_user_active"),
        ],
        "push_notifications": [
            IndexModel([("dedupeKey", ASCENDING)], name="uniq_pn_dedupe", unique=True),
            IndexModel([("exerciseId", ASCENDING), ("createdAt", DESCENDING)], name="idx_pn_ex_created"),
            IndexModel([("userId", ASCENDING), ("createdAt", DESCENDING)], name="idx_pn_user_created"),
        ],
        "admin_audit_logs": [
            IndexModel([("createdAt", DESCENDING)], name="idx_aal_created"),
            IndexModel([("actorId", ASCENDING), ("createdAt", DESCENDING)], name="idx_aal_actor"),
        ],
        "exercise_diagnostics": [
            IndexModel([("createdAt", DESCENDING)], name="idx_ed_created"),
            IndexModel([("exerciseId", ASCENDING), ("createdAt", DESCENDING)], name="idx_ed_ex_created"),
        ],
    }
    created: dict[str, list[str]] = {}
    try:
        for col_name, models in specs.items():
            created[col_name] = list(db[col_name].create_indexes(models))
    except PyMongoError as exc:
        raise map_mongo_error(exc, context="admin sim index creation") from exc
    return created


class AdminSimRepository:
    """Data access layer for controlled disaster exercises, FCM tokens & admin audit logs."""

    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self._db = db
        self.exercises = db["disaster_exercises"]
        self.enrollments = db["exercise_enrollments"]
        self.locations = db["exercise_locations"]
        self.responses = db["exercise_responses"]
        self.sos = db["exercise_sos"]
        self.push_tokens = db["push_tokens"]
        self.push_notifications = db["push_notifications"]
        self.audit_logs = db["admin_audit_logs"]
        self.diagnostics = db["exercise_diagnostics"]

    # --- Audit Logs ---
    def log_admin_action(
        self,
        actor_id: str,
        actor_email: str,
        action: str,
        *,
        target_type: str = "exercise",
        target_id: str | None = None,
        summary: str = "",
    ) -> dict[str, Any]:
        doc = {
            "_id": new_id(),
            "actorId": actor_id,
            "actorEmail": actor_email,
            "action": str(action)[:80],
            "targetType": str(target_type)[:60],
            "targetId": str(target_id)[:128] if target_id else None,
            "summary": str(summary)[:400],
            "createdAt": utc_now(),
        }
        try:
            self.audit_logs.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="admin audit log") from exc
        return _ser(doc)

    def list_audit_logs(self, *, limit: int = 100) -> list[dict[str, Any]]:
        try:
            cursor = self.audit_logs.find({}).sort("createdAt", DESCENDING).limit(limit)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list audit logs") from exc

    # --- Disaster Exercises ---
    def create_exercise(self, created_by: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        starts_at = _as_utc(payload.get("startsAt")) or now
        expires_at = _as_utc(payload.get("expiresAt")) or (starts_at + timedelta(hours=2))
        if expires_at <= starts_at:
            raise StoreError(INVALID, "Expiration time must be after start time.")
        status = str(payload.get("status", "draft"))
        if status not in {"draft", "scheduled", "active"}:
            status = "draft"
        doc: dict[str, Any] = {
            "_id": new_id(),
            "name": str(payload["name"]).strip()[:120],
            "label": "SIMULATION — NO REAL EMERGENCY",
            "isSimulation": True,
            "hazardType": str(payload["hazardType"]),
            "locationName": str(payload.get("locationName", "")).strip()[:160],
            "center": {
                "type": "Point",
                "coordinates": [float(payload["lon"]), float(payload["lat"])],
            },
            "radiusMeters": float(payload["radiusMeters"]) if payload.get("radiusMeters") else None,
            "geometry": payload.get("geometry"),
            "severity": str(payload.get("severity", "moderate")).lower(),
            "startsAt": starts_at,
            "expiresAt": expires_at,
            "language": str(payload.get("language", "en")),
            "channels": list(payload.get("channels") or ["in_app", "fcm", "demo_sms"]),
            "precautionSet": list(payload.get("precautionSet") or []),
            "precautionSources": list(payload.get("precautionSources") or []),
            "status": status,
            "inviteTokenHash": payload.get("inviteTokenHash"),
            "inviteExpiresAt": _as_utc(payload.get("inviteExpiresAt")),
            "createdBy": created_by,
            "activatedAt": now if status == "active" else None,
            "endedAt": None,
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            self.exercises.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="create exercise") from exc
        out = _ser(doc)
        out.pop("inviteTokenHash", None)
        return out

    def get_exercise(self, exercise_id: str, *, include_token_hash: bool = False) -> dict[str, Any] | None:
        try:
            doc = self.exercises.find_one({"_id": exercise_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get exercise") from exc
        if not doc:
            return None
        out = _ser(doc)
        if not include_token_hash:
            out.pop("inviteTokenHash", None)
        return out

    def find_exercise_by_invite_hash(self, token_hash: str) -> dict[str, Any] | None:
        try:
            doc = self.exercises.find_one({"inviteTokenHash": token_hash})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="find exercise by invite") from exc
        if not doc:
            return None
        exp = _as_utc(doc.get("inviteExpiresAt") or doc.get("expiresAt"))
        if exp and exp <= utc_now():
            raise StoreError(CONFLICT, "This exercise invitation link has expired.")
        out = _ser(doc)
        out.pop("inviteTokenHash", None)
        return out

    def list_exercises(self, *, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status
        try:
            cursor = self.exercises.find(query).sort("createdAt", DESCENDING).limit(limit)
            out = []
            for d in cursor:
                item = _ser(d)
                item.pop("inviteTokenHash", None)
                out.append(item)
            return out
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list exercises") from exc

    def update_exercise(self, exercise_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        allowed_keys = {
            "name",
            "hazardType",
            "locationName",
            "center",
            "radiusMeters",
            "geometry",
            "severity",
            "startsAt",
            "expiresAt",
            "language",
            "channels",
            "precautionSet",
            "status",
            "inviteTokenHash",
            "inviteExpiresAt",
            "activatedAt",
            "endedAt",
        }
        updates = {k: v for k, v in patch.items() if k in allowed_keys}
        updates["updatedAt"] = utc_now()
        try:
            doc = self.exercises.find_one_and_update(
                {"_id": exercise_id},
                {"$set": updates},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="update exercise") from exc
        if not doc:
            raise StoreError(NOT_FOUND, "Simulation exercise not found.")
        out = _ser(doc)
        out.pop("inviteTokenHash", None)
        return out

    def expire_stale_exercises(self) -> int:
        now = utc_now()
        try:
            res = self.exercises.update_many(
                {"status": {"$in": ["active", "scheduled"]}, "expiresAt": {"$lte": now}},
                {"$set": {"status": "ended", "endedAt": now, "updatedAt": now}},
            )
            return res.modified_count
        except PyMongoError:
            return 0

    # --- Enrollments ---
    def enroll_participant(
        self,
        exercise_id: str,
        user_id: str,
        display_name: str,
        *,
        consent_location: bool,
        consent_notifications: bool,
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "exerciseId": exercise_id,
            "userId": user_id,
            "displayName": (display_name or "Participant").strip()[:100],
            "consentLocation": bool(consent_location),
            "consentNotifications": bool(consent_notifications),
            "status": "enrolled",
            "withdrawnAt": None,
            "updatedAt": now,
        }
        try:
            updated = self.enrollments.find_one_and_update(
                {"exerciseId": exercise_id, "userId": user_id},
                {"$set": doc, "$setOnInsert": {"_id": new_id(), "joinedAt": now}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            return _ser(updated)  # type: ignore[arg-type]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="enroll participant") from exc

    def withdraw_participant(self, exercise_id: str, user_id: str) -> None:
        now = utc_now()
        try:
            self.enrollments.update_one(
                {"exerciseId": exercise_id, "userId": user_id},
                {
                    "$set": {
                        "status": "withdrawn",
                        "consentLocation": False,
                        "consentNotifications": False,
                        "withdrawnAt": now,
                        "updatedAt": now,
                    }
                },
            )
            self.locations.delete_one({"exerciseId": exercise_id, "userId": user_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="withdraw participant") from exc

    def get_enrollment(self, exercise_id: str, user_id: str) -> dict[str, Any] | None:
        try:
            doc = self.enrollments.find_one({"exerciseId": exercise_id, "userId": user_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get enrollment") from exc
        return _ser(doc) if doc else None

    def list_enrollments(self, exercise_id: str, *, active_only: bool = True) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"exerciseId": exercise_id}
        if active_only:
            query["status"] = "enrolled"
        try:
            cursor = self.enrollments.find(query).sort("joinedAt", DESCENDING)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list enrollments") from exc

    def list_user_enrollments(self, user_id: str) -> list[dict[str, Any]]:
        try:
            cursor = self.enrollments.find({"userId": user_id, "status": "enrolled"}).sort("joinedAt", DESCENDING)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list user enrollments") from exc

    # --- Exercise Locations (short retention TTL; NEVER returned to admin as raw GPS by default) ---
    def upsert_exercise_location(
        self,
        exercise_id: str,
        user_id: str,
        lon: float,
        lat: float,
        *,
        accuracy_meters: float | None,
        source: str,
        is_affected: bool,
        match_level: str | None,
        distance_meters: float | None,
        expires_at: datetime,
    ) -> dict[str, Any]:
        now = utc_now()
        exp = _as_utc(expires_at) or (now + timedelta(hours=2))
        doc = {
            "exerciseId": exercise_id,
            "userId": user_id,
            "location": {"type": "Point", "coordinates": [float(lon), float(lat)]},
            "accuracyMeters": float(accuracy_meters) if accuracy_meters is not None else None,
            "source": source if source in {"gps", "simulated"} else "gps",
            "isAffected": bool(is_affected),
            "matchLevel": match_level,
            "distanceMeters": distance_meters,
            "expiresAt": exp,
            "updatedAt": now,
        }
        try:
            updated = self.locations.find_one_and_update(
                {"exerciseId": exercise_id, "userId": user_id},
                {"$set": doc, "$setOnInsert": {"_id": new_id()}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            return _ser(updated)  # type: ignore[arg-type]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="upsert exercise location") from exc

    def list_exercise_locations_internal(self, exercise_id: str) -> list[dict[str, Any]]:
        now = utc_now()
        try:
            cursor = self.locations.find({"exerciseId": exercise_id, "expiresAt": {"$gt": now}})
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list exercise locations") from exc

    # --- Responses (Safety Check-Ins during Exercise) ---
    def record_response(
        self,
        exercise_id: str,
        user_id: str,
        display_name: str,
        status: str,
        note: str = "",
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "_id": new_id(),
            "exerciseId": exercise_id,
            "userId": user_id,
            "displayName": (display_name or "Participant").strip()[:100],
            "status": status,
            "note": str(note)[:300],
            "respondedAt": now if status != "awaiting" else None,
            "createdAt": now,
        }
        try:
            self.responses.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="record exercise response") from exc
        return _ser(doc)

    def list_responses(self, exercise_id: str | None = None, *, limit: int = 100) -> list[dict[str, Any]]:
        query = {"exerciseId": exercise_id} if exercise_id else {}
        try:
            cursor = self.responses.find(query).sort("createdAt", DESCENDING).limit(limit)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list exercise responses") from exc

    # --- Simulated SOS during Exercise ---
    def create_exercise_sos(self, exercise_id: str, user_id: str, display_name: str, message: str = "") -> dict[str, Any]:
        now = utc_now()
        doc = {
            "_id": new_id(),
            "exerciseId": exercise_id,
            "userId": user_id,
            "displayName": (display_name or "Participant").strip()[:100],
            "message": str(message)[:400],
            "status": "active",
            "isSimulation": True,
            "acknowledgedBy": [],
            "createdAt": now,
            "resolvedAt": None,
        }
        try:
            self.sos.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="create exercise sos") from exc
        return _ser(doc)

    def list_exercise_sos(self, exercise_id: str | None = None, *, status: str | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if exercise_id:
            query["exerciseId"] = exercise_id
        if status:
            query["status"] = status
        try:
            cursor = self.sos.find(query).sort("createdAt", DESCENDING).limit(100)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list exercise sos") from exc

    def acknowledge_exercise_sos(self, sos_id: str, actor_id: str, actor_name: str) -> dict[str, Any]:
        now = utc_now()
        try:
            doc = self.sos.find_one({"_id": sos_id})
            if not doc:
                raise StoreError(NOT_FOUND, "Simulated SOS not found.")
            acks = list(doc.get("acknowledgedBy") or [])
            if not any(a.get("userId") == actor_id for a in acks):
                acks.append({"userId": actor_id, "displayName": actor_name, "at": now.isoformat().replace("+00:00", "Z")})
            updated = self.sos.find_one_and_update(
                {"_id": sos_id},
                {"$set": {"acknowledgedBy": acks, "status": "acknowledged"}},
                return_document=ReturnDocument.AFTER,
            )
            return _ser(updated)  # type: ignore[arg-type]
        except StoreError:
            raise
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="ack exercise sos") from exc

    # --- FCM Push Tokens & Delivery Tracking ---
    def register_push_token(
        self,
        user_id: str,
        token: str,
        *,
        device_label: str = "Web browser",
        platform: str = "web",
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "userId": user_id,
            "token": token.strip(),
            "deviceLabel": device_label.strip()[:80],
            "platform": platform[:20],
            "active": True,
            "updatedAt": now,
        }
        try:
            updated = self.push_tokens.find_one_and_update(
                {"token": doc["token"]},
                {"$set": doc, "$setOnInsert": {"_id": new_id(), "createdAt": now}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            out = _ser(updated)  # type: ignore[arg-type]
            out["tokenPreview"] = f"…{doc['token'][-8:]}" if len(doc["token"]) >= 8 else "***"
            out.pop("token", None)
            return out
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="register push token") from exc

    def unregister_push_token(self, user_id: str, token: str | None = None) -> int:
        query: dict[str, Any] = {"userId": user_id}
        if token:
            query["token"] = token.strip()
        try:
            return self.push_tokens.delete_many(query).deleted_count
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="unregister push token") from exc

    def deactivate_push_token(self, token: str) -> None:
        try:
            self.push_tokens.update_one({"token": token}, {"$set": {"active": False, "updatedAt": utc_now()}})
        except PyMongoError:
            pass

    def list_user_push_tokens(self, user_id: str, *, include_raw: bool = False) -> list[dict[str, Any]]:
        try:
            cursor = self.push_tokens.find({"userId": user_id, "active": True}).sort("updatedAt", DESCENDING)
            out = []
            for d in cursor:
                item = _ser(d)
                raw = str(item.get("token") or "")
                item["tokenPreview"] = f"…{raw[-8:]}" if len(raw) >= 8 else "***"
                if not include_raw:
                    item.pop("token", None)
                out.append(item)
            return out
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list push tokens") from exc

    def record_push_notification(self, entry: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now()
        doc = {
            "_id": new_id(),
            "dedupeKey": str(entry["dedupeKey"]),
            "userId": entry["userId"],
            "exerciseId": entry.get("exerciseId"),
            "channel": "fcm",
            "title": str(entry["title"])[:160],
            "body": str(entry["body"])[:400],
            "lang": str(entry.get("lang", "en")),
            "status": str(entry.get("status", "queued")),
            "providerMessageId": entry.get("providerMessageId"),
            "lastError": entry.get("lastError"),
            "acknowledgedAt": None,
            "openedAt": None,
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            self.push_notifications.insert_one(doc)
            return _ser(doc)
        except DuplicateKeyError:
            return None
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="record push notification") from exc

    def update_push_status(
        self,
        notif_id: str,
        status: str,
        *,
        user_id: str | None = None,
        provider_message_id: str | None = None,
        last_error: str | None = None,
    ) -> dict[str, Any] | None:
        now = utc_now()
        patch: dict[str, Any] = {"status": status, "updatedAt": now}
        if provider_message_id is not None:
            patch["providerMessageId"] = provider_message_id
        if last_error is not None:
            patch["lastError"] = last_error[:240]
        if status == "device_acknowledged":
            patch["acknowledgedAt"] = now
        if status == "opened":
            patch["openedAt"] = now
        query: dict[str, Any] = {"_id": notif_id}
        if user_id:
            query["userId"] = user_id
        try:
            doc = self.push_notifications.find_one_and_update(
                query,
                {"$set": patch},
                return_document=ReturnDocument.AFTER,
            )
            return _ser(doc) if doc else None
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="update push status") from exc

    def list_push_notifications(self, *, exercise_id: str | None = None, user_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if exercise_id:
            query["exerciseId"] = exercise_id
        if user_id:
            query["userId"] = user_id
        try:
            cursor = self.push_notifications.find(query).sort("createdAt", DESCENDING).limit(limit)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list push notifications") from exc

    # --- Simulation Diagnostics (Admin/Demo Only) ---
    def record_diagnostic(self, entry: dict[str, Any]) -> dict[str, Any]:
        doc = {
            "_id": new_id(),
            **entry,
            "createdAt": utc_now(),
        }
        try:
            self.diagnostics.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="record diagnostic") from exc
        return _ser(doc)

    def list_diagnostics(self, *, exercise_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"exerciseId": exercise_id} if exercise_id else {}
        try:
            cursor = self.diagnostics.find(query).sort("createdAt", DESCENDING).limit(limit)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list diagnostics") from exc

    # --- Dashboard Real-Time Aggregates (Zero raw GPS exposed!) ---
    def get_dashboard_stats(self) -> dict[str, Any]:
        self.expire_stale_exercises()
        try:
            active_ex = list(self.exercises.find({"status": "active"}))
            scheduled_count = self.exercises.count_documents({"status": "scheduled"})
            active_ids = [e["_id"] for e in active_ex]
            enrolled = self.enrollments.count_documents({"status": "enrolled"})
            enrolled_docs = list(self.enrollments.find({"status": "enrolled"}, {"exerciseId": 1, "userId": 1}))
            enrolled_keys = {(e["exerciseId"], e["userId"]) for e in enrolled_docs}
            loc_docs = (
                list(self.locations.find({"exerciseId": {"$in": active_ids}}, {"exerciseId": 1, "userId": 1, "isAffected": 1}))
                if active_ids
                else []
            )
            loc_map = {(l["exerciseId"], l["userId"]): bool(l.get("isAffected")) for l in loc_docs}
            affected = sum(1 for v in loc_map.values() if v)
            outside = sum(1 for v in loc_map.values() if not v)
            unknown_loc = sum(1 for k in enrolled_keys if k not in loc_map)
            push_submitted = self.push_notifications.count_documents({"status": {"$in": ["submitted", "provider_accepted", "device_acknowledged", "opened"]}})
            push_accepted = self.push_notifications.count_documents({"status": {"$in": ["provider_accepted", "device_acknowledged", "opened"]}})
            push_acked = self.push_notifications.count_documents({"status": {"$in": ["device_acknowledged", "opened"]}})
            push_failed = self.push_notifications.count_documents({"status": "failed"})

            # Latest response per (exerciseId, userId)
            latest_map: dict[tuple[str, str], str] = {}
            for r in self.responses.find({}).sort("createdAt", DESCENDING).limit(1000):
                key = (r["exerciseId"], r["userId"])
                if key not in latest_map:
                    latest_map[key] = r["status"]

            safe = sum(1 for v in latest_map.values() if v == "safe")
            help_req = sum(1 for v in latest_map.values() if v in {"help_needed", "cannot_move", "contact_me"})
            awaiting = sum(1 for k in enrolled_keys if k not in latest_map or latest_map[k] == "awaiting")
            active_sos = self.sos.count_documents({"status": "active"})

            return {
                "activeSimulations": len(active_ex),
                "scheduledSimulations": scheduled_count,
                "enrolledParticipants": enrolled,
                "affectedParticipants": affected,
                "outsideParticipants": outside,
                "unknownLocationParticipants": unknown_loc,
                "pushSubmitted": push_submitted,
                "pushProviderAccepted": push_accepted,
                "pushAcknowledged": push_acked,
                "pushFailed": push_failed,
                "confirmedSafe": safe,
                "assistanceRequested": help_req,
                "awaitingResponse": awaiting,
                "activeSos": active_sos,
            }
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="admin dashboard stats") from exc
