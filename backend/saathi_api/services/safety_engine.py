"""Orchestration service for geofencing triggers, deduplicated alerts, and family notifications."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any

from saathi_api.services.catalog import CatalogService
from saathi_api.services.geofence import find_matching_alerts
from saathi_api.services.realtime import FamilyRealtimeHub
from saathi_api.services.sachet import SachetAlertClient
from saathi_api.services.sms import SmsService, render_sms_template

logger = logging.getLogger("saathi_api.safety_engine")


class SafetyNetworkEngine:
    """Runs geofence matching, creates deduplicated notifications, and pushes WS events."""

    def __init__(
        self,
        *,
        catalog: CatalogService,
        sachet: SachetAlertClient,
        sms: SmsService,
        hub: FamilyRealtimeHub,
    ) -> None:
        self.catalog = catalog
        self.sachet = sachet
        self.sms = sms
        self.hub = hub
        self.last_alert_sync_status: str = "idle"
        self.last_alert_sync_at: str | None = None

    def _safety_repo(self, store: Any):
        return getattr(store, "safety", None)

    async def sync_sachet_alerts(self, store: Any) -> dict[str, Any]:
        """Fetch latest official alerts from NDMA SACHET and upsert into MongoDB."""
        repo = self._safety_repo(store)
        alerts, status = await self.sachet.fetch_active_alerts()
        self.last_alert_sync_status = status
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        if status in {"ok", "not_modified"}:
            self.last_alert_sync_at = now_iso
        if repo is not None and alerts:
            for al in alerts:
                if str(al.get("msgType") or "").lower() == "cancel":
                    # Mark cancelled alert AND any referenced superseded officialId(s) as Cancel
                    for ref in al.get("references") or []:
                        parts = ref.split(",")
                        if len(parts) >= 2 and parts[1].strip():
                            ref_id = parts[1].strip()
                            repo.disaster_alerts.update_many(
                                {"officialId": ref_id, "isDemo": False},
                                {"$set": {"msgType": "Cancel"}},
                            )
                repo.upsert_alert(al)
        return {"status": status, "ingested": len(alerts), "checkedAt": now_iso}

    async def evaluate_point_against_alerts(
        self,
        store: Any,
        *,
        user_id: str,
        display_name: str,
        lon: float,
        lat: float,
        accuracy_meters: float | None = None,
        target_type: str = "current",
        target_id: str = "current",
        label: str | None = None,
        district_hint: str | None = None,
        include_demo: bool = False,
        demo_only: bool = False,
    ) -> list[dict[str, Any]]:
        """Evaluate one location against active alerts and record deduplicated notifications."""
        repo = self._safety_repo(store)
        if repo is None:
            return []

        alerts = repo.list_active_alerts(include_demo=include_demo, demo_only=demo_only)
        matches = find_matching_alerts(
            lon,
            lat,
            alerts,
            accuracy_meters=accuracy_meters,
            district_hint=district_hint,
        )
        if not matches:
            return []

        prefs = repo.get_notification_prefs(user_id)
        lang = prefs.get("language", "en")
        results: list[dict[str, Any]] = []

        for m in matches:
            alert = m["alert"]
            is_demo = bool(alert.get("isDemo", False) or demo_only)
            alert_id = alert["id"]
            dedupe_key = f"{user_id}:{alert_id}:{target_type}:{target_id}:{alert.get('msgType', 'Alert')}"
            recorded = repo.record_alert_match(
                dedupe_key=dedupe_key,
                user_id=user_id,
                alert_id=alert_id,
                target_type=target_type,
                target_id=target_id,
                match_level=m["matchLevel"],
                distance_meters=m["distanceMeters"],
                is_demo=is_demo,
            )
            results.append(
                {
                    "alertId": alert_id,
                    "headline": alert.get("headline"),
                    "hazardType": alert.get("hazardType"),
                    "severity": alert.get("severity"),
                    "issuer": alert.get("issuer"),
                    "matchLevel": m["matchLevel"],
                    "uncertain": m["uncertain"],
                    "distanceMeters": m["distanceMeters"],
                    "isDemo": is_demo,
                    "newlyMatched": recorded is not None,
                }
            )
            if recorded is None:
                continue  # Deduplicated: never spam on refresh!

            area_str = ", ".join(alert.get("areas") or []) or district_hint or "monitored area"
            cat = "saved_location_warning" if target_type == "saved" else "official_warning"
            prefix = "[SIMULATION] " if is_demo else ""

            # 1. In-app warning to affected user
            notif = repo.add_notification(
                {
                    "userId": user_id,
                    "category": cat,
                    "title": f"{prefix}{alert.get('headline', 'Official Warning')}",
                    "body": (
                        f"Matched via {m['matchLevel']} boundary"
                        f"{' (uncertain due to GPS accuracy)' if m['uncertain'] else ''}. "
                        f"Source: {alert.get('issuer')}. Area: {area_str}."
                    ),
                    "severity": alert.get("severity", "moderate"),
                    "sourceUrl": alert.get("sourceUrl"),
                    "alertId": alert_id,
                    "isDemo": is_demo,
                    "metadata": {"matchLevel": m["matchLevel"], "targetType": target_type, "label": label},
                }
            )

            # 2. SMS outbox entry (demo_only when credentials missing or simulation mode)
            sms_text = render_sms_template(
                cat,
                lang,
                {
                    "hazard": alert.get("hazardType", "disaster"),
                    "area": area_str,
                    "issuer": alert.get("issuer", "official authority"),
                    "instruction": alert.get("instructions") or "Follow official advisories.",
                    "url": alert.get("sourceUrl") or "https://sachet.ndma.gov.in/",
                    "label": label or "Saved location",
                },
            )
            sms_status = "demo_only" if (is_demo or not self.sms.is_live_configured) else (
                "queued" if (prefs.get("smsEnabled") and prefs.get("phoneVerified")) else "suppressed"
            )
            repo.enqueue_outbox(
                {
                    "dedupeKey": f"sms:{dedupe_key}",
                    "userId": user_id,
                    "category": cat,
                    "channel": "sms",
                    "provider": "demo" if is_demo else self.sms.provider,
                    "status": sms_status,
                    "recipientMasked": prefs.get("phoneMasked") or "Not configured",
                    "message": sms_text,
                    "alertId": alert_id,
                    "isDemo": is_demo,
                }
            )

            # 3. Automatic family warnings (strictly respecting shareWarningsWithFamily consent)
            if is_demo or (target_type == "current" and prefs.get("shareWarningsWithFamily")):
                families = repo.list_user_families(user_id, include_demo=is_demo)
                allowed_recipients = set(prefs.get("familyRecipientIds") or [])
                for fam in families:
                    if bool(fam.get("isDemo", False)) != is_demo:
                        continue
                    members = repo.list_family_members(fam["id"])
                    fam_notice = (
                        f"{prefix}{display_name}'s recently shared location falls within an "
                        f"official {alert.get('hazardType', 'disaster').replace('_', ' ')} warning area ({area_str})."
                    )
                    for mem in members:
                        if mem["userId"] == user_id:
                            continue
                        if allowed_recipients and mem["userId"] not in allowed_recipients:
                            continue
                        repo.add_notification(
                            {
                                "userId": mem["userId"],
                                "familyId": fam["id"],
                                "category": "family_assistance",
                                "title": f"{prefix}Family warning notice — {display_name}",
                                "body": fam_notice,
                                "severity": alert.get("severity", "moderate"),
                                "sourceUrl": alert.get("sourceUrl"),
                                "alertId": alert_id,
                                "isDemo": is_demo,
                            }
                        )
                    await self.hub.broadcast(
                        fam["id"],
                        "alert_match",
                        {
                            "userId": user_id,
                            "displayName": display_name,
                            "alertId": alert_id,
                            "headline": alert.get("headline"),
                            "hazardType": alert.get("hazardType"),
                            "severity": alert.get("severity"),
                            "area": area_str,
                            "matchLevel": m["matchLevel"],
                            "isDemo": is_demo,
                            "notificationId": notif["id"],
                        },
                    )
        return results

    def build_alert_precautions(
        self,
        alert: dict[str, Any],
        *,
        plan: dict[str, Any] | None = None,
        lang: str = "en",
    ) -> dict[str, Any]:
        """Return strictly separated: Official warning / Official precautions / Family reminders.

        Never alters official warning severity, area, expiration, or wording.
        Does NOT send GPS coordinates, phone numbers, or member names to any LLM.
        """
        hazard = str(alert.get("hazardType") or "severe_storm")
        guide = self.catalog.get_guide(hazard, "IN-GENERAL", lang) or {}
        official_steps: list[str] = []
        if alert.get("instructions"):
            official_steps.append(str(alert["instructions"]))
        for sec_key in ("before", "during"):
            val = guide.get(sec_key)
            if isinstance(val, list):
                for s in val[:3]:
                    if isinstance(s, str):
                        official_steps.append(s)
                    elif isinstance(s, dict) and s.get("body"):
                        official_steps.append(str(s["body"]))
        if not official_steps:
            official_steps = [
                "Follow official instructions from your State Disaster Management Authority and district administration.",
                "Stay away from exposed hazards and keep emergency numbers (112 / 1077) ready.",
            ]

        reminders: list[str] = []
        if plan:
            inp = plan.get("input") or {}
            hh = inp.get("household") or {}
            children = int(hh.get("children") or 0)
            older = int(hh.get("olderAdults") or 0)
            pets = int(hh.get("pets") or 0)
            if children > 0:
                reminders.append(f"Keep drinking water, comfort items, and ID copies ready for {children} child(ren).")
            if older > 0:
                reminders.append(f"Pack prescribed medications, eyeglasses, and mobility aids for {older} older adult(s).")
            if pets > 0:
                reminders.append(f"Prepare a carrier, leash, and extra water/food for {pets} pet(s).")
            pending = [
                c.get("label")
                for c in (plan.get("checklist") or [])
                if not c.get("done") and c.get("label")
            ]
            for label in pending[:3]:
                reminders.append(f"Unchecked item from your plan: {label}")
        if not reminders:
            reminders.append("Review your family emergency plan, water supply, charged torch, and backup contacts.")

        return {
            "officialWarning": {
                "id": alert.get("id"),
                "officialId": alert.get("officialId"),
                "headline": alert.get("headline"),
                "description": alert.get("description"),
                "issuer": alert.get("issuer"),
                "severity": alert.get("severity"),
                "urgency": alert.get("urgency"),
                "areas": alert.get("areas") or [],
                "effectiveAt": alert.get("effectiveAt"),
                "expiresAt": alert.get("expiresAt"),
                "sourceUrl": alert.get("sourceUrl"),
                "isDemo": bool(alert.get("isDemo", False)),
            },
            "officialPrecautions": official_steps[:6],
            "personalizedReminders": reminders[:5],
            "contentLang": "en",
            "languageNotice": (
                None if lang == "en" else "Official reviewed precautions are currently shown in English."
            ),
        }
