"""Firebase Cloud Messaging (FCM) free Web Push service using Firebase Admin SDK.

Security & Honesty Guarantees:
- Service account credentials stay strictly server-side (never exposed to frontend).
- Gracefully reports ``unconfigured`` when credentials are absent.
- Every simulation push notification begins with ``SIMULATION —``.
- Lock-screen copy never includes precise GPS coordinates or private names.
- Never reports provider acceptance as confirmed device delivery.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("saathi_api.fcm")

SIM_PUSH_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "title": "SIMULATION — Saathi {hazard} Exercise",
        "body": "Your enrolled location matches the simulated {hazard} area. Tap to review precautions and confirm your safety. No real emergency.",
        "test_title": "SIMULATION — Saathi Test Notification",
        "test_body": "Web push notifications are configured on your device. No real emergency.",
    },
    "hi": {
        "title": "SIMULATION — साथी {hazard} अभ्यास",
        "body": "आपका स्थान काल्पनिक {hazard} क्षेत्र में है। सुरक्षा कदम देखने और स्थिति पुष्टि के लिए टैप करें। कोई वास्तविक आपातकाल नहीं।",
        "test_title": "SIMULATION — साथी परीक्षण सूचना",
        "test_body": "आपके डिवाइस पर पुश सूचनाएँ सक्रिय हैं। कोई वास्तविक आपातकाल नहीं।",
    },
    "te": {
        "title": "SIMULATION — సాథి {hazard} అభ్యాసం",
        "body": "మీ స్థానం కల్పిత {hazard} ప్రాంతంలో ఉంది. జాగ్రత్తలు చూసి భద్రత నిర్ధారించడానికి ట్యాప్ చేయండి. నిజమైన అత్యవసర పరిస్థితి కాదు.",
        "test_title": "SIMULATION — సాథి పరీక్షా నోటిఫికేషన్",
        "test_body": "మీ పరికరంలో పుష్ నోటిఫికేషన్‌లు సిద్ధంగా ఉన్నాయి. నిజమైన అత్యవసర పరిస్థితి కాదు.",
    },
}


def render_sim_push(lang: str, hazard: str, *, is_test: bool = False) -> tuple[str, str]:
    tpl = SIM_PUSH_TEMPLATES.get(lang) or SIM_PUSH_TEMPLATES["en"]
    hazard_label = (hazard or "disaster").replace("_", " ").title()
    if is_test:
        return tpl["test_title"], tpl["test_body"]
    return tpl["title"].format(hazard=hazard_label), tpl["body"].format(hazard=hazard_label)


class FcmPushService:
    """Firebase Cloud Messaging HTTP v1 sender via ``firebase-admin``."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        credentials_path: str = "",
        credentials_json: str = "",
    ) -> None:
        self.enabled = enabled
        self.credentials_path = (credentials_path or "").strip()
        self.credentials_json = (credentials_json or "").strip()
        self._app: Any | None = None
        self._messaging: Any | None = None
        self._init_error: str | None = None
        if self.enabled:
            self._try_init()

    def _try_init(self) -> None:
        try:
            import firebase_admin
            from firebase_admin import credentials, messaging

            if self.credentials_json:
                info = json.loads(self.credentials_json)
                cred = credentials.Certificate(info)
            elif self.credentials_path and Path(self.credentials_path).is_file():
                cred = credentials.Certificate(self.credentials_path)
            else:
                self._init_error = "Firebase credentials path or JSON not configured."
                return

            try:
                self._app = firebase_admin.get_app("saathi-fcm")
            except ValueError:
                self._app = firebase_admin.initialize_app(cred, name="saathi-fcm")
            self._messaging = messaging
            self._init_error = None
        except Exception as exc:
            self._init_error = str(exc)[:200]
            logger.warning("Firebase Admin SDK not initialized: %s", self._init_error)

    @property
    def is_configured(self) -> bool:
        return bool(self.enabled and self._app is not None and self._messaging is not None)

    def status_summary(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "configured": self.is_configured,
            "status": "ready" if self.is_configured else ("disabled" if not self.enabled else "unconfigured"),
            "error": self._init_error,
            "costTier": "free (Firebase Spark plan)",
        }

    def send_web_push(
        self,
        *,
        token: str,
        title: str,
        body: str,
        click_url: str,
        notification_id: str,
        exercise_id: str | None = None,
    ) -> tuple[str, str | None, str | None, bool]:
        """Send one FCM web push message.

        Returns ``(status, provider_message_id, error, invalid_token)``.
        Status is ``provider_accepted`` (NOT ``device_acknowledged``) or ``failed``.
        """
        if not self.is_configured:
            return "queued", None, "FCM not configured on backend", False

        try:
            messaging = self._messaging
            message = messaging.Message(
                token=token,
                notification=messaging.Notification(title=title, body=body),
                data={
                    "notificationId": str(notification_id),
                    "exerciseId": str(exercise_id or ""),
                    "url": str(click_url),
                    "simulation": "true",
                },
                webpush=messaging.WebpushConfig(
                    notification=messaging.WebpushNotification(
                        title=title,
                        body=body,
                        icon="/icon.svg",
                        require_interaction=True,
                        tag=f"saathi-sim-{exercise_id or 'test'}",
                    ),
                    fcm_options=messaging.WebpushFCMOptions(link=click_url),
                ),
            )
            msg_id = messaging.send(message, app=self._app)
            return "provider_accepted", str(msg_id), None, False
        except Exception as exc:
            err_text = str(exc)[:240]
            invalid = (
                "UNREGISTERED" in err_text.upper()
                or "NOT_FOUND" in err_text.upper()
                or "INVALID_ARGUMENT" in err_text.upper()
                or "SENDER_ID_MISMATCH" in err_text.upper()
            )
            return "failed", None, err_text, invalid
