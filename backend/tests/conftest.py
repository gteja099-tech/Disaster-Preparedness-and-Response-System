"""Pytest fixtures and test helpers."""

from __future__ import annotations

import io
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from saathi_api.main import create_app
from saathi_api.settings import Settings
from tests.doubles import FakeAIEngine, InMemoryStore


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


@pytest.fixture
def engine() -> FakeAIEngine:
    return FakeAIEngine()


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        environment="test",
        rate_limit_enabled=False,
        metrics_token="test-metrics-token",
    )


@pytest.fixture
def client(store: InMemoryStore, engine: FakeAIEngine, test_settings: Settings) -> TestClient:
    app = create_app(store=store, engine=engine, settings=test_settings)
    with TestClient(app) as tc:
        yield tc


def get_csrf_headers(client: TestClient) -> dict[str, str]:
    resp = client.get("/auth/csrf")
    assert resp.status_code == 200
    data = resp.json()
    return {data["headerName"]: data["token"]}


def register_and_login(
    client: TestClient,
    email: str = "family@example.com",
    password: str = "SafePass123",
) -> dict[str, str]:
    headers = get_csrf_headers(client)
    resp = client.post(
        "/auth/register",
        json={"email": email, "password": password},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return get_csrf_headers(client)


def make_minimal_pdf(text: str = "Saathi Emergency Guide", pages: int = 1) -> bytes:
    """Construct a valid minimal multi-page PDF without external dependencies."""
    objects: list[bytes] = []
    # 1: Catalog, 2: Pages
    page_ids = []
    content_ids = []
    next_id = 4  # 3 is Font
    for _ in range(pages):
        page_ids.append(next_id)
        content_ids.append(next_id + 1)
        next_id += 2

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {pages} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    safe_text = text.replace("(", "\\(").replace(")", "\\)")
    for pid, cid in zip(page_ids, content_ids):
        stream = f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("latin-1", errors="replace")
        objects.append(
            f"{pid} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>\nendobj\n".encode("ascii")
        )
        objects.append(
            f"{cid} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        )

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def make_jpeg_with_exif(width: int = 64, height: int = 64) -> bytes:
    """Create a JPEG image containing EXIF metadata to verify stripping."""
    img = Image.new("RGB", (width, height), color=(30, 120, 200))
    exif = Image.Exif()
    exif[0x010E] = "Sensitive Camera Location Info"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()
