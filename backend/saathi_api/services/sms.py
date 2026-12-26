"""Configurable server-side SMS notification service (MSG91 DLT + Demo inbox).

Never sends real SMS unless ``SMS_ENABLED=true`` and valid provider credentials
are supplied. Uses reviewed multilingual message templates — never LLM-invented
emergency precautions.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

import httpx

logger = logging.getLogger("saathi_api.sms")

MSG91_FLOW_URL = "https://control.msg91.com/api/v5/flow/"

# Reviewed, approved notification templates (no LLM-invented instructions).
SMS_TEMPLATES: dict[str, dict[str, str]] = {
    "official_warning": {
        "en": "SAATHI alert notice (not a govt message): {hazard} warning for {area} from {issuer}. {instruction} Official info: {url}",
        "hi": "साथी सूचना (सरकारी संदेश नहीं): {area} के लिए {issuer} की ओर से {hazard} चेतावनी। {instruction} आधिकारिक जानकारी: {url}",
        "te": "సాథి హెచ్చరిక సూచన (ప్రభుత్వ సందేశం కాదు): {area} కోసం {issuer} నుండి {hazard} హెచ్చరిక. {instruction} అధికారిక సమాచారం: {url}",
    },
    "warning_update": {
        "en": "SAATHI warning update: {hazard} alert for {area} ({issuer}) was updated. Official info: {url}",
        "hi": "साथी चेतावनी अपडेट: {area} ({issuer}) के लिए {hazard} चेतावनी अपडेट हुई। जानकारी: {url}",
        "te": "సాథి హెచ్చరిక నవీకరణ: {area} ({issuer}) కోసం {hazard} హెచ్చరిక నవీకరించబడింది. సమాచారం: {url}",
    },
    "warning_cancel": {
        "en": "SAATHI notice: The earlier {hazard} warning for {area} from {issuer} has been cancelled. Check official updates: {url}",
        "hi": "साथी सूचना: {area} के लिए {issuer} की पूर्व {hazard} चेतावनी रद्द की गई है। आधिकारिक अपडेट देखें: {url}",
        "te": "సాథి సూచన: {area} కోసం {issuer} జారీ చేసిన {hazard} హెచ్చరిక రద్దు చేయబడింది. అధికారిక వివరాలు: {url}",
    },
    "family_assistance": {
        "en": "SAATHI family notice: {member}'s recently shared location falls within an official {hazard} warning area ({area}). Please check in safely.",
        "hi": "साथी पारिवारिक सूचना: {member} का हाल ही में साझा किया गया स्थान {area} की {hazard} चेतावनी क्षेत्र में है। कृपया सुरक्षित रूप से संपर्क करें।",
        "te": "సాథి కుటుంబ సూచన: {member} ఇటీవల పంచుకున్న స్థానం {area} అధికారిక {hazard} హెచ్చరిక ప్రాంతంలో ఉంది. దయచేసి సురక్షితంగా సంప్రదించండి.",
    },
    "family_sos": {
        "en": "SAATHI SOS (family alert only, does not call 112): {member} requested assistance. Message: {note}. Open Saathi to respond.",
        "hi": "साथी SOS (केवल पारिवारिक अलर्ट, 112 को कॉल नहीं करता): {member} ने सहायता का अनुरोध किया। संदेश: {note}। साथी ऐप खोलें।",
        "te": "సాథి SOS (కుటుంబ హెచ్చరిక మాత్రమే, 112కి కాల్ చేయదు): {member} సహాయం కోరారు. సందేశం: {note}. స్పందించడానికి సాథి తెరవండి.",
    },
    "checkin_request": {
        "en": "SAATHI check-in: {member} requested a safety status update for {area}. Please confirm inside Saathi.",
        "hi": "साथी चेक-इन: {member} ने {area} के लिए आपकी सुरक्षा स्थिति पूछी है। कृपया साथी में पुष्टि करें।",
        "te": "సాథి చెక్-ఇన్: {member} {area} కోసం మీ భద్రతా స్థితిని కోరారు. దయచేసి సాథిలో నిర్ధారించండి.",
    },
    "saved_location_warning": {
        "en": "SAATHI saved location notice: Official {hazard} warning affects '{label}' ({area}) from {issuer}. Official info: {url}",
        "hi": "साथी सहेजे गए स्थान की सूचना: '{label}' ({area}) के लिए {issuer} की {hazard} चेतावनी। जानकारी: {url}",
        "te": "సాథి సేవ్ చేసిన స్థాన సూచన: '{label}' ({area}) కోసం {issuer} {hazard} హెచ్చరిక. సమాచారం: {url}",
    },
}


def normalize_indian_phone(raw: str) -> str:
    digits = re.sub(r"\D+", "", raw or "")
    if len(digits) == 10 and digits[0] in "6789":
        return "91" + digits
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return digits
    raise ValueError("Enter a valid 10-digit Indian mobile number.")


def mask_phone(normalized: str) -> str:
    tail = normalized[-4:] if len(normalized) >= 4 else "****"
    return f"+91 ••••••{tail}"


def hash_phone(normalized: str) -> str:
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def render_sms_template(category: str, lang: str, variables: dict[str, str]) -> str:
    by_lang = SMS_TEMPLATES.get(category) or SMS_TEMPLATES["official_warning"]
    tpl = by_lang.get(lang) or by_lang["en"]
    safe_vars = {
        "hazard": (variables.get("hazard") or "disaster").replace("_", " "),
        "area": (variables.get("area") or "your monitored area")[:80],
        "issuer": (variables.get("issuer") or "official authority")[:60],
        "instruction": (variables.get("instruction") or "Follow official advisories.")[:160],
        "url": (variables.get("url") or "https://sachet.ndma.gov.in/")[:100],
        "member": (variables.get("member") or "Family member")[:40],
        "note": (variables.get("note") or "Please check in")[:80],
        "label": (variables.get("label") or "saved location")[:40],
    }
    return tpl.format(**safe_vars)[:500]


class SmsService:
    """Delivers SMS via MSG91 Flow API v5 when explicitly configured, or logs to demo outbox."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        provider: str = "demo",
        api_key: str = "",
        sender_id: str = "",
        template_id: str = "",
        entity_id: str = "",
        timeout_seconds: float = 6.0,
    ) -> None:
        self.enabled = enabled
        self.provider = provider
        self.api_key = api_key
        self.sender_id = sender_id
        self.template_id = template_id
        self.entity_id = entity_id
        self.timeout_seconds = timeout_seconds

    @property
    def is_live_configured(self) -> bool:
        return bool(
            self.enabled
            and self.provider == "msg91"
            and self.api_key
            and self.sender_id
            and self.template_id
        )

    def status_summary(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "provider": self.provider,
            "liveConfigured": self.is_live_configured,
            "mode": "live" if self.is_live_configured else "demo_only",
            "requiresForIndia": ["DLT Principal Entity ID", "Approved 6-char Sender ID", "DLT Template / Flow ID", "MSG91 Authkey"],
        }

    async def send(
        self,
        *,
        recipient_normalized: str | None,
        message: str,
        is_demo: bool = False,
    ) -> tuple[str, str | None]:
        """Return ``(status, error)``. Never claims delivered without provider confirmation."""
        if is_demo or not self.is_live_configured or not recipient_normalized:
            return "demo_only", None

        payload = {
            "template_id": self.template_id,
            "sender": self.sender_id,
            "short_url": "0",
            "mobiles": recipient_normalized,
            "VAR1": message[:160],
        }
        headers = {
            "Authkey": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.post(MSG91_FLOW_URL, json=payload, headers=headers)
            if 200 <= res.status_code < 300:
                return "submitted", None
            return "failed", f"Provider returned HTTP {res.status_code}"
        except Exception as exc:
            logger.warning("SMS provider error: %s", exc)
            return "failed", str(exc)[:160]
