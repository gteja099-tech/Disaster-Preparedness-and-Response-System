"""Comprehensive unit & API tests for the Saathi Family Safety Network."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient

from saathi_api.main import create_app
from saathi_api.services.geofence import (
    approximate_lon_lat,
    find_matching_alerts,
    match_point_to_alert,
)
from saathi_api.services.sachet import parse_cap_xml, parse_rss_identifiers
from saathi_api.services.sms import hash_phone, mask_phone, normalize_indian_phone, render_sms_template
from saathi_api.settings import Settings
from saathi_db.exceptions import CONFLICT, NOT_FOUND, StoreError


# ------------------------------------------------------------------ #
# Pure unit tests: Geofencing, CAP XML, SMS templates
# ------------------------------------------------------------------ #
def test_geofence_polygon_inside_outside_and_uncertain():
    alert = {
        "id": "a1",
        "hazardType": "cyclone",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[83.24, 17.65], [83.38, 17.65], [83.38, 17.78], [83.24, 17.78], [83.24, 17.65]]],
        },
        "areas": ["Visakhapatnam Coastal"],
    }
    inside = match_point_to_alert(83.31, 17.71, alert)
    assert inside and inside["matchLevel"] == "polygon" and inside["uncertain"] is False

    outside = match_point_to_alert(82.90, 17.71, alert)
    assert outside is None

    # Just outside west edge (~300m) with 1000m accuracy -> uncertain match
    near = match_point_to_alert(83.237, 17.71, alert, accuracy_meters=1000.0)
    assert near and near["matchLevel"] == "uncertain" and near["uncertain"] is True


def test_geofence_circle_and_district_and_overlapping():
    circle_alert = {
        "id": "c1",
        "hazardType": "severe_storm",
        "circle": {"lon": 83.30, "lat": 17.70, "radiusKm": 5.0},
        "areas": ["Port Area"],
    }
    district_alert = {
        "id": "d1",
        "hazardType": "flood",
        "areas": ["Visakhapatnam"],
    }
    invalid_poly = {
        "id": "bad",
        "hazardType": "flood",
        "geometry": {"type": "Polygon", "coordinates": [[[83.0, 17.0], [83.2, 17.2]]]},  # malformed
    }
    assert match_point_to_alert(83.30, 17.71, circle_alert)["matchLevel"] == "circle"  # type: ignore[index]
    assert match_point_to_alert(80.0, 15.0, district_alert, district_hint="Visakhapatnam")["matchLevel"] == "district"  # type: ignore[index]
    assert match_point_to_alert(83.1, 17.1, invalid_poly) is None

    overlapping = find_matching_alerts(83.30, 17.71, [circle_alert, district_alert], district_hint="Visakhapatnam")
    assert len(overlapping) == 2


def test_sachet_cap_xml_swaps_lat_lon_and_filters_test():
    valid_cap = b"""<?xml version="1.0" encoding="UTF-8"?>
    <alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>IN-CAP-001</identifier>
      <sender>IMD</sender>
      <sent>2026-12-26T06:00:00+05:30</sent>
      <status>Actual</status>
      <msgType>Alert</msgType>
      <info>
        <event>Cyclone</event>
        <severity>Severe</severity>
        <urgency>Expected</urgency>
        <certainty>Likely</certainty>
        <expires>2026-12-27T06:00:00+05:30</expires>
        <headline>Cyclone Warning</headline>
        <instruction>Stay indoors away from windows.</instruction>
        <area>
          <areaDesc>Visakhapatnam</areaDesc>
          <polygon>17.65,83.24 17.65,83.38 17.78,83.38 17.78,83.24 17.65,83.24</polygon>
        </area>
      </info>
    </alert>"""
    parsed = parse_cap_xml(valid_cap)
    assert parsed is not None
    assert parsed["hazardType"] == "cyclone"
    # CAP lat,lon must convert to GeoJSON [lon, lat]
    first_pt = parsed["geometry"]["coordinates"][0][0]
    assert first_pt == [83.24, 17.65]

    test_cap = valid_cap.replace(b"<status>Actual</status>", b"<status>Test</status>")
    assert parse_cap_xml(test_cap) is None


def test_sachet_html_index_and_multilingual_info_selection():
    html = b"""<html><body>
      <a href="https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=1798256687633028">Alert 1</a>
      <a href="https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=1798256687633028">Dup</a>
      <a href="https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=1798256528156028">Alert 2</a>
    </body></html>"""
    entries = parse_rss_identifiers(html, content_type="text/html;charset=UTF-8")
    assert [e["guid"] for e in entries] == ["1798256687633028", "1798256528156028"]

    bilingual_cap = b"""<cap:alert xmlns:cap="urn:oasis:names:tc:emergency:cap:1.2">
      <cap:identifier>IN-MULTI-1</cap:identifier>
      <cap:sender>Rajasthan-SDMA</cap:sender>
      <cap:status>Actual</cap:status>
      <cap:msgType>Update</cap:msgType>
      <cap:info>
        <cap:language>HI</cap:language>
        <cap:event>Dense Fog</cap:event>
        <cap:headline>Hindi headline</cap:headline>
        <cap:expires>2026-12-27T06:00:00+05:30</cap:expires>
      </cap:info>
      <cap:info>
        <cap:language>en-IN</cap:language>
        <cap:event>Dense Fog</cap:event>
        <cap:severity>Severe</cap:severity>
        <cap:headline>English headline</cap:headline>
        <cap:instruction>Follow SDMA guidelines.</cap:instruction>
        <cap:parameter>
          <cap:valueName>Polygon URL</cap:valueName>
          <cap:value>https://sachet.ndma.gov.in/cap_public_website/FetchPolygonXMLFile?identifier=1798256687633028</cap:value>
        </cap:parameter>
        <cap:expires>2026-12-27T06:00:00+05:30</cap:expires>
      </cap:info>
    </cap:alert>"""
    parsed = parse_cap_xml(bilingual_cap)
    assert parsed is not None
    assert parsed["headline"] == "English headline"
    assert parsed["localizedHeadlines"]["hi"] == "Hindi headline"
    assert parsed["polygonUrl"].endswith("FetchPolygonXMLFile?identifier=1798256687633028")


def test_sms_phone_masking_and_reviewed_templates():
    norm = normalize_indian_phone("+91 98765 43210")
    assert norm == "919876543210"
    assert mask_phone(norm) == "+91 ••••••3210"
    assert "9876543210" not in mask_phone(norm)
    assert len(hash_phone(norm)) == 64

    en = render_sms_template("official_warning", "en", {"hazard": "cyclone", "area": "Vizag", "issuer": "IMD"})
    te = render_sms_template("official_warning", "te", {"hazard": "తుఫాను", "area": "విశాఖపట్నం", "issuer": "IMD"})
    assert "not a govt message" in en
    assert "విశాఖపట్నం" in te
    assert approximate_lon_lat(83.23456, 17.71234) == (83.23, 17.71)


# ------------------------------------------------------------------ #
# In-memory SafetyRepository double for fast 3-account API tests
# ------------------------------------------------------------------ #
class _InMemorySafetyRepo:
    def __init__(self) -> None:
        self._seq = 0
        self.families: dict[str, dict[str, Any]] = {}
        self.members: dict[tuple[str, str], dict[str, Any]] = {}
        self.invites: dict[str, dict[str, Any]] = {}
        self.shares: dict[tuple[str, bool], dict[str, Any]] = {}
        self.locs: dict[tuple[str, bool], dict[str, Any]] = {}
        self.saved: dict[str, dict[str, Any]] = {}
        self.alerts: dict[str, dict[str, Any]] = {}
        self.matches: set[str] = set()
        self.prefs: dict[str, dict[str, Any]] = {}
        self.outbox: dict[str, dict[str, Any]] = {}
        self.notifs: list[dict[str, Any]] = []
        self.sos: dict[str, dict[str, Any]] = {}
        self.checkins: list[dict[str, Any]] = []
        self.consents: list[dict[str, Any]] = []

    def _nid(self, prefix: str = "id") -> str:
        self._seq += 1
        return f"{prefix}-{self._seq}"

    def _now(self) -> datetime:
        return datetime.now(timezone.utc)

    def _iso(self, dt: datetime | None) -> str | None:
        return dt.isoformat().replace("+00:00", "Z") if dt else None

    def record_consent(self, user_id, scope, granted, details=None):
        doc = {"id": self._nid("con"), "userId": user_id, "scope": scope, "granted": bool(granted), "details": details or {}, "updatedAt": self._iso(self._now())}
        self.consents.insert(0, doc)
        return doc

    def list_consents(self, user_id):
        return [c for c in self.consents if c["userId"] == user_id]

    def create_family(self, owner_id, owner_display_name, name, *, require_approval=False, is_demo=False):
        fid = self._nid("fam")
        fam = {"id": fid, "name": name, "ownerId": owner_id, "requireApproval": require_approval, "isDemo": is_demo}
        self.families[fid] = fam
        self.members[(fid, owner_id)] = {"id": self._nid("m"), "familyId": fid, "userId": owner_id, "role": "owner", "status": "active", "displayName": owner_display_name, "isDemo": is_demo}
        return {**fam, "role": "owner", "memberCount": 1}

    def get_family(self, family_id):
        return self.families.get(family_id)

    def get_membership(self, family_id, user_id):
        return self.members.get((family_id, user_id))

    def list_user_families(self, user_id, *, include_demo=True):
        out = []
        for (fid, uid), m in self.members.items():
            if uid == user_id and m["status"] == "active":
                g = self.families.get(fid)
                if g and (include_demo or not g.get("isDemo")):
                    out.append({**g, "role": m["role"], "memberCount": len(self.list_family_members(fid))})
        return out

    def update_family(self, family_id, patch):
        self.families[family_id].update(patch)
        return self.families[family_id]

    def delete_family(self, family_id):
        if family_id not in self.families:
            return False
        del self.families[family_id]
        for k in [k for k in self.members if k[0] == family_id]:
            del self.members[k]
        return True

    def list_family_members(self, family_id, *, include_pending=False):
        allowed = {"active", "pending"} if include_pending else {"active"}
        return [m for (fid, _), m in self.members.items() if fid == family_id and m["status"] in allowed]

    def upsert_membership(self, family_id, user_id, display_name, role="member", status="active", *, is_demo=False):
        m = {"id": self._nid("m"), "familyId": family_id, "userId": user_id, "role": role, "status": status, "displayName": display_name, "isDemo": is_demo}
        self.members[(family_id, user_id)] = m
        return m

    def update_membership(self, family_id, user_id, patch):
        self.members[(family_id, user_id)].update(patch)
        return self.members[(family_id, user_id)]

    def remove_member(self, family_id, user_id):
        return self.members.pop((family_id, user_id), None) is not None

    def create_invitation(self, family_id, token_hash, created_by, *, role="member", single_use=True, max_uses=1, expires_at, is_demo=False):
        iid = self._nid("inv")
        doc = {"id": iid, "familyId": family_id, "tokenHash": token_hash, "createdBy": created_by, "role": role, "singleUse": single_use, "usedCount": 0, "maxUses": max_uses, "revoked": False, "expiresAt": expires_at, "isDemo": is_demo}
        self.invites[token_hash] = doc
        out = dict(doc)
        out.pop("tokenHash")
        return {**out, "expiresAt": self._iso(expires_at)}

    def list_invitations(self, family_id):
        return [{k: v for k, v in d.items() if k != "tokenHash"} for d in self.invites.values() if d["familyId"] == family_id and not d["revoked"]]

    def consume_invitation(self, token_hash):
        d = self.invites.get(token_hash)
        if not d:
            raise StoreError(NOT_FOUND, "Invalid invite")
        if d["revoked"] or d["usedCount"] >= d["maxUses"] or d["expiresAt"] <= self._now():
            raise StoreError(CONFLICT, "Invite expired or used")
        d["usedCount"] += 1
        return {k: v for k, v in d.items() if k != "tokenHash"}

    def revoke_invitation(self, family_id, invite_id):
        for d in self.invites.values():
            if d["id"] == invite_id and d["familyId"] == family_id:
                d["revoked"] = True
                return True
        return False

    def set_location_share(self, user_id, family_ids, *, precision, paused, duration_mode, expires_at, is_demo=False):
        doc = {"userId": user_id, "familyIds": list(family_ids), "precision": precision, "paused": paused, "durationMode": duration_mode, "expiresAt": self._iso(expires_at), "isDemo": is_demo, "_exp": expires_at}
        self.shares[(user_id, is_demo)] = doc
        return {k: v for k, v in doc.items() if k != "_exp"}

    def get_location_share(self, user_id, *, is_demo=False):
        d = self.shares.get((user_id, is_demo))
        if not d or d["_exp"] <= self._now():
            return None
        return {k: v for k, v in d.items() if k != "_exp"}

    def stop_location_share(self, user_id, *, is_demo=False):
        self.shares.pop((user_id, is_demo), None)
        self.locs.pop((user_id, is_demo), None)

    def upsert_current_location(self, user_id, lon, lat, *, accuracy_meters, precision, expires_at, is_demo=False):
        doc = {"userId": user_id, "location": {"type": "Point", "coordinates": [lon, lat]}, "accuracyMeters": accuracy_meters, "precision": precision, "updatedAt": self._iso(self._now()), "isDemo": is_demo}
        self.locs[(user_id, is_demo)] = doc
        return doc

    def get_current_location(self, user_id, *, is_demo=False):
        return self.locs.get((user_id, is_demo))

    def list_family_shared_locations(self, family_id):
        out = []
        for m in self.list_family_members(family_id):
            is_demo = bool(m.get("isDemo"))
            sh = self.get_location_share(m["userId"], is_demo=is_demo)
            lo = self.get_current_location(m["userId"], is_demo=is_demo)
            enabled = bool(sh and not sh["paused"] and family_id in sh["familyIds"])
            coords = lo["location"]["coordinates"] if (enabled and lo) else None
            out.append({"userId": m["userId"], "displayName": m["displayName"], "sharingEnabled": enabled, "paused": bool(sh and sh["paused"]), "lon": coords[0] if coords else None, "lat": coords[1] if coords else None, "isDemo": is_demo})
        return out

    def upsert_alert(self, alert):
        aid = alert.get("officialId") or self._nid("al")
        doc = {**alert, "id": aid, "isDemo": bool(alert.get("isDemo", False))}
        self.alerts[aid] = doc
        return doc

    def list_active_alerts(self, *, include_demo=False, demo_only=False):
        out = []
        for d in self.alerts.values():
            if demo_only and not d.get("isDemo"):
                continue
            if not demo_only and not include_demo and d.get("isDemo"):
                continue
            out.append(d)
        return out

    def get_alert(self, alert_id):
        return self.alerts.get(alert_id)

    def record_alert_match(self, dedupe_key, user_id, alert_id, target_type, target_id, match_level, *, distance_meters=None, is_demo=False):
        if dedupe_key in self.matches:
            return None
        self.matches.add(dedupe_key)
        return {"dedupeKey": dedupe_key, "alertId": alert_id, "matchLevel": match_level}

    def get_notification_prefs(self, user_id):
        return self.prefs.get(user_id, {"userId": user_id, "smsEnabled": False, "phoneMasked": None, "phoneVerified": False, "language": "en", "shareWarningsWithFamily": False, "familyRecipientIds": []})

    def upsert_notification_prefs(self, user_id, patch):
        cur = dict(self.get_notification_prefs(user_id))
        cur.update(patch)
        self.prefs[user_id] = cur
        return {k: v for k, v in cur.items() if k != "phoneHash"}

    def enqueue_outbox(self, entry):
        if entry["dedupeKey"] in self.outbox:
            return None
        doc = {**entry, "id": self._nid("ob")}
        self.outbox[entry["dedupeKey"]] = doc
        return doc

    def list_outbox(self, user_id, *, limit=50):
        return [d for d in self.outbox.values() if d["userId"] == user_id]

    def add_notification(self, entry):
        doc = {**entry, "id": self._nid("n"), "read": False, "createdAt": self._iso(self._now())}
        self.notifs.insert(0, doc)
        return doc

    def list_notifications(self, user_id, *, limit=50):
        return [n for n in self.notifs if n["userId"] == user_id]

    def create_sos_event(self, payload):
        sid = self._nid("sos")
        doc = {"id": sid, **payload, "status": "active", "acknowledgedBy": [], "createdAt": self._iso(self._now())}
        self.sos[sid] = doc
        return doc

    def get_sos_event(self, sos_id):
        return self.sos.get(sos_id)

    def list_active_sos_for_user(self, user_id, family_ids):
        return [s for s in self.sos.values() if s["status"] == "active" and (s["requesterId"] == user_id or any(f in family_ids for f in s.get("familyIds", [])))]

    def acknowledge_sos(self, sos_id, user_id, display_name):
        s = self.sos[sos_id]
        s["acknowledgedBy"].append({"userId": user_id, "displayName": display_name})
        return s

    def resolve_sos(self, sos_id, status="resolved"):
        self.sos[sos_id]["status"] = status
        return self.sos[sos_id]

    def create_checkin(self, payload):
        doc = {"id": self._nid("ci"), **payload, "createdAt": self._iso(self._now())}
        self.checkins.insert(0, doc)
        return doc

    def list_family_checkins(self, family_id, *, limit=50):
        return [c for c in self.checkins if c["familyId"] == family_id]

    def reset_demo_data(self, owner_id):
        removed = 0
        for fid in [k for k, v in self.families.items() if v.get("isDemo") and v["ownerId"] == owner_id]:
            del self.families[fid]
            removed += 1
        self.alerts = {k: v for k, v in self.alerts.items() if not v.get("isDemo")}
        self.notifs = [n for n in self.notifs if not n.get("isDemo")]
        self.outbox = {k: v for k, v in self.outbox.items() if not v.get("isDemo")}
        return {"family_groups": removed}


def _register(client: TestClient, name: str, email: str, password: str = "SafePass#2026") -> dict[str, str]:
    c_res = client.get("/auth/csrf")
    assert c_res.status_code == 200
    csrf = c_res.cookies.get("saathi_csrf") or c_res.json().get("csrfToken")
    assert csrf
    res = client.post("/auth/register", json={"name": name, "email": email, "password": password}, headers={"X-CSRF-Token": csrf})
    assert res.status_code == 201, res.text
    csrf_after = res.cookies.get("saathi_csrf") or csrf
    return {"X-CSRF-Token": csrf_after}


def test_three_accounts_family_security_location_and_demo_isolation(store, engine):
    store.safety = _InMemorySafetyRepo()
    cfg = Settings(environment="test", sachet_enabled=False, demo_mode_enabled=True, rate_limit_enabled=False)
    app = create_app(store=store, engine=engine, settings=cfg)

    with TestClient(app) as client_a, TestClient(app) as client_b, TestClient(app) as client_c:
        csrf_a = _register(client_a, "Owner A", "owner-a@example.com")
        csrf_b = _register(client_b, "Member B", "member-b@example.com")
        csrf_c = _register(client_c, "Outsider C", "outsider-c@example.com")

        # 1. Owner A creates family circle & single-use invite
        fam_res = client_a.post("/families", json={"name": "Rao Circle"}, headers=csrf_a)
        assert fam_res.status_code == 201
        fid = fam_res.json()["id"]

        inv_res = client_a.post(f"/families/{fid}/invites", json={"singleUse": True}, headers=csrf_a)
        assert inv_res.status_code == 201
        token = inv_res.json()["token"]
        # Raw token must NOT be persisted
        assert all(d.get("tokenHash") != token for d in store.safety.invites.values())

        # 2. Member B joins with token; reusing single-use token fails
        join_res = client_b.post("/families/join", json={"token": token, "displayName": "Member B"}, headers=csrf_b)
        assert join_res.status_code == 200
        reuse_res = client_c.post("/families/join", json={"token": token}, headers=csrf_c)
        assert reuse_res.status_code == 409

        # 3. Unrelated Account C blocked from reading family/locations
        assert client_c.get(f"/families/{fid}").status_code == 403
        assert client_c.get(f"/families/{fid}/locations").status_code == 403

        # 4. Consent enforcement: cannot share without explicit consentGranted=true
        deny_res = client_b.post("/locations/share", json={"familyIds": [fid], "consentGranted": False}, headers=csrf_b)
        assert deny_res.status_code == 400
        assert client_b.patch("/locations/current", json={"lon": 83.31, "lat": 17.71}, headers=csrf_b).status_code == 403

        # Enable sharing & stop removes coordinates
        ok_share = client_b.post("/locations/share", json={"familyIds": [fid], "precision": "approximate", "duration": "1h", "consentGranted": True}, headers=csrf_b)
        assert ok_share.status_code == 200
        upd = client_b.patch("/locations/current", json={"lon": 83.3145, "lat": 17.7145, "accuracyMeters": 20}, headers=csrf_b)
        assert upd.status_code == 200
        assert upd.json()["location"]["location"]["coordinates"] == [83.31, 17.71]  # approximate rounding!

        client_b.delete("/locations/share", headers=csrf_b)
        locs_after = client_a.get(f"/families/{fid}/locations").json()["items"]
        mem_b = [m for m in locs_after if m["displayName"] == "Member B"][0]
        assert mem_b["sharingEnabled"] is False and mem_b["lat"] is None

        # 5. Isolated simulation mode: full geofence + dedupe SMS + reset
        assert client_a.post("/demo/setup", headers=csrf_a).status_code == 201
        assert client_a.post("/demo/trigger-cyclone", headers=csrf_a).status_code == 201
        st = client_a.get("/demo/state").json()
        arjun = [m for m in st["locations"] if "Arjun" in m["displayName"]][0]
        mv1 = client_a.post("/demo/move-member", json={"memberUserId": arjun["userId"], "lon": 83.31, "lat": 17.72}, headers=csrf_a)
        assert mv1.status_code == 200 and len(mv1.json()["alertMatches"]) == 1
        assert mv1.json()["alertMatches"][0]["newlyMatched"] is True
        # Moving again inside same warning is deduplicated!
        mv2 = client_a.post("/demo/move-member", json={"memberUserId": arjun["userId"], "lon": 83.32, "lat": 17.73}, headers=csrf_a)
        assert mv2.json()["alertMatches"][0]["newlyMatched"] is False
        # Demo SMS outbox records demo_only
        outbox = client_a.get("/demo/state").json()["outbox"]
        assert len(outbox) == 1 and outbox[0]["status"] == "demo_only"
        # Reset removes ONLY demo records (real Rao Circle untouched!)
        assert client_a.delete("/demo/reset", headers=csrf_a).status_code == 200
        assert len(client_a.get("/families").json()["items"]) == 1


def test_simulation_disabled_in_production(store, engine):
    store.safety = _InMemorySafetyRepo()
    cfg = Settings(environment="production", cookie_secure=False, sachet_enabled=False, demo_mode_enabled=True, rate_limit_enabled=False)
    app = create_app(store=store, engine=engine, settings=cfg)
    with TestClient(app) as client:
        csrf = _register(client, "Prod User", "prod@example.com")
        res = client.post("/demo/setup", headers=csrf)
        assert res.status_code == 403
        assert res.json()["code"] == "DEMO_DISABLED"
