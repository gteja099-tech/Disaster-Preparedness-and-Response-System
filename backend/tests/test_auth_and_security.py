"""Tests for authentication, CSRF protection, unauthorized access, and rate limiting."""

from __future__ import annotations

from fastapi.testclient import TestClient

from saathi_api.main import create_app
from saathi_api.settings import Settings
from tests.conftest import get_csrf_headers, register_and_login
from tests.doubles import FakeAIEngine, InMemoryStore


def test_csrf_required_on_mutations(client: TestClient) -> None:
    res = client.post("/auth/register", json={"email": "a@example.com", "password": "Password1"})
    assert res.status_code == 403
    body = res.json()
    assert body["code"] == "INVALID_CSRF"
    assert "requestId" in body


def test_register_login_me_logout_flow(client: TestClient, store: InMemoryStore) -> None:
    headers = get_csrf_headers(client)
    reg = client.post(
        "/auth/register",
        json={"email": "User@Example.COM", "password": "StrongPass123"},
        headers=headers,
    )
    assert reg.status_code == 201
    user_data = reg.json()
    assert set(user_data.keys()) == {"id", "email", "name", "role"}
    assert user_data["role"] == "USER"
    assert user_data["email"] == "user@example.com"
    assert user_data["name"] == "user"

    # CSRF cookie rotates on auth; re-read rotated token for subsequent mutations
    headers = get_csrf_headers(client)

    # Password stored as Argon2id hash
    stored_user = store.find_user("user@example.com")
    assert stored_user is not None
    assert stored_user["passwordHash"].startswith("$argon2id$")

    # /auth/me works with session cookie
    me = client.get("/auth/me")
    assert me.status_code == 200
    assert me.json() == user_data

    # Duplicate email rejected with 409
    dup = client.post(
        "/auth/register",
        json={"email": "user@example.com", "password": "StrongPass123"},
        headers=headers,
    )
    assert dup.status_code == 409

    # Logout clears session and CSRF cookie
    logout_res = client.post("/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert client.get("/auth/me").status_code == 401

    # Re-fetch CSRF token after logout before logging back in
    headers = get_csrf_headers(client)

    # Login restores session and rotates CSRF token
    login_res = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "StrongPass123"},
        headers=headers,
    )
    assert login_res.status_code == 200
    assert login_res.json() == user_data
    headers = get_csrf_headers(client)

    # Wrong password returns 401
    bad_login = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword1"},
        headers=headers,
    )
    assert bad_login.status_code == 401


def test_unauthorized_protected_routes(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401
    assert client.get("/plans").status_code == 401
    headers = get_csrf_headers(client)
    assert client.post("/plans", json={"title": "Test", "hazard": "flood"}, headers=headers).status_code == 401


def test_rate_limiting_enforced(store: InMemoryStore, engine: FakeAIEngine) -> None:
    cfg = Settings(
        environment="test",
        rate_limit_enabled=True,
        rate_limit_auth_requests=2,
        rate_limit_window_seconds=60,
    )
    app = create_app(store=store, engine=engine, settings=cfg)
    with TestClient(app) as tc:
        headers = get_csrf_headers(tc)
        tc.post("/auth/login", json={"email": "x@example.com", "password": "Password1"}, headers=headers)
        tc.post("/auth/login", json={"email": "x@example.com", "password": "Password1"}, headers=headers)
        third = tc.post("/auth/login", json={"email": "x@example.com", "password": "Password1"}, headers=headers)
        assert third.status_code == 429
        assert third.json()["code"] == "TOO_MANY_REQUESTS"


def test_weak_password_and_invalid_email_rejected(client: TestClient) -> None:
    headers = register_and_login(client, "valid@example.com")
    bad_email = client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "Password1"},
        headers=headers,
    )
    assert bad_email.status_code == 400
    assert "email" in bad_email.json()["fieldErrors"]

    weak_pw = client.post(
        "/auth/register",
        json={"email": "weak@example.com", "password": "short"},
        headers=headers,
    )
    assert weak_pw.status_code == 400
    assert "password" in weak_pw.json()["fieldErrors"]
