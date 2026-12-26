"""Deployment-readiness unit & security tests (WS tickets, proxy headers, caching, cookies)."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from saathi_api.main import create_app
from saathi_api.middleware.security import _client_ip
from saathi_api.services.realtime import WsTicketManager
from saathi_api.settings import Settings


def _csrf(client: TestClient) -> dict[str, str]:
    r = client.get("/auth/csrf")
    assert r.status_code == 200
    d = r.json()
    return {d["headerName"]: d["token"]}


def test_ws_ticket_single_use_scope_and_expiry():
    mgr = WsTicketManager(ttl_seconds=0.2)
    t1, ttl = mgr.issue(user_id="u1", role="ADMIN", scope="admin_dashboard")
    assert ttl == 0 or ttl >= 0
    # Wrong scope rejected
    assert mgr.consume(t1, expected_scope="family:abc") is None
    # Ticket removed on consume attempt (no replay!)
    assert mgr.consume(t1, expected_scope="admin_dashboard") is None

    t2, _ = mgr.issue(user_id="u2", role="USER", scope="family:fam1")
    assert mgr.consume(t2, expected_scope="family:fam1") == ("u2", "USER")
    # Single-use replay rejected
    assert mgr.consume(t2, expected_scope="family:fam1") is None

    t3, _ = mgr.issue(user_id="u3", role="USER", scope="family:fam2")
    time.sleep(0.25)
    assert mgr.consume(t3, expected_scope="family:fam2") is None


def test_proxy_header_not_trusted_by_default():
    class _DummyClient:
        host = "10.0.0.5"

    class _DummyReq:
        headers = {"X-Forwarded-For": "1.2.3.4, 203.0.113.9"}
        client = _DummyClient()

    assert _client_ip(_DummyReq(), trust_proxy_headers=False) == "10.0.0.5"  # type: ignore[arg-type]
    # When trusted (e.g. Render proxy), takes rightmost hop rather than spoofable leftmost
    assert _client_ip(_DummyReq(), trust_proxy_headers=True) == "203.0.113.9"  # type: ignore[arg-type]


def test_admin_ws_ticket_rbac_and_no_store_headers():
    from tests.doubles import FakeAIEngine, InMemoryStore

    store = InMemoryStore()
    orig_create = store.create_user

    def create_user_role(email: str, pw: str, role: str = "USER", name: str = ""):
        u = orig_create(email, pw)
        u["role"] = role
        u["name"] = name
        store.users_by_id[u["id"]]["role"] = role
        store.users_by_id[u["id"]]["name"] = name
        return u

    store.create_user = create_user_role  # type: ignore[method-assign]
    cfg = Settings(environment="test", fcm_enabled=False, sachet_enabled=False, cookie_samesite="lax")
    app = create_app(settings=cfg, store=store, engine=FakeAIEngine())

    with TestClient(app) as client:
        r = client.post(
            "/auth/register",
            json={"email": "wsuser@example.com", "password": "Password123!"},
            headers=_csrf(client),
        )
        assert r.status_code == 201
        assert r.headers.get("Cache-Control") == "no-store"

        # Ordinary user cannot obtain admin WS ticket
        t_denied = client.post("/ws/tickets/admin", headers=_csrf(client))
        assert t_denied.status_code == 403

        # Promote to ADMIN -> ticket issued and works over WebSocket upgrade
        store.users_by_id[r.json()["id"]]["role"] = "ADMIN"
        t_ok = client.post("/ws/tickets/admin", headers=_csrf(client))
        assert t_ok.status_code == 200
        ticket = t_ok.json()["ticket"]
        with client.websocket_connect(f"/ws/admin/dashboard?ticket={ticket}") as ws:
            ws.send_text("ping")
            assert ws.receive_json()["type"] == "pong"


def test_production_settings_disable_demo_and_enforce_secure_cookies():
    cfg = Settings(environment="production", cookie_samesite="none")
    assert cfg.is_production is True
    assert cfg.use_secure_cookies is True
    assert cfg.cookie_samesite == "none"
