"""MongoDB repositories for the Saathi Family Safety Network.

All collections are backward-compatible additions alongside ``users``,
``sessions``, and ``plans``. Raw invitation tokens and raw phone numbers
are never logged or stored in plain text when hashed/masked variants suffice.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo import ASCENDING, DESCENDING, GEOSPHERE, IndexModel, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from .exceptions import CONFLICT, DUPLICATE, INVALID, NOT_FOUND, StoreError, map_mongo_error
from .validators import new_id, serialize_doc as _raw_serialize_doc, utc_now

SAFETY_COLLECTION_NAMES: tuple[str, ...] = (
    "family_groups",
    "family_memberships",
    "family_invitations",
    "location_shares",
    "current_locations",
    "saved_locations",
    "disaster_alerts",
    "alert_matches",
    "notification_preferences",
    "notification_outbox",
    "notification_history",
    "sos_events",
    "safety_checkins",
    "consent_records",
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


def ensure_safety_indexes(db: Database[dict[str, Any]]) -> dict[str, list[str]]:
    """Idempotently create geospatial, unique, TTL, and query indexes for safety collections."""
    specs: dict[str, list[IndexModel]] = {
        "family_groups": [
            IndexModel([("ownerId", ASCENDING), ("updatedAt", DESCENDING)], name="idx_fg_owner_updated"),
            IndexModel([("isDemo", ASCENDING), ("ownerId", ASCENDING)], name="idx_fg_demo_owner"),
        ],
        "family_memberships": [
            IndexModel(
                [("familyId", ASCENDING), ("userId", ASCENDING)],
                name="uniq_fm_family_user",
                unique=True,
            ),
            IndexModel([("userId", ASCENDING), ("status", ASCENDING)], name="idx_fm_user_status"),
        ],
        "family_invitations": [
            IndexModel([("tokenHash", ASCENDING)], name="uniq_fi_token_hash", unique=True),
            IndexModel([("familyId", ASCENDING), ("createdAt", DESCENDING)], name="idx_fi_family"),
            IndexModel([("expiresAt", ASCENDING)], name="ttl_fi_expires_at", expireAfterSeconds=0),
        ],
        "location_shares": [
            IndexModel([("userId", ASCENDING), ("isDemo", ASCENDING)], name="uniq_ls_user_demo", unique=True),
            IndexModel([("familyIds", ASCENDING)], name="idx_ls_family_ids"),
            IndexModel([("expiresAt", ASCENDING)], name="idx_ls_expires_at"),
        ],
        "current_locations": [
            IndexModel([("userId", ASCENDING), ("isDemo", ASCENDING)], name="uniq_cl_user_demo", unique=True),
            IndexModel([("location", GEOSPHERE)], name="geo_cl_location"),
            IndexModel([("expiresAt", ASCENDING)], name="ttl_cl_expires_at", expireAfterSeconds=0),
        ],
        "saved_locations": [
            IndexModel([("ownerId", ASCENDING), ("updatedAt", DESCENDING)], name="idx_sl_owner_updated"),
            IndexModel([("location", GEOSPHERE)], name="geo_sl_location"),
            IndexModel([("monitoringEnabled", ASCENDING), ("isDemo", ASCENDING)], name="idx_sl_monitoring"),
        ],
        "disaster_alerts": [
            IndexModel([("officialId", ASCENDING), ("isDemo", ASCENDING)], name="uniq_da_official_demo", unique=True),
            IndexModel([("expiresAt", ASCENDING)], name="idx_da_expires_at"),
            IndexModel([("hazardType", ASCENDING), ("severity", ASCENDING)], name="idx_da_hazard_sev"),
            IndexModel([("geometry", GEOSPHERE)], name="geo_da_geometry", sparse=True),
        ],
        "alert_matches": [
            IndexModel([("dedupeKey", ASCENDING)], name="uniq_am_dedupe", unique=True),
            IndexModel([("userId", ASCENDING), ("matchedAt", DESCENDING)], name="idx_am_user_matched"),
        ],
        "notification_preferences": [
            IndexModel([("userId", ASCENDING)], name="uniq_np_user", unique=True),
        ],
        "notification_outbox": [
            IndexModel([("dedupeKey", ASCENDING)], name="uniq_no_dedupe", unique=True),
            IndexModel([("userId", ASCENDING), ("createdAt", DESCENDING)], name="idx_no_user_created"),
            IndexModel([("status", ASCENDING), ("createdAt", ASCENDING)], name="idx_no_status_created"),
        ],
        "notification_history": [
            IndexModel([("userId", ASCENDING), ("createdAt", DESCENDING)], name="idx_nh_user_created"),
            IndexModel([("userId", ASCENDING), ("read", ASCENDING)], name="idx_nh_user_read"),
        ],
        "sos_events": [
            IndexModel([("familyIds", ASCENDING), ("status", ASCENDING), ("createdAt", DESCENDING)], name="idx_sos_family_status"),
            IndexModel([("requesterId", ASCENDING), ("createdAt", DESCENDING)], name="idx_sos_requester"),
        ],
        "safety_checkins": [
            IndexModel([("familyId", ASCENDING), ("createdAt", DESCENDING)], name="idx_sc_family_created"),
            IndexModel([("userId", ASCENDING), ("createdAt", DESCENDING)], name="idx_sc_user_created"),
        ],
        "consent_records": [
            IndexModel([("userId", ASCENDING), ("scope", ASCENDING), ("updatedAt", DESCENDING)], name="idx_cr_user_scope"),
        ],
    }

    created: dict[str, list[str]] = {}
    try:
        for col_name, models in specs.items():
            created[col_name] = list(db[col_name].create_indexes(models))
    except PyMongoError as exc:
        raise map_mongo_error(exc, context="safety index creation") from exc
    return created


class SafetyRepository:
    """Data-access layer covering Family Safety Network collections."""

    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self._db = db
        self.families = db["family_groups"]
        self.memberships = db["family_memberships"]
        self.invitations = db["family_invitations"]
        self.location_shares = db["location_shares"]
        self.current_locations = db["current_locations"]
        self.saved_locations = db["saved_locations"]
        self.disaster_alerts = db["disaster_alerts"]
        self.alert_matches = db["alert_matches"]
        self.notification_prefs = db["notification_preferences"]
        self.notification_outbox = db["notification_outbox"]
        self.notification_history = db["notification_history"]
        self.sos_events = db["sos_events"]
        self.safety_checkins = db["safety_checkins"]
        self.consent_records = db["consent_records"]

    # ------------------------------------------------------------------ #
    # Consent records
    # ------------------------------------------------------------------ #
    def record_consent(
        self,
        user_id: str,
        scope: str,
        granted: bool,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        doc: dict[str, Any] = {
            "_id": new_id(),
            "userId": user_id,
            "scope": str(scope)[:64],
            "granted": bool(granted),
            "details": details or {},
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            self.consent_records.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="record consent") from exc
        return _ser(doc)

    def list_consents(self, user_id: str) -> list[dict[str, Any]]:
        try:
            cursor = self.consent_records.find({"userId": user_id}).sort("updatedAt", DESCENDING).limit(100)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list consents") from exc

    # ------------------------------------------------------------------ #
    # Family Groups & Memberships
    # ------------------------------------------------------------------ #
    def create_family(
        self,
        owner_id: str,
        owner_display_name: str,
        name: str,
        *,
        require_approval: bool = False,
        is_demo: bool = False,
    ) -> dict[str, Any]:
        now = utc_now()
        family_id = new_id()
        group_doc = {
            "_id": family_id,
            "name": name.strip()[:100],
            "ownerId": owner_id,
            "requireApproval": bool(require_approval),
            "isDemo": bool(is_demo),
            "createdAt": now,
            "updatedAt": now,
        }
        membership_doc = {
            "_id": new_id(),
            "familyId": family_id,
            "userId": owner_id,
            "role": "owner",
            "status": "active",
            "displayName": (owner_display_name or "Owner").strip()[:100],
            "isDemo": bool(is_demo),
            "joinedAt": now,
            "updatedAt": now,
        }
        try:
            self.families.insert_one(group_doc)
            self.memberships.insert_one(membership_doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="create family") from exc
        result = _ser(group_doc)
        result["role"] = "owner"
        result["memberCount"] = 1
        return result

    def get_family(self, family_id: str) -> dict[str, Any] | None:
        try:
            doc = self.families.find_one({"_id": family_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get family") from exc
        return _ser(doc) if doc else None

    def get_membership(self, family_id: str, user_id: str) -> dict[str, Any] | None:
        try:
            doc = self.memberships.find_one({"familyId": family_id, "userId": user_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get membership") from exc
        return _ser(doc) if doc else None

    def list_user_families(self, user_id: str, *, include_demo: bool = True) -> list[dict[str, Any]]:
        try:
            memberships = list(
                self.memberships.find({"userId": user_id, "status": "active"}).sort("joinedAt", ASCENDING)
            )
            if not memberships:
                return []
            fam_ids = [m["familyId"] for m in memberships]
            role_by_fam = {m["familyId"]: m["role"] for m in memberships}
            query: dict[str, Any] = {"_id": {"$in": fam_ids}}
            if not include_demo:
                query["isDemo"] = {"$ne": True}
            groups = list(self.families.find(query).sort("updatedAt", DESCENDING))
            out: list[dict[str, Any]] = []
            for g in groups:
                item = _ser(g)
                item["role"] = role_by_fam.get(g["_id"], "member")
                item["memberCount"] = self.memberships.count_documents(
                    {"familyId": g["_id"], "status": "active"}
                )
                item["pendingCount"] = self.memberships.count_documents(
                    {"familyId": g["_id"], "status": "pending"}
                )
                out.append(item)
            return out
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list user families") from exc

    def update_family(self, family_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        allowed = {k: v for k, v in patch.items() if k in {"name", "requireApproval", "ownerId"}}
        allowed["updatedAt"] = utc_now()
        try:
            doc = self.families.find_one_and_update(
                {"_id": family_id},
                {"$set": allowed},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="update family") from exc
        if not doc:
            raise StoreError(NOT_FOUND, "Family group not found.")
        return _ser(doc)

    def delete_family(self, family_id: str) -> bool:
        try:
            res = self.families.delete_one({"_id": family_id})
            self.memberships.delete_many({"familyId": family_id})
            self.invitations.delete_many({"familyId": family_id})
            self.safety_checkins.delete_many({"familyId": family_id})
            # Strip familyId from any location_shares referencing this deleted group
            self.location_shares.update_many(
                {"familyIds": family_id},
                {"$pull": {"familyIds": family_id}},
            )
            return res.deleted_count == 1
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="delete family") from exc

    def list_family_members(self, family_id: str, *, include_pending: bool = False) -> list[dict[str, Any]]:
        statuses = ["active", "pending"] if include_pending else ["active"]
        try:
            cursor = self.memberships.find(
                {"familyId": family_id, "status": {"$in": statuses}}
            ).sort("joinedAt", ASCENDING)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list family members") from exc

    def upsert_membership(
        self,
        family_id: str,
        user_id: str,
        display_name: str,
        role: str = "member",
        status: str = "active",
        *,
        is_demo: bool = False,
    ) -> dict[str, Any]:
        now = utc_now()
        try:
            existing = self.memberships.find_one({"familyId": family_id, "userId": user_id})
            if existing:
                doc = self.memberships.find_one_and_update(
                    {"_id": existing["_id"]},
                    {
                        "$set": {
                            "role": role,
                            "status": status,
                            "displayName": display_name.strip()[:100],
                            "updatedAt": now,
                        }
                    },
                    return_document=ReturnDocument.AFTER,
                )
                return _ser(doc)  # type: ignore[arg-type]
            doc = {
                "_id": new_id(),
                "familyId": family_id,
                "userId": user_id,
                "role": role,
                "status": status,
                "displayName": display_name.strip()[:100],
                "isDemo": bool(is_demo),
                "joinedAt": now,
                "updatedAt": now,
            }
            self.memberships.insert_one(doc)
            return _ser(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="upsert membership") from exc

    def update_membership(self, family_id: str, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        allowed = {k: v for k, v in patch.items() if k in {"role", "status", "displayName"}}
        allowed["updatedAt"] = utc_now()
        try:
            doc = self.memberships.find_one_and_update(
                {"familyId": family_id, "userId": user_id},
                {"$set": allowed},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="update membership") from exc
        if not doc:
            raise StoreError(NOT_FOUND, "Family membership not found.")
        return _ser(doc)

    def remove_member(self, family_id: str, user_id: str) -> bool:
        try:
            res = self.memberships.delete_one({"familyId": family_id, "userId": user_id})
            self.location_shares.update_many(
                {"userId": user_id},
                {"$pull": {"familyIds": family_id}},
            )
            return res.deleted_count == 1
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="remove member") from exc

    # ------------------------------------------------------------------ #
    # Invitations (stored strictly by SHA-256 hash)
    # ------------------------------------------------------------------ #
    def create_invitation(
        self,
        family_id: str,
        token_hash: str,
        created_by: str,
        *,
        role: str = "member",
        single_use: bool = True,
        max_uses: int = 1,
        expires_at: datetime,
        is_demo: bool = False,
    ) -> dict[str, Any]:
        doc = {
            "_id": new_id(),
            "familyId": family_id,
            "tokenHash": token_hash,
            "createdBy": created_by,
            "role": role,
            "singleUse": bool(single_use),
            "usedCount": 0,
            "maxUses": max(1, int(max_uses)),
            "revoked": False,
            "expiresAt": _as_utc(expires_at) or (utc_now() + timedelta(hours=24)),
            "isDemo": bool(is_demo),
            "createdAt": utc_now(),
        }
        try:
            self.invitations.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="create invitation") from exc
        out = _ser(doc)
        out.pop("tokenHash", None)
        return out

    def list_invitations(self, family_id: str) -> list[dict[str, Any]]:
        try:
            cursor = self.invitations.find({"familyId": family_id, "revoked": False}).sort(
                "createdAt", DESCENDING
            )
            out = []
            for d in cursor:
                item = _ser(d)
                item.pop("tokenHash", None)
                out.append(item)
            return out
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list invitations") from exc

    def consume_invitation(self, token_hash: str) -> dict[str, Any]:
        now = utc_now()
        try:
            doc = self.invitations.find_one({"tokenHash": token_hash})
            if not doc:
                raise StoreError(NOT_FOUND, "Invitation link is invalid.")
            if doc.get("revoked"):
                raise StoreError(CONFLICT, "Invitation has been revoked.")
            expires = _as_utc(doc.get("expiresAt"))
            if not expires or expires <= now:
                raise StoreError(CONFLICT, "Invitation has expired.")
            if doc.get("usedCount", 0) >= doc.get("maxUses", 1):
                raise StoreError(CONFLICT, "Invitation has already been used.")
            updated = self.invitations.find_one_and_update(
                {
                    "_id": doc["_id"],
                    "revoked": False,
                    "usedCount": {"$lt": doc.get("maxUses", 1)},
                },
                {"$inc": {"usedCount": 1}},
                return_document=ReturnDocument.AFTER,
            )
            if not updated:
                raise StoreError(CONFLICT, "Invitation is no longer available.")
            out = _ser(updated)
            out.pop("tokenHash", None)
            return out
        except StoreError:
            raise
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="consume invitation") from exc

    def revoke_invitation(self, family_id: str, invite_id: str) -> bool:
        try:
            res = self.invitations.update_one(
                {"_id": invite_id, "familyId": family_id},
                {"$set": {"revoked": True}},
            )
            return res.modified_count == 1
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="revoke invitation") from exc

    # ------------------------------------------------------------------ #
    # Location Sharing & Current Location (no continuous history stored)
    # ------------------------------------------------------------------ #
    def set_location_share(
        self,
        user_id: str,
        family_ids: list[str],
        *,
        precision: str,
        paused: bool,
        duration_mode: str,
        expires_at: datetime,
        is_demo: bool = False,
    ) -> dict[str, Any]:
        now = utc_now()
        exp = _as_utc(expires_at) or (now + timedelta(hours=1))
        doc = {
            "userId": user_id,
            "familyIds": list(dict.fromkeys(family_ids)),
            "precision": precision if precision in {"precise", "approximate"} else "approximate",
            "paused": bool(paused),
            "durationMode": duration_mode,
            "expiresAt": exp,
            "isDemo": bool(is_demo),
            "updatedAt": now,
        }
        try:
            updated = self.location_shares.find_one_and_update(
                {"userId": user_id, "isDemo": bool(is_demo)},
                {"$set": doc, "$setOnInsert": {"_id": new_id()}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            return _ser(updated)  # type: ignore[arg-type]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="set location share") from exc

    def get_location_share(self, user_id: str, *, is_demo: bool = False) -> dict[str, Any] | None:
        try:
            doc = self.location_shares.find_one({"userId": user_id, "isDemo": bool(is_demo)})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get location share") from exc
        if not doc:
            return None
        expires = _as_utc(doc.get("expiresAt"))
        if not expires or expires <= utc_now():
            return None
        return _ser(doc)

    def stop_location_share(self, user_id: str, *, is_demo: bool = False) -> None:
        try:
            self.location_shares.delete_one({"userId": user_id, "isDemo": bool(is_demo)})
            self.current_locations.delete_one({"userId": user_id, "isDemo": bool(is_demo)})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="stop location share") from exc

    def upsert_current_location(
        self,
        user_id: str,
        lon: float,
        lat: float,
        *,
        accuracy_meters: float | None,
        precision: str,
        expires_at: datetime,
        is_demo: bool = False,
    ) -> dict[str, Any]:
        now = utc_now()
        exp = _as_utc(expires_at) or (now + timedelta(hours=1))
        doc = {
            "userId": user_id,
            "location": {"type": "Point", "coordinates": [float(lon), float(lat)]},
            "accuracyMeters": float(accuracy_meters) if accuracy_meters is not None else None,
            "precision": precision,
            "expiresAt": exp,
            "isDemo": bool(is_demo),
            "updatedAt": now,
        }
        try:
            updated = self.current_locations.find_one_and_update(
                {"userId": user_id, "isDemo": bool(is_demo)},
                {"$set": doc, "$setOnInsert": {"_id": new_id()}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            return _ser(updated)  # type: ignore[arg-type]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="upsert current location") from exc

    def get_current_location(self, user_id: str, *, is_demo: bool = False) -> dict[str, Any] | None:
        try:
            doc = self.current_locations.find_one({"userId": user_id, "isDemo": bool(is_demo)})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get current location") from exc
        if not doc:
            return None
        expires = _as_utc(doc.get("expiresAt"))
        if not expires or expires <= utc_now():
            return None
        return _ser(doc)

    def list_family_shared_locations(self, family_id: str) -> list[dict[str, Any]]:
        """Return active, unexpired, non-paused shares & locations for a family."""
        now = utc_now()
        try:
            members = list(self.memberships.find({"familyId": family_id, "status": "active"}))
            member_map = {m["userId"]: m for m in members}
            user_ids = list(member_map.keys())
            if not user_ids:
                return []
            shares = {
                (s["userId"], bool(s.get("isDemo", False))): s
                for s in self.location_shares.find(
                    {
                        "userId": {"$in": user_ids},
                        "familyIds": family_id,
                        "expiresAt": {"$gt": now},
                    }
                )
            }
            locs = {
                (l["userId"], bool(l.get("isDemo", False))): l
                for l in self.current_locations.find(
                    {"userId": {"$in": user_ids}, "expiresAt": {"$gt": now}}
                )
            }
            checkins: dict[str, dict[str, Any]] = {}
            for c in self.safety_checkins.find({"familyId": family_id}).sort("createdAt", DESCENDING).limit(100):
                checkins.setdefault(c["userId"], c)
            active_sos: dict[str, dict[str, Any]] = {}
            for s in self.sos_events.find({"familyIds": family_id, "status": "active"}).sort("createdAt", DESCENDING):
                active_sos.setdefault(s["requesterId"], s)

            result: list[dict[str, Any]] = []
            for uid, m in member_map.items():
                is_demo = bool(m.get("isDemo", False))
                share = shares.get((uid, is_demo))
                loc = locs.get((uid, is_demo))
                ci = checkins.get(uid)
                sos = active_sos.get(uid)
                sharing_enabled = bool(share and not share.get("paused"))
                coords = None
                accuracy = None
                updated_at = None
                precision = None
                is_stale = False
                if sharing_enabled and loc:
                    coords = loc.get("location", {}).get("coordinates")
                    accuracy = loc.get("accuracyMeters")
                    precision = loc.get("precision", "approximate")
                    loc_updated = _as_utc(loc.get("updatedAt"))
                    updated_at = loc_updated.isoformat().replace("+00:00", "Z") if loc_updated else None
                    is_stale = bool(loc_updated and (now - loc_updated) > timedelta(minutes=15))

                result.append(
                    {
                        "userId": uid,
                        "displayName": m.get("displayName", "Member"),
                        "role": m.get("role", "member"),
                        "sharingEnabled": sharing_enabled,
                        "paused": bool(share and share.get("paused")),
                        "precision": precision,
                        "expiresAt": _as_utc(share.get("expiresAt")).isoformat().replace("+00:00", "Z")
                        if share and _as_utc(share.get("expiresAt"))
                        else None,
                        "lon": coords[0] if coords and len(coords) == 2 else None,
                        "lat": coords[1] if coords and len(coords) == 2 else None,
                        "accuracyMeters": accuracy,
                        "updatedAt": updated_at,
                        "isStale": is_stale,
                        "safetyStatus": ci.get("status") if ci else None,
                        "safetyUpdatedAt": _as_utc(ci.get("respondedAt") or ci.get("createdAt")).isoformat().replace("+00:00", "Z")
                        if ci and _as_utc(ci.get("respondedAt") or ci.get("createdAt"))
                        else None,
                        "sosActive": bool(sos),
                        "sosId": sos["_id"] if sos else None,
                        "isDemo": is_demo,
                    }
                )
            return result
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list family locations") from exc

    # ------------------------------------------------------------------ #
    # Saved Locations
    # ------------------------------------------------------------------ #
    def create_saved_location(self, owner_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "_id": new_id(),
            "ownerId": owner_id,
            "label": payload["label"].strip()[:80],
            "location": {
                "type": "Point",
                "coordinates": [float(payload["lon"]), float(payload["lat"])],
            },
            "areaName": (payload.get("areaName") or "").strip()[:120],
            "district": (payload.get("district") or "").strip()[:100],
            "monitoringEnabled": bool(payload.get("monitoringEnabled", True)),
            "hazardTypes": list(payload.get("hazardTypes") or ["flood", "cyclone", "earthquake", "landslide", "severe_storm", "fire"]),
            "isDemo": bool(payload.get("isDemo", False)),
            "lastCheckedAt": None,
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            self.saved_locations.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="create saved location") from exc
        return _ser(doc)

    def list_saved_locations(self, owner_id: str, *, include_demo: bool = False) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"ownerId": owner_id}
        if not include_demo:
            query["isDemo"] = {"$ne": True}
        try:
            cursor = self.saved_locations.find(query).sort("updatedAt", DESCENDING)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list saved locations") from exc

    def list_all_monitored_locations(self, *, is_demo: bool = False) -> list[dict[str, Any]]:
        try:
            cursor = self.saved_locations.find(
                {"monitoringEnabled": True, "isDemo": bool(is_demo)}
            ).limit(500)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list monitored locations") from exc

    def update_saved_location(self, owner_id: str, loc_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        updates: dict[str, Any] = {"updatedAt": utc_now()}
        if "label" in patch and patch["label"] is not None:
            updates["label"] = str(patch["label"]).strip()[:80]
        if "areaName" in patch and patch["areaName"] is not None:
            updates["areaName"] = str(patch["areaName"]).strip()[:120]
        if "district" in patch and patch["district"] is not None:
            updates["district"] = str(patch["district"]).strip()[:100]
        if "monitoringEnabled" in patch and patch["monitoringEnabled"] is not None:
            updates["monitoringEnabled"] = bool(patch["monitoringEnabled"])
        if "hazardTypes" in patch and patch["hazardTypes"] is not None:
            updates["hazardTypes"] = list(patch["hazardTypes"])
        if "lastCheckedAt" in patch:
            updates["lastCheckedAt"] = _as_utc(patch["lastCheckedAt"])
        if "lon" in patch and "lat" in patch and patch["lon"] is not None and patch["lat"] is not None:
            updates["location"] = {
                "type": "Point",
                "coordinates": [float(patch["lon"]), float(patch["lat"])],
            }
        try:
            doc = self.saved_locations.find_one_and_update(
                {"_id": loc_id, "ownerId": owner_id},
                {"$set": updates},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="update saved location") from exc
        if not doc:
            raise StoreError(NOT_FOUND, "Saved location not found.")
        return _ser(doc)

    def delete_saved_location(self, owner_id: str, loc_id: str) -> bool:
        try:
            res = self.saved_locations.delete_one({"_id": loc_id, "ownerId": owner_id})
            return res.deleted_count == 1
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="delete saved location") from exc

    # ------------------------------------------------------------------ #
    # Disaster Alerts & Deduplicated Matches
    # ------------------------------------------------------------------ #
    def upsert_alert(self, alert: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        official_id = str(alert["officialId"])
        is_demo = bool(alert.get("isDemo", False))
        doc = {
            "officialId": official_id,
            "source": str(alert.get("source", "official")),
            "issuer": str(alert.get("issuer", "Official Authority")),
            "hazardType": str(alert.get("hazardType", "severe_storm")),
            "headline": str(alert.get("headline", ""))[:300],
            "description": str(alert.get("description", ""))[:4000],
            "severity": str(alert.get("severity", "moderate")).lower(),
            "urgency": str(alert.get("urgency", "expected")).lower(),
            "certainty": str(alert.get("certainty", "possible")).lower(),
            "msgType": str(alert.get("msgType", "Alert")),
            "status": str(alert.get("status", "Actual")),
            "issuedAt": _as_utc(alert.get("issuedAt")) or now,
            "effectiveAt": _as_utc(alert.get("effectiveAt")) or now,
            "expiresAt": _as_utc(alert.get("expiresAt")) or (now + timedelta(hours=6)),
            "areas": list(alert.get("areas") or []),
            "areaCodes": list(alert.get("areaCodes") or []),
            "geometry": alert.get("geometry"),
            "circle": alert.get("circle"),
            "instructions": str(alert.get("instructions", ""))[:2000],
            "sourceUrl": alert.get("sourceUrl"),
            "language": str(alert.get("language", "en")),
            "references": list(alert.get("references") or []),
            "retrievedAt": _as_utc(alert.get("retrievedAt")) or now,
            "etag": alert.get("etag"),
            "isDemo": is_demo,
            "updatedAt": now,
        }
        try:
            updated = self.disaster_alerts.find_one_and_update(
                {"officialId": official_id, "isDemo": is_demo},
                {"$set": doc, "$setOnInsert": {"_id": new_id()}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            return _ser(updated)  # type: ignore[arg-type]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="upsert alert") from exc

    def list_active_alerts(self, *, include_demo: bool = False, demo_only: bool = False) -> list[dict[str, Any]]:
        now = utc_now()
        query: dict[str, Any] = {
            "expiresAt": {"$gt": now},
            "msgType": {"$nin": ["Cancel", "cancel"]},
            "status": {"$nin": ["Test", "Draft", "System", "Exercise"] if not demo_only else []},
        }
        if demo_only:
            query["isDemo"] = True
        elif not include_demo:
            query["isDemo"] = {"$ne": True}
        try:
            cursor = self.disaster_alerts.find(query).sort("issuedAt", DESCENDING).limit(100)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list active alerts") from exc

    def get_alert(self, alert_id: str) -> dict[str, Any] | None:
        try:
            doc = self.disaster_alerts.find_one({"_id": alert_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get alert") from exc
        return _ser(doc) if doc else None

    def record_alert_match(
        self,
        dedupe_key: str,
        user_id: str,
        alert_id: str,
        target_type: str,
        target_id: str,
        match_level: str,
        *,
        distance_meters: float | None = None,
        is_demo: bool = False,
    ) -> dict[str, Any] | None:
        """Insert a deduplicated alert match. Returns None if already recorded."""
        doc = {
            "_id": new_id(),
            "dedupeKey": dedupe_key,
            "userId": user_id,
            "alertId": alert_id,
            "targetType": target_type,
            "targetId": target_id,
            "matchLevel": match_level,
            "distanceMeters": distance_meters,
            "isDemo": bool(is_demo),
            "matchedAt": utc_now(),
        }
        try:
            self.alert_matches.insert_one(doc)
            return _ser(doc)
        except DuplicateKeyError:
            return None
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="record alert match") from exc

    # ------------------------------------------------------------------ #
    # Notifications, Outbox & Preferences
    # ------------------------------------------------------------------ #
    def get_notification_prefs(self, user_id: str) -> dict[str, Any]:
        try:
            doc = self.notification_prefs.find_one({"userId": user_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get notification prefs") from exc
        if doc:
            return _ser(doc)
        return {
            "userId": user_id,
            "smsEnabled": False,
            "phoneMasked": None,
            "phoneVerified": False,
            "language": "en",
            "shareWarningsWithFamily": False,
            "familyRecipientIds": [],
            "checkinEscalationEnabled": False,
            "escalationDelayMinutes": 30,
            "categories": {
                "official_warning": True,
                "warning_update": True,
                "warning_cancel": True,
                "family_assistance": True,
                "family_sos": True,
                "checkin_request": True,
                "saved_location_warning": True,
            },
        }

    def upsert_notification_prefs(self, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        current = self.get_notification_prefs(user_id)
        allowed = {
            "smsEnabled",
            "phoneMasked",
            "phoneHash",
            "phoneVerified",
            "language",
            "shareWarningsWithFamily",
            "familyRecipientIds",
            "checkinEscalationEnabled",
            "escalationDelayMinutes",
            "categories",
        }
        merged = {k: v for k, v in current.items() if k in allowed}
        for k, v in patch.items():
            if k in allowed:
                merged[k] = v
        merged["userId"] = user_id
        merged["updatedAt"] = utc_now()
        try:
            updated = self.notification_prefs.find_one_and_update(
                {"userId": user_id},
                {"$set": merged, "$setOnInsert": {"_id": new_id()}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            out = _ser(updated)  # type: ignore[arg-type]
            out.pop("phoneHash", None)
            return out
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="upsert notification prefs") from exc

    def enqueue_outbox(self, entry: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now()
        doc = {
            "_id": new_id(),
            "dedupeKey": str(entry["dedupeKey"]),
            "userId": entry["userId"],
            "category": entry["category"],
            "channel": entry.get("channel", "sms"),
            "provider": entry.get("provider", "demo"),
            "status": entry.get("status", "queued"),
            "recipientMasked": entry.get("recipientMasked"),
            "message": str(entry["message"])[:1000],
            "alertId": entry.get("alertId"),
            "attempts": int(entry.get("attempts", 0)),
            "maxAttempts": int(entry.get("maxAttempts", 3)),
            "lastError": entry.get("lastError"),
            "isDemo": bool(entry.get("isDemo", False)),
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            self.notification_outbox.insert_one(doc)
            return _ser(doc)
        except DuplicateKeyError:
            return None
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="enqueue outbox") from exc

    def update_outbox_status(self, outbox_id: str, status: str, *, attempts: int, last_error: str | None = None) -> None:
        try:
            self.notification_outbox.update_one(
                {"_id": outbox_id},
                {
                    "$set": {
                        "status": status,
                        "attempts": attempts,
                        "lastError": last_error,
                        "updatedAt": utc_now(),
                    }
                },
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="update outbox status") from exc

    def list_outbox(self, user_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        try:
            cursor = self.notification_outbox.find({"userId": user_id}).sort("createdAt", DESCENDING).limit(limit)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list outbox") from exc

    def add_notification(self, entry: dict[str, Any]) -> dict[str, Any]:
        doc = {
            "_id": new_id(),
            "userId": entry["userId"],
            "familyId": entry.get("familyId"),
            "category": entry.get("category", "info"),
            "title": str(entry.get("title", ""))[:200],
            "body": str(entry.get("body", ""))[:1000],
            "severity": str(entry.get("severity", "info")),
            "sourceUrl": entry.get("sourceUrl"),
            "alertId": entry.get("alertId"),
            "read": False,
            "isDemo": bool(entry.get("isDemo", False)),
            "metadata": entry.get("metadata") or {},
            "createdAt": utc_now(),
        }
        try:
            self.notification_history.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="add notification") from exc
        return _ser(doc)

    def list_notifications(self, user_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        try:
            cursor = self.notification_history.find({"userId": user_id}).sort("createdAt", DESCENDING).limit(limit)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list notifications") from exc

    def mark_notification_read(self, user_id: str, notif_id: str) -> dict[str, Any]:
        try:
            doc = self.notification_history.find_one_and_update(
                {"_id": notif_id, "userId": user_id},
                {"$set": {"read": True}},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="mark notification read") from exc
        if not doc:
            raise StoreError(NOT_FOUND, "Notification not found.")
        return _ser(doc)

    # ------------------------------------------------------------------ #
    # SOS Events
    # ------------------------------------------------------------------ #
    def create_sos_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        location = None
        if payload.get("lon") is not None and payload.get("lat") is not None:
            location = {
                "type": "Point",
                "coordinates": [float(payload["lon"]), float(payload["lat"])],
            }
        doc = {
            "_id": new_id(),
            "requesterId": payload["requesterId"],
            "requesterName": str(payload.get("requesterName", "Family member"))[:100],
            "familyIds": list(payload.get("familyIds") or []),
            "message": str(payload.get("message", ""))[:500],
            "location": location,
            "accuracyMeters": payload.get("accuracyMeters"),
            "status": "active",
            "notificationStatus": str(payload.get("notificationStatus", "in_app_sent")),
            "acknowledgedBy": [],
            "isDemo": bool(payload.get("isDemo", False)),
            "createdAt": now,
            "resolvedAt": None,
            "updatedAt": now,
        }
        try:
            self.sos_events.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="create sos event") from exc
        return _ser(doc)

    def get_sos_event(self, sos_id: str) -> dict[str, Any] | None:
        try:
            doc = self.sos_events.find_one({"_id": sos_id})
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="get sos event") from exc
        return _ser(doc) if doc else None

    def list_active_sos_for_user(self, user_id: str, family_ids: list[str]) -> list[dict[str, Any]]:
        try:
            cursor = self.sos_events.find(
                {
                    "status": "active",
                    "$or": [
                        {"requesterId": user_id},
                        {"familyIds": {"$in": family_ids}},
                    ],
                }
            ).sort("createdAt", DESCENDING).limit(20)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list active sos") from exc

    def acknowledge_sos(self, sos_id: str, user_id: str, display_name: str) -> dict[str, Any]:
        now = utc_now()
        try:
            doc = self.sos_events.find_one({"_id": sos_id})
            if not doc:
                raise StoreError(NOT_FOUND, "SOS event not found.")
            acks = list(doc.get("acknowledgedBy") or [])
            if not any(a.get("userId") == user_id for a in acks):
                acks.append(
                    {
                        "userId": user_id,
                        "displayName": display_name[:100],
                        "acknowledgedAt": now.isoformat().replace("+00:00", "Z"),
                    }
                )
            updated = self.sos_events.find_one_and_update(
                {"_id": sos_id},
                {"$set": {"acknowledgedBy": acks, "updatedAt": now}},
                return_document=ReturnDocument.AFTER,
            )
            return _ser(updated)  # type: ignore[arg-type]
        except StoreError:
            raise
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="acknowledge sos") from exc

    def resolve_sos(self, sos_id: str, status: str = "resolved") -> dict[str, Any]:
        now = utc_now()
        if status not in {"resolved", "cancelled"}:
            raise StoreError(INVALID, "Status must be resolved or cancelled.")
        try:
            updated = self.sos_events.find_one_and_update(
                {"_id": sos_id},
                {"$set": {"status": status, "resolvedAt": now, "updatedAt": now}},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="resolve sos") from exc
        if not updated:
            raise StoreError(NOT_FOUND, "SOS event not found.")
        return _ser(updated)

    # ------------------------------------------------------------------ #
    # Safety Check-Ins
    # ------------------------------------------------------------------ #
    def create_checkin(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        status = str(payload.get("status", "awaiting"))
        responded_at = now if status != "awaiting" else None
        doc = {
            "_id": new_id(),
            "familyId": payload["familyId"],
            "userId": payload["userId"],
            "displayName": str(payload.get("displayName", "Member"))[:100],
            "requestedBy": payload.get("requestedBy"),
            "alertId": payload.get("alertId"),
            "status": status,
            "note": str(payload.get("note", ""))[:300],
            "isDemo": bool(payload.get("isDemo", False)),
            "respondedAt": responded_at,
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            self.safety_checkins.insert_one(doc)
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="create checkin") from exc
        return _ser(doc)

    def list_family_checkins(self, family_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        try:
            cursor = self.safety_checkins.find({"familyId": family_id}).sort("createdAt", DESCENDING).limit(limit)
            return [_ser(d) for d in cursor]
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="list family checkins") from exc

    # ------------------------------------------------------------------ #
    # Isolated Demo Data Reset (NEVER deletes real records!)
    # ------------------------------------------------------------------ #
    def reset_demo_data(self, owner_id: str) -> dict[str, int]:
        """Remove ONLY synthetic ``isDemo: True`` documents created for ``owner_id``."""
        try:
            demo_fam_ids = [
                f["_id"] for f in self.families.find({"ownerId": owner_id, "isDemo": True}, {"_id": 1})
            ]
            counts: dict[str, int] = {}
            counts["family_groups"] = self.families.delete_many({"_id": {"$in": demo_fam_ids}, "isDemo": True}).deleted_count
            counts["family_memberships"] = self.memberships.delete_many({"familyId": {"$in": demo_fam_ids}, "isDemo": True}).deleted_count
            counts["family_invitations"] = self.invitations.delete_many({"familyId": {"$in": demo_fam_ids}, "isDemo": True}).deleted_count
            counts["location_shares"] = self.location_shares.delete_many({"userId": owner_id, "isDemo": True}).deleted_count
            counts["current_locations"] = self.current_locations.delete_many({"isDemo": True, "$or": [{"userId": owner_id}, {"userId": {"$regex": "^demo-"}}]}).deleted_count
            counts["saved_locations"] = self.saved_locations.delete_many({"ownerId": owner_id, "isDemo": True}).deleted_count
            counts["disaster_alerts"] = self.disaster_alerts.delete_many({"isDemo": True}).deleted_count
            counts["alert_matches"] = self.alert_matches.delete_many({"userId": owner_id, "isDemo": True}).deleted_count
            counts["notification_outbox"] = self.notification_outbox.delete_many({"userId": owner_id, "isDemo": True}).deleted_count
            counts["notification_history"] = self.notification_history.delete_many({"userId": owner_id, "isDemo": True}).deleted_count
            counts["sos_events"] = self.sos_events.delete_many({"familyIds": {"$in": demo_fam_ids}, "isDemo": True}).deleted_count
            counts["safety_checkins"] = self.safety_checkins.delete_many({"familyId": {"$in": demo_fam_ids}, "isDemo": True}).deleted_count
            return counts
        except PyMongoError as exc:
            raise map_mongo_error(exc, context="reset demo data") from exc
