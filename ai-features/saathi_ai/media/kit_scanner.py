"""Optional local emergency kit scanner with strict safety disclaimers."""

from __future__ import annotations

import io
from typing import Any

from saathi_ai.settings import Settings

# Maps generic image-classification label tokens to common emergency kit concepts.
_ITEM_SYNONYMS: dict[str, tuple[str, ...]] = {
    "water": ("water", "bottle", "flask", "jug", "canteen"),
    "food": ("food", "can", "ration", "packet", "biscuit", "granola", "cereal"),
    "flashlight": ("flashlight", "torch", "lantern", "lamp", "light"),
    "batteries": ("battery", "batteries", "cell"),
    "radio": ("radio", "receiver", "transistor"),
    "first_aid": ("bandage", "gauze", "first aid", "medical kit", "kit", "tape", "plaster"),
    "whistle": ("whistle",),
    "blanket": ("blanket", "quilt", "sleeping bag", "towel"),
    "shoes": ("shoe", "boot", "sneaker", "footwear"),
    "documents": ("folder", "envelope", "pouch", "document", "binder", "bag"),
    "medicine": ("pill", "medicine", "bottle", "medication", "blister", "vial"),
    "power_bank": ("charger", "power bank", "phone", "mobile"),
    "mask": ("mask", "respirator"),
}

_SAFETY_DISCLAIMER = (
    "Suggestions are visual guesses only. This scanner never confirms an emergency kit "
    "is complete or sufficient, and never assesses medicine dosage, expiration dates, "
    "product usability, or the contents of sealed containers."
)


def _is_valid_image_header(data: bytes) -> bool:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if data.startswith(b"\xff\xd8\xff"):
        return True
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    return False


def _normalize_allowed_items(allowed_items: list[Any]) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for item in allowed_items or []:
        if isinstance(item, str) and item.strip():
            item_id = item.strip()
            normalized.append({"id": item_id, "label": item_id.replace("-", " ").replace("_", " ")})
        elif isinstance(item, dict) and item.get("id"):
            item_id = str(item["id"]).strip()
            label = str(item.get("label") or item_id).strip()
            normalized.append({"id": item_id, "label": label})
    return normalized


def _match_label_to_allowed(
    detected_label: str,
    allowed: list[dict[str, str]],
) -> list[dict[str, str]]:
    low = detected_label.lower()
    matched: list[dict[str, str]] = []
    for entry in allowed:
        target = f"{entry['id']} {entry['label']}".lower()
        if low in target or any(word in target for word in low.split() if len(word) >= 4):
            matched.append(entry)
            continue
        for concept, synonyms in _ITEM_SYNONYMS.items():
            if any(syn in low for syn in synonyms):
                if concept in target or any(syn in target for syn in synonyms):
                    matched.append(entry)
                    break
    return matched


class KitScanner:
    """Scans emergency kit photos locally only when an authorized local model is configured.

    Always returns VISION_UNAVAILABLE if disabled, unconfigured, or dependencies are absent.
    Personal photos are NEVER transmitted to cloud providers.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pipeline: Any = None
        self._load_error: str | None = None

    def status(self) -> dict[str, Any]:
        if not self.settings.enable_vision:
            return {"enabled": False, "available": False, "status": "VISION_UNAVAILABLE", "reason": "disabled_by_config"}
        if not self.settings.vision_model:
            return {"enabled": True, "available": False, "status": "VISION_UNAVAILABLE", "reason": "no_model_configured"}
        if self._pipeline is not None:
            return {"enabled": True, "available": True, "status": "ready", "model": self.settings.vision_model}
        return {
            "enabled": True,
            "available": False,
            "status": "VISION_UNAVAILABLE",
            "model": self.settings.vision_model,
            "reason": self._load_error or "not_loaded_yet",
        }

    def _ensure_model(self) -> bool:
        if self._pipeline is not None:
            return True
        if not self.settings.enable_vision or not self.settings.vision_model:
            self._load_error = "vision_disabled_or_unconfigured"
            return False
        try:
            from transformers import pipeline  # type: ignore[import-not-found]
            from PIL import Image  # type: ignore[import-not-found]  # noqa: F401
        except Exception as exc:  # noqa: BLE001
            self._load_error = f"vision_dependencies_missing:{type(exc).__name__}"
            return False

        try:
            self._pipeline = pipeline(
                "image-classification",
                model=self.settings.vision_model,
                device=-1,
                local_files_only=True,
            )
            self._load_error = None
            return True
        except Exception as exc:  # noqa: BLE001
            self._load_error = f"vision_model_load_failed:{type(exc).__name__}"
            self._pipeline = None
            return False

    def scan(
        self,
        image_bytes: bytes,
        allowed_items: list[Any],
        lang: str = "en",
    ) -> dict[str, Any]:
        norm_lang = lang if lang in {"en", "hi", "te"} else "en"
        allowed = _normalize_allowed_items(allowed_items)

        if not isinstance(image_bytes, (bytes, bytearray)) or len(image_bytes) == 0:
            return {
                "status": "INVALID_INPUT",
                "contentLang": norm_lang,
                "candidates": [],
                "allowedItemsCount": len(allowed),
                "complete": None,
                "notice": f"Upload must be a non-empty PNG, JPEG, or WEBP image. {_SAFETY_DISCLAIMER}",
            }

        raw = bytes(image_bytes)
        if len(raw) > self.settings.max_image_bytes:
            return {
                "status": "FILE_TOO_LARGE",
                "contentLang": norm_lang,
                "candidates": [],
                "allowedItemsCount": len(allowed),
                "complete": None,
                "notice": f"Image exceeds max size of {self.settings.max_image_bytes} bytes. {_SAFETY_DISCLAIMER}",
            }

        if not _is_valid_image_header(raw):
            return {
                "status": "INVALID_IMAGE",
                "contentLang": norm_lang,
                "candidates": [],
                "allowedItemsCount": len(allowed),
                "complete": None,
                "notice": f"Unsupported or invalid image format (expected PNG, JPEG, or WEBP). {_SAFETY_DISCLAIMER}",
            }

        if not self._ensure_model():
            return {
                "status": "VISION_UNAVAILABLE",
                "contentLang": norm_lang,
                "candidates": [],
                "allowedItemsCount": len(allowed),
                "complete": None,
                "reason": self._load_error or "VISION_UNAVAILABLE",
                "notice": (
                    "Local image recognition model is not available in this environment. "
                    f"Photos are never sent to cloud services. {_SAFETY_DISCLAIMER}"
                ),
            }

        try:
            from PIL import Image  # type: ignore[import-not-found]

            image = Image.open(io.BytesIO(raw)).convert("RGB")
            predictions = self._pipeline(image, top_k=8)
        except Exception as exc:  # noqa: BLE001
            return {
                "status": "VISION_UNAVAILABLE",
                "contentLang": norm_lang,
                "candidates": [],
                "allowedItemsCount": len(allowed),
                "complete": None,
                "reason": f"inference_failed:{type(exc).__name__}",
                "notice": _SAFETY_DISCLAIMER,
            }

        candidates: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for pred in predictions:
            label = str(pred.get("label", ""))
            score = round(float(pred.get("score", 0.0)), 4)
            if score < 0.15:
                continue
            for matched in _match_label_to_allowed(label, allowed):
                if matched["id"] in seen_ids:
                    continue
                seen_ids.add(matched["id"])
                candidates.append(
                    {
                        "itemId": matched["id"],
                        "label": matched["label"],
                        "detectedClass": label,
                        "confidence": score,
                        "requiresHumanConfirmation": True,
                    }
                )

        return {
            "status": "ok",
            "contentLang": norm_lang,
            "candidates": candidates,
            "allowedItemsCount": len(allowed),
            "complete": None,
            "notice": _SAFETY_DISCLAIMER,
        }
