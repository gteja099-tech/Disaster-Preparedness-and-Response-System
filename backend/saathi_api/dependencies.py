"""FastAPI dependency injection providers."""

from __future__ import annotations

from typing import Any

from fastapi import Header, Request

from saathi_api.exceptions import ApiError
from saathi_api.security import constant_time_equals, hash_token
from saathi_api.services.alerts import AlertsService
from saathi_api.services.catalog import CatalogService
from saathi_api.services.chat import ChatService
from saathi_api.services.executor import BoundedExecutor
from saathi_api.settings import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_executor(request: Request) -> BoundedExecutor:
    return request.app.state.executor


def get_catalog(request: Request) -> CatalogService:
    return request.app.state.catalog


def get_alerts_service(request: Request) -> AlertsService:
    return request.app.state.alerts


def get_chat_service(request: Request) -> ChatService:
    return request.app.state.chat_service


def get_store(request: Request) -> Any:
    store = getattr(request.app.state, "store", None)
    if store is None:
        raise ApiError(
            503,
            "DATABASE_UNAVAILABLE",
            "Database service is currently unavailable.",
        )
    return store


def get_engine(request: Request) -> Any | None:
    return getattr(request.app.state, "engine", None)


def get_current_user(request: Request) -> dict[str, str]:
    user = getattr(request.state, "user", None)
    if not user:
        raise ApiError(401, "AUTH_REQUIRED", "Authentication is required.")
    return user


def require_admin(request: Request) -> dict[str, str]:
    """Strictly require platform ADMIN role loaded server-side from MongoDB."""
    user = get_current_user(request)
    if str(user.get("role") or "USER").upper() != "ADMIN":
        raise ApiError(403, "ADMIN_REQUIRED", "Platform administrator permission is required.")
    return user


def require_csrf(
    request: Request,
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> None:
    settings: Settings = request.app.state.settings
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    if not cookie_token or not x_csrf_token or not constant_time_equals(cookie_token, x_csrf_token):
        raise ApiError(403, "INVALID_CSRF", "Missing or invalid CSRF token.")
    session_csrf_hash = getattr(request.state, "session_csrf_hash", None)
    if session_csrf_hash:
        if not constant_time_equals(hash_token(x_csrf_token), str(session_csrf_hash)):
            raise ApiError(403, "INVALID_CSRF", "CSRF token does not match the active session.")


def require_metrics_auth(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    settings: Settings = request.app.state.settings
    if settings.metrics_token and authorization and authorization.startswith("Bearer "):
        token = authorization[len("Bearer "):].strip()
        if constant_time_equals(token, settings.metrics_token):
            return
    user = getattr(request.state, "user", None)
    if user:
        return
    raise ApiError(401, "AUTH_REQUIRED", "Valid metrics authentication is required.")
