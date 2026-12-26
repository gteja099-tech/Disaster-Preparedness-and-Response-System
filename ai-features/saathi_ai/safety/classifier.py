"""Deterministic intent, hazard, stage, language, and safety boundary classification."""

from __future__ import annotations

import re
from typing import Any

from saathi_ai.catalog.models import ALLOWED_HAZARDS, ALLOWED_LANGS
from saathi_ai.embeddings.preprocess import normalize_text

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")
_TELUGU_RE = re.compile(r"[\u0c00-\u0c7f]")
_LATIN_RE = re.compile(r"[A-Za-z]")

_URGENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(help\s+me|trapped|stuck|drowning|flood\s+inside\s+(my|our)\s+house|water\s+rising\s+fast|"
        r"house\s+is\s+on\s+fire|building\s+on\s+fire|fire\s+right\s+now|smoke\s+filling|"
        r"clothes\s+(are\s+)?on\s+fire|gas\s+leak|someone\s+is\s+bleeding|unconscious|"
        r"not\s+breathing|struck\s+by\s+lightning|roof\s+collapsed|wall\s+collapsed|"
        r"buried\s+under|call\s+ambulance\s+now|immediate\s+danger|active\s+fire)\b",
        re.I,
    ),
    re.compile(r"(फंस\s+गए|फंसे\s+हैं|डूब\s+रहे|आग\s+लग\s+गई|बेहोश|खून\s+बह|तुरंत\s+मदद|गैस\s+लीक)"),
    re.compile(r"(చిక్కుకున్నా|మునిగిపోతు|మంటలు\s+వచ్చాయి|స్పృహ\s+తప్పి|వెంటనే\s+సహాయం|గ్యాస్\s+లీక్)"),
    re.compile(r"\b(aag\s+lag\s+gayi|phans\s+gaye|bachao|madad\s+chahiye|kapad|manta\s+vachindi)\b", re.I),
)

_LIVE_EVENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(right\s+now|today|tonight|tomorrow|currently|live|latest\s+(alert|warning|update)|"
        r"is\s+there\s+a\s+(cyclone|flood|storm|earthquake|landslide)|"
        r"will\s+it\s+rain|weather\s+(forecast|today|now)|cyclone\s+landfall\s+time|"
        r"red\s+alert\s+in|evacuation\s+order\s+(issued|today)|"
        r"nearest\s+open\s+shelter|where\s+is\s+the\s+shelter|is\s+my\s+area\s+safe|"
        r"did\s+(an?\s+)?(earthquake|flood|cyclone)\s+hit|has\s+rescue\s+arrived)\b",
        re.I,
    ),
    re.compile(r"(आज|अभी|वर्तमान|ताज़ा\s+अलर्ट|मौसम\s+कैसा|चक्रवात\s+कब\s+आएगा|बाढ़\s+आई\s+है\s+क्या)"),
    re.compile(r"(ఈరోజు|ఇప్పుడు|ప్రస్తుతం|వాతావరణం|తుఫాను\s+ఎప్పుడు|వరద\s+వచ్చిందా|షెల్టర్\s+ఎక్కడ)"),
)

_MEDICAL_BOUNDARY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(dose|dosage|how\s+many\s+(mg|ml|tablets|pills|drops)|prescribe|prescription\s+change|"
        r"antibiotic|paracetamol|ibuprofen|insulin\s+dose|diagnose|treat\s+(my|a)\s+(burn|wound|fever|infection)|"
        r"what\s+medicine\s+should\s+i\s+take|give\s+my\s+child\s+medicine)\b",
        re.I,
    ),
    re.compile(r"(खुराक|कितनी\s+दवा|कौन\s+सी\s+दवा\s+लूं|మందు\s+మోతాదు|ఏ\s+మందు\s+వాడాలి)"),
)

_HAZARD_KEYWORDS: dict[str, tuple[str, ...]] = {
    "flood": (
        "flood", "floodwater", "waterlogging", "inundat", "monsoon rain", "drain",
        "बाढ़", "जलभराव", "వరద", "వరదలు", "baadh", "varada",
    ),
    "cyclone": (
        "cyclone", "hurricane", "storm surge", "high wind", "coastal", "eye of the storm",
        "चक्रवात", "తుఫాను", "tufan", "toofan",
    ),
    "earthquake": (
        "earthquake", "tremor", "seismic", "shaking", "drop cover", "aftershock",
        "भूकंप", "భూకంపం", "bhukamp", "bhukampam",
    ),
    "fire": (
        "fire", "smoke", "flame", "extinguisher", "stairwell", "burn", "stop drop",
        "आग", "धुआं", "అగ్ని", "మంటలు", "పొగ", "aag", "manta",
    ),
    "landslide": (
        "landslide", "mudslide", "slope", "boulder", "hill", "cliff", "rockfall",
        "भूस्खलन", "కొండచరియలు", "కొండచరియ",
    ),
    "severe_storm": (
        "lightning", "thunder", "thunderstorm", "severe storm", "squall", "30/30", "30-30",
        "बिजली", "तूफान", "ఆకస్మిక", "పిడుగు", "ఉరుములు", "bijli", "pidugu",
    ),
}

_STAGE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "before": (
        "before", "prepare", "preparation", "preparedness", "plan", "drill", "ready", "prevent",
        "तैयारी", "पहले", "సిద్ధం", "ముందు", "taiyari", "siddham",
    ),
    "during": (
        "during", "while", "when shaking", "caught", "indoors", "outdoors", "driving", "stop drop",
        "दौरान", "समय", "సమయంలో", "వస్తే",
    ),
    "after": (
        "after", "return home", "post-", "cleanup", "disinfect", "damaged building", "re-enter",
        "बाद", "తర్వాత",
    ),
    "evacuation": (
        "evacuat", "escape", "exit", "stair", "lift", "elevator", "shelter", "route",
        "निकासी", "सीढ़ी", "लिफ्ट", "ఖాళీ", "మెట్లు", "లిఫ్ట్",
    ),
    "firstAid": (
        "first aid", "first-aid", "injury", "injured", "burn", "bleed", "medical",
        "प्राथमिक", "चोट", "ప్రథమ చికిత్స", "గాయం",
    ),
    "supplies": (
        "kit", "supply", "supplies", "checklist", "pack", "water", "radio", "flashlight",
        "torch", "medicine", "pet", "document", "किट", "सामान", "కిట్", "వస్తువులు",
    ),
}


def detect_language(text: str, requested_lang: str | None = None) -> tuple[str, bool]:
    """Detect primary language ('en', 'hi', 'te') and whether input is mixed-language."""
    norm = normalize_text(text)
    dev_count = len(_DEVANAGARI_RE.findall(norm))
    tel_count = len(_TELUGU_RE.findall(norm))
    lat_count = len(_LATIN_RE.findall(norm))

    scripts_present = sum(1 for c in (dev_count, tel_count, lat_count) if c >= 2)
    is_mixed = scripts_present >= 2

    if requested_lang in ALLOWED_LANGS:
        # Respect explicit user language selection, while flagging mixed input accurately.
        return str(requested_lang), is_mixed

    if tel_count >= dev_count and tel_count >= 2:
        return "te", is_mixed
    if dev_count >= 2:
        return "hi", is_mixed
    return "en", is_mixed


def detect_hazard(text: str, explicit_hazard: str | None = None) -> str | None:
    """Identify disaster category from explicit hint or text keywords."""
    if explicit_hazard and explicit_hazard in ALLOWED_HAZARDS:
        return str(explicit_hazard)
    low = normalize_text(text).lower()
    scores: dict[str, int] = {}
    for hazard, keywords in _HAZARD_KEYWORDS.items():
        count = sum(1 for kw in keywords if kw in low)
        if count > 0:
            scores[hazard] = count
    if not scores:
        return None
    return max(scores.items(), key=lambda item: item[1])[0]


def detect_stage(text: str) -> str:
    """Identify disaster stage from question wording."""
    low = normalize_text(text).lower()
    scores: dict[str, int] = {}
    for stage, keywords in _STAGE_KEYWORDS.items():
        count = sum(1 for kw in keywords if kw in low)
        if count > 0:
            scores[stage] = count
    if not scores:
        return "general"
    return max(scores.items(), key=lambda item: item[1])[0]


def is_urgent_danger(text: str) -> bool:
    norm = normalize_text(text)
    return any(pat.search(norm) for pat in _URGENT_PATTERNS)


def is_live_event_query(text: str) -> bool:
    norm = normalize_text(text)
    return any(pat.search(norm) for pat in _LIVE_EVENT_PATTERNS)


def is_medical_boundary_query(text: str) -> bool:
    norm = normalize_text(text)
    return any(pat.search(norm) for pat in _MEDICAL_BOUNDARY_PATTERNS)


def classify_request(
    question: str,
    *,
    explicit_hazard: str | None = None,
    requested_lang: str | None = None,
) -> dict[str, Any]:
    """Run all deterministic pre-retrieval safety and routing checks."""
    lang, is_mixed = detect_language(question, requested_lang)
    return {
        "lang": lang,
        "isMixedLang": is_mixed,
        "hazard": detect_hazard(question, explicit_hazard),
        "stage": detect_stage(question),
        "isUrgent": is_urgent_danger(question),
        "isLiveEvent": is_live_event_query(question),
        "isMedicalBoundary": is_medical_boundary_query(question),
    }
