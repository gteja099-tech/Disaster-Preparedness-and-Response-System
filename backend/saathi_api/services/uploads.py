"""Upload validation and sanitization for PDF documents and kit images."""

from __future__ import annotations

import io
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from saathi_api.exceptions import ApiError

_ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG"}


def validate_and_extract_pdf(
    pdf_bytes: bytes,
    filename: str | None,
    content_type: str | None,
    max_bytes: int,
    max_pages: int,
    max_chars: int,
) -> tuple[int, str]:
    """Validate PDF magic bytes, size, page count, and extracted character limit."""
    if not pdf_bytes:
        raise ApiError(400, "EMPTY_FILE", "Uploaded PDF file is empty.")

    if len(pdf_bytes) > max_bytes:
        raise ApiError(
            413,
            "FILE_TOO_LARGE",
            f"PDF exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MiB.",
        )

    if filename and not filename.lower().endswith(".pdf"):
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Only .pdf files are supported.")

    if content_type and content_type.lower() not in {"application/pdf", "application/x-pdf", "application/octet-stream"}:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Unsupported content type; expected application/pdf.")

    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "File signature is not a valid PDF.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        page_count = len(reader.pages)
    except (PdfReadError, Exception) as exc:
        raise ApiError(422, "UNREADABLE_CONTENT", "Could not parse PDF document.") from exc

    if page_count == 0:
        raise ApiError(422, "UNREADABLE_CONTENT", "PDF contains no readable pages.")

    if page_count > max_pages:
        raise ApiError(
            422,
            "TOO_MANY_PAGES",
            f"PDF has {page_count} pages; maximum allowed is {max_pages}.",
        )

    extracted_parts: list[str] = []
    total_chars = 0
    for page in reader.pages:
        text = page.extract_text() or ""
        total_chars += len(text)
        if total_chars > max_chars:
            raise ApiError(
                422,
                "CONTENT_TOO_LONG",
                f"Extracted PDF text exceeds maximum limit of {max_chars} characters.",
            )
        extracted_parts.append(text)

    combined = "\n".join(extracted_parts).strip()
    if not combined:
        raise ApiError(422, "UNREADABLE_CONTENT", "PDF contains no extractable text.")

    return page_count, combined


def validate_and_strip_image(
    image_bytes: bytes,
    content_type: str | None,
    max_bytes: int,
    min_dim: int = 32,
    max_dim: int = 8192,
) -> tuple[bytes, str, tuple[int, int]]:
    """Validate JPEG/PNG image and strip EXIF/metadata by re-encoding."""
    if not image_bytes:
        raise ApiError(400, "EMPTY_FILE", "Uploaded image file is empty.")

    if len(image_bytes) > max_bytes:
        raise ApiError(
            413,
            "FILE_TOO_LARGE",
            f"Image exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MiB.",
        )

    if content_type and content_type.lower() not in {"image/jpeg", "image/jpg", "image/png", "application/octet-stream"}:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Only JPEG and PNG images are supported.")

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in _ALLOWED_IMAGE_FORMATS:
                raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Image must be JPEG or PNG.")
            width, height = img.size
            if width < min_dim or height < min_dim or width > max_dim or height > max_dim:
                raise ApiError(
                    422,
                    "INVALID_IMAGE_DIMENSIONS",
                    f"Image dimensions must be between {min_dim}x{min_dim} and {max_dim}x{max_dim}.",
                )

            # Re-encode pixel data only so all EXIF, GPS, and comment metadata are stripped
            clean = Image.new(img.mode if img.mode in ("RGB", "RGBA", "L") else "RGB", img.size)
            clean.paste(img)
            out = io.BytesIO()
            save_fmt = "PNG" if fmt == "PNG" else "JPEG"
            if save_fmt == "JPEG" and clean.mode == "RGBA":
                clean = clean.convert("RGB")
            clean.save(out, format=save_fmt)
            return out.getvalue(), save_fmt, (width, height)
    except ApiError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ApiError(422, "UNREADABLE_CONTENT", "Uploaded file is not a valid readable image.") from exc
