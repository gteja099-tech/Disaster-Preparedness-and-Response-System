"""HTTP middleware for request IDs, Prometheus metrics, security headers, rate limits, and auth."""

from __future__ import annotations

import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from saathi_api.exceptions import build_error_response
from saathi_api.metrics import HTTP_REQUESTS_TOTAL, HTTP_REQUEST_DURATION_SECONDS
from saathi_api.security import SlidingWindowRateLimiter, hash_token
from saathi_api.services.executor import BoundedExecutor
from saathi_api.settings import Settings
from saathi_api.utils.common import utc_now


def _client_ip(request: Request, trust_proxy_headers: bool = False) -> str:
    if trust_proxy_headers:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            # Take the rightmost untrusted hop added by the platform reverse proxy
            # rather than blindly trusting a spoofable client-supplied leftmost entry.
            parts = [p.strip() for p in forwarded.split(",") if p.strip()]
            if parts:
                return parts[-1]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _route_label(request: Request) -> str:
    route = request.scope.get("route")
    if route and hasattr(route, "path"):
        return str(route.path)
    return request.url.path


class SaathiContextMiddleware(BaseHTTPMiddleware):
    """Attaches requestId, security headers, rate limiting, session user, and metrics."""

    def __init__(self, app, settings: Settings, rate_limiter: SlidingWindowRateLimiter) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.settings = settings
        self.rate_limiter = rate_limiter

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        request.state.user = None
        request.state.session_token_hash = None
        request.state.session_csrf_hash = None

        start = time.perf_counter()

        # Rate limiting
        if self.settings.rate_limit_enabled and request.url.path not in {"/health", "/metrics"}:
            ip = _client_ip(request, trust_proxy_headers=self.settings.trust_proxy_headers)
            path = request.url.path
            if path.startswith("/auth/login") or path.startswith("/auth/register"):
                bucket, limit = "auth", self.settings.rate_limit_auth_requests
            elif path.startswith("/chat") or path.startswith("/upload") or path.startswith("/claims"):
                bucket, limit = "ai", self.settings.rate_limit_ai_requests
            else:
                bucket, limit = "default", self.settings.rate_limit_default_requests

            allowed, retry_after = self.rate_limiter.allow(f"{bucket}:{ip}", limit)
            if not allowed:
                return build_error_response(
                    request=request,
                    status_code=429,
                    code="TOO_MANY_REQUESTS",
                    message="Rate limit exceeded. Please try again shortly.",
                    headers={"Retry-After": str(retry_after), "X-Request-ID": request_id},
                )

        # Populate authenticated user from session cookie if store is available
        token = request.cookies.get(self.settings.session_cookie_name)
        store = getattr(request.app.state, "store", None)
        executor: BoundedExecutor | None = getattr(request.app.state, "executor", None)
        if token and store is not None and executor is not None:
            token_hash = hash_token(token)
            try:
                session = await executor.run(store.get_session, token_hash)
                if session and self._session_is_valid(session):
                    user_id = session.get("userId") or session.get("user_id")
                    if user_id:
                        user = await executor.run(store.get_user, user_id)
                        if user:
                            email = str(user.get("email", ""))
                            raw_name = str(user.get("name") or "").strip()
                            display_name = raw_name or (email.split("@", 1)[0] if email else "Member")
                            raw_role = str(user.get("role") or "USER").upper()
                            request.state.user = {
                                "id": str(user.get("id") or user.get("_id")),
                                "email": email,
                                "name": display_name,
                                "role": "ADMIN" if raw_role == "ADMIN" else "USER",
                            }
                            request.state.session_token_hash = token_hash
                            csrf_hash = session.get("csrfHash")
                            request.state.session_csrf_hash = str(csrf_hash) if csrf_hash else None
            except Exception:
                # Never crash middleware on transient session lookup failure
                pass

        response = await call_next(request)

        duration = time.perf_counter() - start
        path_label = _route_label(request)
        if path_label != "/metrics":
            HTTP_REQUESTS_TOTAL.labels(
                method=request.method,
                path=path_label,
                status=str(response.status_code),
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=request.method,
                path=path_label,
            ).observe(duration)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if path_label.startswith(
            ("/auth", "/plans", "/admin", "/exercises", "/families", "/locations", "/saved-locations", "/sos", "/checkins", "/notifications", "/push", "/ws", "/chat", "/upload", "/claims")
        ):
            response.headers["Cache-Control"] = "no-store"
        if self.settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @staticmethod
    def _session_is_valid(session: dict) -> bool:
        expires_at = session.get("expiresAt")
        if not expires_at:
            return True
        from datetime import datetime, timezone

        try:
            exp = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            return exp > utc_now()
        except ValueError:
            return False
