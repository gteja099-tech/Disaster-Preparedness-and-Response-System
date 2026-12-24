"""Unicode normalization and safety-preserving text preprocessing."""

from __future__ import annotations

import re
import unicodedata

PREPROCESSING_VERSION = "1.0.0"

# Remove zero-width joiners/BOM/control chars while preserving printable Indic scripts.
_CONTROL_CHARS_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

# Keep negation terms intact and never strip punctuation that separates numbers/warnings.
NEGATION_MARKERS: tuple[str, ...] = (
    "do not",
    "don't",
    "never",
    "cannot",
    "no ",
    "not ",
    "avoid",
    "नहीं",
    "न ",
    "मत",
    "వద్దు",
    "కాదు",
    "చేయకండి",
)


def normalize_text(text: str) -> str:
    """Normalize text with Unicode NFC while preserving negations, numbers, dates, and warnings."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFC", str(text))
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def normalize_for_embedding(text: str, heading: str | None = None) -> str:
    """Prepare chunk text for semantic embedding without dropping qualifiers or negations."""
    body = normalize_text(text)
    if heading:
        head = normalize_text(heading)
        if head and head.lower() not in body.lower():
            return f"{head}: {body}"
    return body


def has_negation(text: str) -> bool:
    """Detect whether a safety instruction contains a negation or prohibition."""
    low = normalize_text(text).lower()
    return any(marker in low for marker in NEGATION_MARKERS)


def tokenize_multilingual(text: str) -> list[str]:
    """Tokenize English, Hindi (Devanagari), Telugu, and numeric quantities safely.

    Preserves negation words and numeric tokens (e.g., '2', '30/30', '112', '1077').
    """
    normalized = normalize_text(text).lower()
    # Match ASCII words/numbers (including hyphenated/slashed quantities) or Indic script runs.
    raw_tokens = re.findall(
        r"\d+[/-]\d+|\d+|[\u0900-\u097f]+|[\u0c00-\u0c7f]+|[a-z]+(?:'[a-z]+)?",
        normalized,
    )
    return [tok for tok in raw_tokens if len(tok) > 1 or tok.isdigit()]
