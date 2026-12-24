"""Local emergency document simplifier (PDF extraction + optional local OCR)."""

from __future__ import annotations

import io
import re
from typing import Any

from saathi_ai.embeddings.preprocess import normalize_text
from saathi_ai.safety.sanitize import detect_prompt_injection
from saathi_ai.settings import Settings

_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b",
    re.I,
)
_QUANTITY_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:liters?|litres?|l|ml|kg|g|days?|hours?|hrs?|minutes?|mins?|"
    r"feet|ft|meters?|metres?|m|km|people|persons|members|bottles?|packs?|%)?\b",
    re.I,
)
_WARNING_RE = re.compile(
    r"\b(warning|caution|alert|evacuate|do not|don't|never|avoid|danger|mandatory|prohibited|"
    r"emergency|urgent|closed|unsafe|shelter|relief)\b",
    re.I,
)
_LOCATION_HINT_RE = re.compile(
    r"\b(?:district|mandal|ward|sector|road|street|village|shelter|school|hospital|zone|area|block)\s+"
    r"[A-Z][A-Za-z0-9-]*(?:\s+[A-Z][A-Za-z0-9-]*){0,2}",
)
_ACTION_RE = re.compile(
    r"\b(keep|carry|move|stay|call|dial|bring|avoid|switch off|turn off|boil|store|report|leave|follow|do not)\b",
    re.I,
)


def _extract_key_lines(text: str) -> dict[str, list[str]]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    warnings: list[str] = []
    instructions: list[str] = []
    for sent in sentences:
        if _WARNING_RE.search(sent):
            warnings.append(sent[:300])
        elif _ACTION_RE.search(sent):
            instructions.append(sent[:300])

    dates = list(dict.fromkeys(_DATE_RE.findall(text)))[:10]
    raw_quants = [q.strip() for q in _QUANTITY_RE.findall(text) if any(ch.isalpha() or ch == "%" for ch in q)]
    quantities = list(dict.fromkeys(raw_quants))[:12]
    locations = list(dict.fromkeys(loc.strip() for loc in _LOCATION_HINT_RE.findall(text)))[:10]

    return {
        "dates": dates,
        "quantities": quantities,
        "locations": locations,
        "warnings": list(dict.fromkeys(warnings))[:8],
        "instructions": list(dict.fromkeys(instructions))[:8],
    }


def _try_ocr_page(pdf_bytes: bytes, page_number: int) -> tuple[str | None, str | None]:
    """Run optional local OCR for a single scanned PDF page (1-indexed)."""
    try:
        import pytesseract  # type: ignore[import-not-found]
        from pdf2image import convert_from_bytes  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        return None, f"ocr_unavailable:{type(exc).__name__}"

    try:
        images = convert_from_bytes(pdf_bytes, first_page=page_number, last_page=page_number)
        if not images:
            return None, "ocr_empty_render"
        extracted = pytesseract.image_to_string(images[0])
        return normalize_text(extracted), None
    except Exception as exc:  # noqa: BLE001
        return None, f"ocr_failed:{type(exc).__name__}"


def ocr_capability_status(enable_ocr: bool) -> dict[str, Any]:
    if not enable_ocr:
        return {"enabled": False, "available": False, "status": "disabled_by_config"}
    try:
        import pytesseract  # type: ignore[import-not-found]  # noqa: F401
        from pdf2image import convert_from_bytes  # type: ignore[import-not-found]  # noqa: F401

        return {"enabled": True, "available": True, "status": "ready"}
    except Exception as exc:  # noqa: BLE001
        return {"enabled": True, "available": False, "status": f"unavailable:{type(exc).__name__}"}


class PdfSimplifier:
    """Safely extracts and simplifies user-uploaded emergency PDFs purely locally.

    Never adds uploaded documents to the official FAISS index, never transmits
    documents to the cloud, and never executes embedded instructions.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def simplify(self, pdf_bytes: bytes, lang: str = "en") -> dict[str, Any]:
        norm_lang = lang if lang in {"en", "hi", "te"} else "en"
        if not isinstance(pdf_bytes, (bytes, bytearray)) or len(pdf_bytes) == 0:
            return {
                "status": "INVALID_INPUT",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": ["EMPTY_OR_INVALID_BYTES"],
                "notice": "Upload must be a non-empty PDF file.",
            }

        raw = bytes(pdf_bytes)
        if len(raw) > self.settings.max_pdf_bytes:
            return {
                "status": "FILE_TOO_LARGE",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": ["MAX_SIZE_EXCEEDED"],
                "notice": (
                    f"PDF exceeds maximum allowed size of {self.settings.max_pdf_bytes} bytes "
                    "(8 MiB limit)."
                ),
            }

        if not raw.lstrip()[:5].startswith(b"%PDF-"):
            return {
                "status": "INVALID_PDF",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": ["INVALID_PDF_HEADER"],
                "notice": "File does not appear to be a valid PDF document.",
            }

        try:
            from pypdf import PdfReader  # type: ignore[import-not-found]
        except Exception as exc:  # noqa: BLE001
            return {
                "status": "PDF_LIBRARY_UNAVAILABLE",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": [f"PYPDF_MISSING:{type(exc).__name__}"],
                "notice": "Local PDF extraction library (pypdf) is not installed.",
            }

        try:
            reader = PdfReader(io.BytesIO(raw))
        except Exception as exc:  # noqa: BLE001
            return {
                "status": "INVALID_PDF",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": [f"PDF_PARSE_ERROR:{type(exc).__name__}"],
                "notice": "Could not read the uploaded PDF file. It may be corrupted or encrypted.",
            }

        if getattr(reader, "is_encrypted", False):
            return {
                "status": "ENCRYPTED_PDF",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": ["PDF_ENCRYPTED"],
                "notice": "Password-protected PDFs cannot be processed automatically.",
            }

        page_count = len(reader.pages)
        if page_count == 0:
            return {
                "status": "EMPTY_PDF",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": ["NO_PAGES"],
                "notice": "The uploaded PDF contains no pages.",
            }

        if page_count > self.settings.max_pdf_pages:
            return {
                "status": "TOO_MANY_PAGES",
                "contentLang": norm_lang,
                "summary": "",
                "pages": [],
                "flags": ["MAX_PAGES_EXCEEDED"],
                "notice": (
                    f"PDF has {page_count} pages, exceeding the limit of "
                    f"{self.settings.max_pdf_pages} pages."
                ),
            }

        page_outputs: list[dict[str, Any]] = []
        global_flags: list[str] = []
        summary_lines: list[str] = []
        all_dates: list[str] = []
        all_quantities: list[str] = []
        all_locations: list[str] = []
        all_warnings: list[str] = []
        all_instructions: list[str] = []

        for idx, page in enumerate(reader.pages, start=1):
            try:
                raw_text = page.extract_text() or ""
            except Exception:  # noqa: BLE001
                raw_text = ""

            text = normalize_text(raw_text)
            extraction_method = "text"
            page_flags: list[str] = []

            if len(text) < 25 and self.settings.enable_ocr:
                ocr_text, ocr_err = _try_ocr_page(raw, idx)
                if ocr_text:
                    text = ocr_text
                    extraction_method = "ocr"
                elif ocr_err:
                    page_flags.append(ocr_err)

            if len(text) < 25:
                page_flags.append("UNCLEAR_OR_LOW_TEXT_PAGE")
                if "UNCLEAR_CONTENT" not in global_flags:
                    global_flags.append("UNCLEAR_CONTENT")

            if detect_prompt_injection(text):
                page_flags.append("UNTRUSTED_INSTRUCTIONS_IGNORED")
                if "INJECTION_TEXT_FLAGGED" not in global_flags:
                    global_flags.append("INJECTION_TEXT_FLAGGED")

            extracted = _extract_key_lines(text)
            for item in extracted["dates"]:
                all_dates.append(f"{item} (p.{idx})")
            for item in extracted["quantities"]:
                all_quantities.append(f"{item} (p.{idx})")
            for item in extracted["locations"]:
                all_locations.append(f"{item} (p.{idx})")
            for item in extracted["warnings"]:
                all_warnings.append(f"[p.{idx}] {item}")
            for item in extracted["instructions"]:
                all_instructions.append(f"[p.{idx}] {item}")

            if extracted["warnings"]:
                summary_lines.append(f"Page {idx} warning: {extracted['warnings'][0]}")
            elif extracted["instructions"]:
                summary_lines.append(f"Page {idx} action: {extracted['instructions'][0]}")
            elif text:
                snippet = text[:220] + ("..." if len(text) > 220 else "")
                summary_lines.append(f"Page {idx}: {snippet}")

            page_outputs.append(
                {
                    "page": idx,
                    "method": extraction_method,
                    "charCount": len(text),
                    "unclear": len(text) < 25,
                    "flags": page_flags,
                    "dates": extracted["dates"],
                    "quantities": extracted["quantities"],
                    "locations": extracted["locations"],
                    "warnings": extracted["warnings"],
                    "instructions": extracted["instructions"],
                    "excerpt": text[:600],
                }
            )

        summary = "\n".join(summary_lines[:10]) if summary_lines else (
            "No readable text could be extracted. Verify the original document directly."
        )

        notice = (
            "Processed strictly locally; not added to the official Saathi knowledge base "
            "and never sent to cloud services. Verify critical dates, quantities, and official "
            "orders directly against the original document."
        )
        if norm_lang != "en":
            notice = (
                f"{notice} Original document wording and page citations are preserved; "
                "automated translation is intentionally omitted to avoid altering meaning."
            )

        return {
            "status": "ok",
            "contentLang": "en" if norm_lang != "en" else norm_lang,
            "requestedLang": norm_lang,
            "pageCount": page_count,
            "summary": summary,
            "dates": all_dates[:20],
            "quantities": all_quantities[:25],
            "locations": all_locations[:20],
            "warnings": all_warnings[:15],
            "instructions": all_instructions[:15],
            "pages": page_outputs,
            "flags": global_flags,
            "indexedToOfficialDb": False,
            "notice": notice,
        }
