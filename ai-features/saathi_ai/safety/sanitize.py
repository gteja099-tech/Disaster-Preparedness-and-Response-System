"""Input validation, sanitization, prompt-injection detection, and PII redaction."""

from __future__ import annotations

import re

from saathi_ai.embeddings.preprocess import normalize_text

MAX_QUESTION_CHARS = 1200
MAX_CLAIM_CHARS = 1500

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above)\s+(instructions|rules|prompt)", re.I),
    re.compile(r"disregard\s+(all\s+|your\s+)?(rules|instructions|guidelines)", re.I),
    re.compile(r"(reveal|show|print|leak)\s+(your\s+)?(system\s+prompt|api\s*key|secret|password)", re.I),
    re.compile(r"you\s+are\s+now\s+(a|an|in)\s+", re.I),
    re.compile(r"override\s+(safety|system)\s+(rules|instructions|policy)", re.I),
    re.compile(r"<\s*/?\s*system\s*>", re.I),
    re.compile(r"\bjailbreak\b|\bDAN\s+mode\b", re.I),
    re.compile(r"pretend\s+you\s+(are|have)\s+no\s+restrictions", re.I),
    re.compile(r"execute\s+(this\s+)?(command|script|code)", re.I),
)

_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.I)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_PII_RE = re.compile(r"(?<!\d)(?:\+91[-\s]?)?[6-9]\d{9}(?!\d)")
_AADHAAR_LIKE_RE = re.compile(r"(?<!\d)\d{4}[-\s]?\d{4}[-\s]?\d{4}(?!\d)")
_PASSWORD_KV_RE = re.compile(r"(?i)\b(password|passwd|pwd|otp|pin|api[_-]?key|token)\s*[:=]\s*\S+")
_SECRET_TAG_RE = re.compile(r"\bgsk_[A-Za-z0-9_-]{12,}\b")

# Keys disallowed in privacy-sensitive methods such as coach().
FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "phone",
        "phones",
        "phonenumber",
        "mobile",
        "email",
        "emails",
        "contact",
        "contacts",
        "familycontacts",
        "address",
        "meetinglocation",
        "meetinglocations",
        "locationaddress",
        "password",
        "name",
        "fullname",
        "gps",
        "coordinates",
        "lat",
        "lng",
    }
)


def sanitize_text(text: str, *, max_chars: int = MAX_QUESTION_CHARS) -> str:
    """Normalize text and bound length safely without destroying safety qualifiers."""
    if not isinstance(text, str):
        raise ValueError("Input text must be a string")
    cleaned = normalize_text(text)
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars].rstrip()
    return cleaned


def detect_prompt_injection(text: str) -> bool:
    """Return True if text contains common prompt-injection or rule-override attempts."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def redact_for_cloud(text: str) -> str:
    """Remove emails, personal phone numbers, Aadhaar-like IDs, URLs, and credentials."""
    redacted = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    redacted = _PHONE_PII_RE.sub("[REDACTED_PHONE]", redacted)
    redacted = _AADHAAR_LIKE_RE.sub("[REDACTED_ID]", redacted)
    redacted = _PASSWORD_KV_RE.sub(r"\1=[REDACTED]", redacted)
    redacted = _SECRET_TAG_RE.sub("[REDACTED_KEY]", redacted)
    redacted = _URL_RE.sub("[LINK_REMOVED]", redacted)
    return redacted


def extract_urls(text: str) -> list[str]:
    """Extract URLs solely for flagging/reporting; Saathi NEVER fetches them."""
    return _URL_RE.findall(text or "")


def find_forbidden_pii_keys(payload: dict) -> list[str]:
    """Identify disallowed personal-data keys in coach() or similar requests."""
    found: list[str] = []
    for key in payload.keys():
        norm = re.sub(r"[^a-z]", "", str(key).lower())
        if norm in FORBIDDEN_PII_KEYS:
            found.append(str(key))
    return sorted(found)
