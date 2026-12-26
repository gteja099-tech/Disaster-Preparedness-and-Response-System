"""Automated unit & API tests for the Admin Disaster Control Panel and FCM Push."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi.testclient import TestClient

from saathi_api.main import create_app
from saathi_api.services.fcm import FcmPushService, render_sim_push
from saathi_api.settings import Settings


class FakeAdminSimRepo:
    """In-memory fake implementing AdminSimRepository for fast isolated API tests."""

    def __init__(self) -> None:
        self.exercises: dict[str, dict[str, Any]] = {}
        self.enrollments: dict[tuple[str, str], dict[str, Any]] = {}
        self.locations: dict[tuple[str, str], dict[str, Any]] = {}
        self.responses: list[dict[str, Any]] = []
        self.sos: dict[str, dict[str, Any]] = {}
        self.push_tokens: dict[str, dict[str, Any]] = {}
        self.push_notifications: dict[str, dict[str, Any]] = {}
        self.push_dedupe: set[str] = set()
        self.audit_logs: list[dict[str, Any]] = []

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    def create_exercise(self, admin_id: str, data: dict[str, Any]) -> dict[str, Any]:
        eid = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        doc = {
            "id": eid,
            "createdBy": admin_id,
            "name": data["name"],
            "hazardType": data["hazardType"],
            "locationName": data.get("locationName", ""),
            "center": {"type": "Point", "coordinates": [float(data["lon"]), float(data["lat"])]},
            "radiusMeters": float(data["radiusMeters"]) if data.get("radiusMeters") else None,
            "geometry": data.get("geometry"),
            "severity": data.get("severity", "moderate"),
            "status": data.get("status", "draft"),
            "startsAt": data.get("startsAt") or now.isoformat().replace("+00:00", "Z"),
            "expiresAt": data.get("expiresAt") or (now + timedelta(hours=6)).isoformat().replace("+00:00", "Z"),
            "language": data.get("language", "en"),
            "channels": data.get("channels") or ["in_app", "fcm", "demo_sms"],
            "precautionSet": data.get("precautionSet") or [],
            "inviteTokenHash": data.get("inviteTokenHash"),
            "inviteExpiresAt": data.get("inviteExpiresAt"),
            "isDemo": True,
            "label": "SIMULATION — NO REAL EMERGENCY",
            "createdAt": self._now(),
            "updatedAt": self._now(),
        }
        self.exercises[eid] = doc
        return copy.deepcopy(doc)

    def get_exercise(self, exercise_id: str) -> dict[str, Any] | None:
        d = self.exercises.get(exercise_id)
        return copy.deepcopy(d) if d else None

    def find_exercise_by_invite_hash(self, token_hash: str) -> dict[str, Any] | None:
        for ex in self.exercises.values():
            if ex.get("inviteTokenHash") == token_hash and ex.get("status") not in ("cancelled", "ended", "expired"):
                return copy.deepcopy(ex)
        return None

    def list_exercises(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        items = [copy.deepcopy(e) for e in self.exercises.values() if not status or e["status"] == status]
        return items[:limit]

    def update_exercise(self, exercise_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        ex = self.exercises.get(exercise_id)
        if not ex:
            return None
        for k, v in fields.items():
            ex[k] = v.isoformat().replace("+00:00", "Z") if isinstance(v, datetime) else v
        ex["updatedAt"] = self._now()
        return copy.deepcopy(ex)

    def expire_stale_exercises(self) -> int:
        now = datetime.now(timezone.utc)
        count = 0
        for ex in self.exercises.values():
            if ex["status"] in ("active", "scheduled"):
                exp = datetime.fromisoformat(str(ex["expiresAt"]).replace("Z", "+00:00"))
                if exp <= now:
                    ex["status"] = "expired"
                    count += 1
        return count

    def enroll_participant(
        self, exercise_id: str, user_id: str, display_name: str, *, consent_location: bool, consent_notifications: bool
    ) -> dict[str, Any]:
        key = (exercise_id, user_id)
        doc = {
            "id": str(uuid.uuid4()),
            "exerciseId": exercise_id,
            "userId": user_id,
            "displayName": display_name,
            "consentLocation": consent_location,
            "consentNotifications": consent_notifications,
            "status": "enrolled",
            "joinedAt": self._now(),
        }
        self.enrollments[key] = doc
        return copy.deepcopy(doc)

    def get_enrollment(self, exercise_id: str, user_id: str) -> dict[str, Any] | None:
        d = self.enrollments.get((exercise_id, user_id))
        return copy.deepcopy(d) if d else None

    def list_enrollments(self, exercise_id: str) -> list[dict[str, Any]]:
        return [copy.deepcopy(v) for (eid, _), v in self.enrollments.items() if eid == exercise_id and v["status"] == "enrolled"]

    def list_user_enrollments(self, user_id: str) -> list[dict[str, Any]]:
        return [copy.deepcopy(v) for (_, uid), v in self.enrollments.items() if uid == user_id and v["status"] == "enrolled"]

    def withdraw_participant(self, exercise_id: str, user_id: str) -> None:
        enr = self.enrollments.get((exercise_id, user_id))
        if enr:
            enr["status"] = "withdrawn"
        self.locations.pop((exercise_id, user_id), None)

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
        expires_at: Any,
    ) -> dict[str, Any]:
        doc = {
            "exerciseId": exercise_id,
            "userId": user_id,
            "location": {"type": "Point", "coordinates": [lon, lat]},
            "accuracyMeters": accuracy_meters,
            "source": source,
            "isAffected": is_affected,
            "matchLevel": match_level,
            "distanceMeters": distance_meters,
            "updatedAt": self._now(),
        }
        self.locations[(exercise_id, user_id)] = doc
        return copy.deepcopy(doc)

    def list_exercise_locations_internal(self, exercise_id: str) -> list[dict[str, Any]]:
        return [copy.deepcopy(v) for (eid, _), v in self.locations.items() if eid == exercise_id]

    def record_response(self, exercise_id: str, user_id: str, display_name: str, status: str, note: str = "") -> dict[str, Any]:
        doc = {
            "id": str(uuid.uuid4()),
            "exerciseId": exercise_id,
            "userId": user_id,
            "displayName": display_name,
            "status": status,
            "note": note,
            "respondedAt": self._now(),
        }
        self.responses.insert(0, doc)
        return copy.deepcopy(doc)

    def list_responses(self, exercise_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        return [copy.deepcopy(r) for r in self.responses if not exercise_id or r["exerciseId"] == exercise_id][:limit]

    def create_exercise_sos(self, exercise_id: str, user_id: str, display_name: str, message: str) -> dict[str, Any]:
        sid = str(uuid.uuid4())
        doc = {
            "id": sid,
            "exerciseId": exercise_id,
            "userId": user_id,
            "displayName": display_name,
            "message": message,
            "status": "active",
            "createdAt": self._now(),
        }
        self.sos[sid] = doc
        return copy.deepcopy(doc)

    def list_exercise_sos(self, exercise_id: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        return [
            copy.deepcopy(s)
            for s in self.sos.values()
            if (not exercise_id or s["exerciseId"] == exercise_id) and (not status or s["status"] == status)
        ]

    def acknowledge_exercise_sos(self, sos_id: str, admin_id: str, admin_name: str) -> dict[str, Any] | None:
        s = self.sos.get(sos_id)
        if not s:
            return None
        s["status"] = "acknowledged"
        s["acknowledgedBy"] = admin_name
        return copy.deepcopy(s)

    def register_push_token(self, user_id: str, token: str, device_label: str = "Web", platform: str = "web") -> dict[str, Any]:
        doc = {
            "id": str(uuid.uuid4()),
            "userId": user_id,
            "token": token,
            "deviceLabel": device_label,
            "platform": platform,
            "active": True,
            "createdAt": self._now(),
        }
        self.push_tokens[token] = doc
        return {k: v for k, v in doc.items() if k != "token"}

    def list_user_push_tokens(self, user_id: str, *, include_raw: bool = False) -> list[dict[str, Any]]:
        out = []
        for t in self.push_tokens.values():
            if t["userId"] == user_id and t["active"]:
                out.append(copy.deepcopy(t) if include_raw else {k: v for k, v in t.items() if k != "token"})
        return out

    def unregister_push_token(self, user_id: str, token: str | None = None) -> int:
        removed = 0
        for tok, doc in list(self.push_tokens.items()):
            if doc["userId"] == user_id and (token is None or tok == token):
                del self.push_tokens[tok]
                removed += 1
        return removed

    def deactivate_push_token(self, token: str) -> None:
        if token in self.push_tokens:
            self.push_tokens[token]["active"] = False

    def record_push_notification(self, doc: dict[str, Any]) -> dict[str, Any] | None:
        dk = doc["dedupeKey"]
        if dk in self.push_dedupe:
            return None
        self.push_dedupe.add(dk)
        nid = str(uuid.uuid4())
        stored = {**doc, "id": nid, "createdAt": self._now(), "updatedAt": self._now()}
        self.push_notifications[nid] = stored
        return copy.deepcopy(stored)

    def update_push_status(
        self, notif_id: str, status: str, *, user_id: str | None = None, provider_message_id: str | None = None, last_error: str | None = None
    ) -> dict[str, Any] | None:
        doc = self.push_notifications.get(notif_id)
        if not doc:
            return None
        if user_id and doc["userId"] != user_id:
            return None
        doc["status"] = status
        if provider_message_id is not None:
            doc["providerMessageId"] = provider_message_id
        if last_error is not None:
            doc["lastError"] = last_error
        doc["updatedAt"] = self._now()
        return copy.deepcopy(doc)

    def list_push_notifications(self, exercise_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        items = [copy.deepcopy(n) for n in self.push_notifications.values() if not exercise_id or n.get("exerciseId") == exercise_id]
        return items[:limit]

    def log_admin_action(
        self, admin_id: str, admin_email: str, action: str, *, target_type: str = "exercise", target_id: str | None = None, summary: str = ""
    ) -> dict[str, Any]:
        doc = {
            "id": str(uuid.uuid4()),
            "adminId": admin_id,
            "adminEmail": admin_email,
            "action": action,
            "targetType": target_type,
            "targetId": target_id,
            "summary": summary,
            "createdAt": self._now(),
        }
        self.audit_logs.insert(0, doc)
        return copy.deepcopy(doc)

    def list_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        return copy.deepcopy(self.audit_logs[:limit])

    def get_dashboard_stats(self) -> dict[str, Any]:
        self.expire_stale_exercises()
        latest_by_user: dict[str, str] = {}
        for r in self.responses:
            latest_by_user.setdefault(r["userId"], r["status"])
        enrolled_uids = {v["userId"] for v in self.enrollments.values() if v["status"] == "enrolled"}
        affected = sum(1 for v in self.locations.values() if v["isAffected"])
        return {
            "activeSimulations": sum(1 for e in self.exercises.values() if e["status"] == "active"),
            "scheduledSimulations": sum(1 for e in self.exercises.values() if e["status"] == "scheduled"),
            "enrolledParticipants": len(enrolled_uids),
            "affectedParticipants": affected,
            "pushSubmitted": sum(1 for n in self.push_notifications.values() if n["status"] in {"submitted", "provider_accepted", "device_acknowledged", "opened"}),
            "pushProviderAccepted": sum(1 for n in self.push_notifications.values() if n["status"] in {"provider_accepted", "device_acknowledged", "opened"}),
            "pushAcknowledged": sum(1 for n in self.push_notifications.values() if n["status"] in {"device_acknowledged", "opened"}),
            "pushFailed": sum(1 for n in self.push_notifications.values() if n["status"] == "failed"),
            "confirmedSafe": sum(1 for s in latest_by_user.values() if s == "safe"),
            "assistanceRequested": sum(1 for s in latest_by_user.values() if s in {"help_needed", "cannot_move", "contact_me"}),
            "awaitingResponse": len([u for u in enrolled_uids if u not in latest_by_user]),
            "activeSos": sum(1 for s in self.sos.values() if s["status"] == "active"),
        }


def _make_app_and_store():
    from tests.doubles import FakeAIEngine, InMemoryStore

    store = InMemoryStore()
    store.admin_sim = FakeAdminSimRepo()  # type: ignore[attr-defined]
    # Support role assignment in test double
    orig_create = store.create_user

    def create_user_with_role(email: str, password_hash: str, role: str = "USER", name: str = ""):
        u = orig_create(email, password_hash)
        u["role"] = role
        u["name"] = name
        store.users_by_id[u["id"]]["role"] = role
        store.users_by_id[u["id"]]["name"] = name
        return u

    store.create_user = create_user_with_role  # type: ignore[method-assign]
    settings = Settings(environment="test", fcm_enabled=False, sachet_enabled=False)
    app = create_app(settings=settings, store=store, engine=FakeAIEngine())
    return app, store


def _csrf_headers(client: TestClient) -> dict[str, str]:
    r = client.get("/auth/csrf")
    assert r.status_code == 200
    d = r.json()
    return {d["headerName"]: d["token"]}


def test_fcm_templates_and_unconfigured_state():
    for lang in ("en", "hi", "te"):
        title, body = render_sim_push(lang, "flood")
        assert title.startswith("SIMULATION —")
        assert "17." not in body and "83." not in body  # No GPS on lock screen

    svc = FcmPushService(enabled=False)
    assert not svc.is_configured
    assert svc.status_summary()["status"] == "disabled"
    st, mid, err, invalid = svc.send_web_push(
        token="tok", title="SIMULATION — Test", body="Body", click_url="/", notification_id="n1"
    )
    assert st == "queued" and mid is None and invalid is False


def test_admin_rbac_and_public_register_cannot_self_promote():
    app, store = _make_app_and_store()
    with TestClient(app) as user_client:
        hdr = _csrf_headers(user_client)

        # Attempt self-promotion via public registration
        r = user_client.post(
            "/auth/register",
            json={"email": "student@example.com", "password": "Password123!", "role": "ADMIN"},
            headers=hdr,
        )
        assert r.status_code == 201
        assert r.json()["role"] == "USER"

        # Ordinary user MUST be blocked from all admin endpoints
        assert user_client.get("/admin/dashboard").status_code == 403
        assert user_client.get("/admin/participants").status_code == 403
        assert user_client.post(
            "/admin/exercises",
            json={
                "name": "Unauthorized Drill",
                "hazardType": "flood",
                "lon": 83.3185,
                "lat": 17.7285,
                "radiusMeters": 2000,
            },
            headers=_csrf_headers(user_client),
        ).status_code == 403


def test_admin_simulation_geofence_meters_dedupe_privacy_and_lifecycle():
    app, store = _make_app_and_store()
    with TestClient(app) as admin_client, TestClient(app) as part_client:
        # Register admin account then promote strictly via backend store (bootstrap simulation)
        r = admin_client.post(
            "/auth/register",
            json={"email": "admin@example.com", "password": "AdminPassword123!"},
            headers=_csrf_headers(admin_client),
        )
        assert r.status_code == 201
        admin_id = r.json()["id"]
        store.users_by_id[admin_id]["role"] = "ADMIN"

        # Register participant account
        rp = part_client.post(
            "/auth/register",
            json={"email": "eval@example.com", "password": "EvalPassword123!"},
            headers=_csrf_headers(part_client),
        )
        assert rp.status_code == 201

        # Admin creates a 2 km Flood simulation at Visakhapatnam college
        ex_resp = admin_client.post(
            "/admin/exercises",
            json={
                "name": "Visakhapatnam College Flood Drill",
                "hazardType": "flood",
                "locationName": "College Campus",
                "lat": 17.7285,
                "lon": 83.3185,
                "radiusMeters": 2000,
                "severity": "high",
                "language": "en",
                "channels": ["in_app", "fcm", "demo_sms"],
                "status": "active",
            },
            headers=_csrf_headers(admin_client),
        )
        assert ex_resp.status_code == 201
        ex = ex_resp.json()
        assert ex["label"] == "SIMULATION — NO REAL EMERGENCY"
        assert ex["isDemo"] is True
        token = ex["inviteToken"]

        # Participant joins with both consents
        jr = part_client.post(
            "/exercises/join",
            json={
                "token": token,
                "displayName": "Evaluator Phone",
                "consentLocation": True,
                "consentNotifications": True,
            },
            headers=_csrf_headers(part_client),
        )
        assert jr.status_code == 200

        # Outside point (~2.6 km north) must NOT match 2 km circle
        out_r = part_client.post(
            f"/exercises/{ex['id']}/location",
            json={"lat": 17.7520, "lon": 83.3185, "source": "simulated", "accuracyMeters": 10},
            headers=_csrf_headers(part_client),
        )
        assert out_r.status_code == 200
        assert out_r.json()["affected"] is False

        # Inside point (~0.5 km north) MUST match and queue exactly ONE push notification
        in_r1 = part_client.post(
            f"/exercises/{ex['id']}/location",
            json={"lat": 17.7330, "lon": 83.3185, "source": "simulated", "accuracyMeters": 15},
            headers=_csrf_headers(part_client),
        )
        assert in_r1.status_code == 200
        assert in_r1.json()["affected"] is True
        assert in_r1.json()["notification"]["deduplicated"] is False

        # Second ping inside MUST be deduplicated (no duplicate push)
        in_r2 = part_client.post(
            f"/exercises/{ex['id']}/location",
            json={"lat": 17.7320, "lon": 83.3185, "source": "simulated", "accuracyMeters": 15},
            headers=_csrf_headers(part_client),
        )
        assert in_r2.status_code == 200
        assert in_r2.json()["notification"]["deduplicated"] is True

        # Admin participant list MUST NOT expose raw private GPS coordinates
        pr = admin_client.get("/admin/participants")
        assert pr.status_code == 200
        row = pr.json()["items"][0]
        assert row["isAffected"] is True
        assert "lat" not in row and "lon" not in row and "location" not in row

        # Push history stays honestly `queued` while FCM is disabled
        ph = admin_client.get("/admin/push-history").json()["items"]
        assert len(ph) == 1
        assert ph[0]["status"] == "queued"
        assert ph[0]["title"].startswith("SIMULATION —")

        # Participant presses "I'm Safe" and triggers simulated SOS
        rr = part_client.post(
            f"/exercises/{ex['id']}/respond",
            json={"status": "safe", "note": "On roof"},
            headers=_csrf_headers(part_client),
        )
        assert rr.status_code == 201
        sos_r = part_client.post(
            f"/exercises/{ex['id']}/sos",
            json={"message": "Drill check"},
            headers=_csrf_headers(part_client),
        )
        assert sos_r.status_code == 201
        assert "NO" in sos_r.json()["disclaimer"].upper() or "NOT" in sos_r.json()["disclaimer"].upper()

        # Dashboard reflects live real counts
        dash = admin_client.get("/admin/dashboard").json()["stats"]
        assert dash["activeSimulations"] == 1
        assert dash["enrolledParticipants"] == 1
        assert dash["affectedParticipants"] == 1
        assert dash["confirmedSafe"] == 1
        assert dash["activeSos"] == 1

        # Self-test push returns honest unconfigured status when FCM disabled
        tp = part_client.post("/push/test?lang=en", headers=_csrf_headers(part_client))
        assert tp.status_code == 200
        assert tp.json()["status"] == "unconfigured"

        # Admin ends exercise
        er = admin_client.post(f"/admin/exercises/{ex['id']}/end", headers=_csrf_headers(admin_client))
        assert er.status_code == 200 and er.json()["status"] == "ended"
        assert admin_client.get("/admin/dashboard").json()["stats"]["activeSimulations"] == 0


def test_polygon_boundary_matching():
    app, store = _make_app_and_store()
    with TestClient(app) as admin_client, TestClient(app) as part_client:
        r = admin_client.post(
            "/auth/register",
            json={"email": "polyadmin@example.com", "password": "AdminPassword123!"},
            headers=_csrf_headers(admin_client),
        )
        store.users_by_id[r.json()["id"]]["role"] = "ADMIN"
        part_client.post(
            "/auth/register",
            json={"email": "polyeval@example.com", "password": "EvalPassword123!"},
            headers=_csrf_headers(part_client),
        )

        polygon = {
            "type": "Polygon",
            "coordinates": [[[83.30, 17.70], [83.34, 17.70], [83.34, 17.74], [83.30, 17.74], [83.30, 17.70]]],
        }
        ex = admin_client.post(
            "/admin/exercises",
            json={
                "name": "Polygon Cyclone Drill",
                "hazardType": "cyclone",
                "lat": 17.72,
                "lon": 83.32,
                "radiusMeters": None,
                "geometry": polygon,
                "status": "active",
            },
            headers=_csrf_headers(admin_client),
        ).json()

        part_client.post(
            "/exercises/join",
            json={"token": ex["inviteToken"], "consentLocation": True, "consentNotifications": True},
            headers=_csrf_headers(part_client),
        )
        inside = part_client.post(
            f"/exercises/{ex['id']}/location",
            json={"lat": 17.72, "lon": 83.32, "source": "simulated"},
            headers=_csrf_headers(part_client),
        ).json()
        outside = part_client.post(
            f"/exercises/{ex['id']}/location",
            json={"lat": 17.60, "lon": 83.10, "source": "simulated"},
            headers=_csrf_headers(part_client),
        ).json()
        assert inside["affected"] is True and inside["matchLevel"] == "polygon"
        assert outside["affected"] is False
