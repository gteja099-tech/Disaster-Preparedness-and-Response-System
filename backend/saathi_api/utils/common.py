"""Shared utility helpers for UTC timestamps and PII redaction."""

from __future__ import annotations

from datetime import datetime, timezone
import re


_EMAIL_TEXT_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_TEXT_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_AADHAAR_TEXT_RE = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    """Return ISO-8601 UTC string ending with 'Z'."""
    target = dt or utc_now()
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    else:
        target = target.astimezone(timezone.utc)
    return target.isoformat().replace("+00:00", "Z")


def redact_pii(text: str) -> str:
    """Remove unnecessary personal identifiers (emails, phone numbers, 12-digit IDs) before AI inference."""
    if not text:
        return text
    cleaned = _EMAIL_TEXT_RE.sub("[REDACTED_EMAIL]", text)
    cleaned = _PHONE_TEXT_RE.sub("[REDACTED_PHONE]", cleaned)
    cleaned = _AADHAAR_TEXT_RE.sub("[REDACTED_ID]", cleaned)
    return cleaned
