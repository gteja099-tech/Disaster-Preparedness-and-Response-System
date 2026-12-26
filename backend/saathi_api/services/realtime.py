"""Authenticated WebSocket hub for real-time family safety events."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import secrets
import time
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger("saathi_api.realtime")


@dataclass
class _WsTicket:
    user_id: str
    role: str
    scope: str
    expires_at: float


class WsTicketManager:
    """Short-lived, single-use, scope-bound WebSocket connection tickets.

    Allows cross-origin WSS clients (e.g. Vercel -> Render) to authenticate
    without exposing permanent session tokens in URLs or relying on third-party
    cookies during the WebSocket upgrade handshake.
    """

    def __init__(self, ttl_seconds: float = 30.0, max_pending: int = 2000) -> None:
        self._ttl = ttl_seconds
        self._max_pending = max_pending
        self._tickets: dict[str, _WsTicket] = {}

    def _prune(self, now: float) -> None:
        expired = [k for k, v in self._tickets.items() if v.expires_at <= now]
        for k in expired:
            self._tickets.pop(k, None)

    def issue(self, *, user_id: str, role: str, scope: str) -> tuple[str, int]:
        now = time.monotonic()
        self._prune(now)
        if len(self._tickets) >= self._max_pending:
            oldest_key = min(self._tickets, key=lambda k: self._tickets[k].expires_at)
            self._tickets.pop(oldest_key, None)
        raw = secrets.token_urlsafe(32)
        self._tickets[raw] = _WsTicket(
            user_id=user_id,
            role=role,
            scope=scope,
            expires_at=now + self._ttl,
        )
        return raw, int(self._ttl)

    def consume(self, raw_ticket: str | None, *, expected_scope: str) -> tuple[str, str] | None:
        """Atomically consume a valid ticket bound to ``expected_scope``.

        Returns ``(user_id, role)`` or ``None`` if invalid, expired, reused, or wrong scope.
        """
        if not raw_ticket:
            return None
        now = time.monotonic()
        self._prune(now)
        entry = self._tickets.pop(raw_ticket, None)
        if entry is None or entry.expires_at <= now:
            return None
        if entry.scope != expected_scope:
            return None
        return entry.user_id, entry.role


@dataclass
class _Client:
    websocket: WebSocket
    user_id: str


class FamilyRealtimeHub:
    """In-memory per-family WebSocket broadcaster with membership-aware cleanup."""

    def __init__(self) -> None:
        self._rooms: dict[str, list[_Client]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, family_id: str, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._rooms.setdefault(family_id, []).append(_Client(websocket=websocket, user_id=user_id))

    async def disconnect(self, family_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            clients = self._rooms.get(family_id, [])
            remaining = [c for c in clients if c.websocket is not websocket]
            if remaining:
                self._rooms[family_id] = remaining
            else:
                self._rooms.pop(family_id, None)

    async def disconnect_user(self, family_id: str, user_id: str) -> None:
        """Immediately disconnect sockets when membership is revoked."""
        async with self._lock:
            clients = self._rooms.get(family_id, [])
            keep: list[_Client] = []
            removed: list[_Client] = []
            for c in clients:
                if c.user_id == user_id:
                    removed.append(c)
                else:
                    keep.append(c)
            if keep:
                self._rooms[family_id] = keep
            else:
                self._rooms.pop(family_id, None)
        for c in removed:
            try:
                await c.websocket.close(code=4403, reason="Membership revoked")
            except Exception:
                pass

    async def broadcast(self, family_id: str, event_type: str, payload: dict[str, Any]) -> None:
        message = {"type": event_type, "familyId": family_id, "data": payload}
        async with self._lock:
            clients = list(self._rooms.get(family_id, []))
        dead: list[WebSocket] = []
        for client in clients:
            try:
                await client.websocket.send_json(message)
            except Exception:
                dead.append(client.websocket)
        for ws in dead:
            await self.disconnect(family_id, ws)

    def connection_count(self, family_id: str | None = None) -> int:
        if family_id is not None:
            return len(self._rooms.get(family_id, []))
        return sum(len(v) for v in self._rooms.values())
