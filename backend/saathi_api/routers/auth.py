"""Authentication and CSRF endpoints."""

from __future__ import annotations

from datetime import timedelta
import inspect
from typing import Any

from fastapi import APIRouter, Depends, Request, Response

from saathi_api.dependencies import (
    get_current_user,
    get_executor,
    get_settings,
    get_store,
    require_csrf,
)
from saathi_api.exceptions import ApiError
from saathi_api.schemas.auth import (
    AuthCredentialsRequest,
    CsrfResponse,
    LogoutResponse,
    UserResponse,
)
from saathi_api.security import (
    generate_token,
    hash_password,
    hash_token,
    validate_email_address,
    validate_password_strength,
    verify_password,
)
from saathi_api.services.executor import BoundedExecutor
from saathi_api.settings import Settings
from saathi_api.utils.common import utc_iso, utc_now

router = APIRouter(prefix="/auth", tags=["auth"])


def _display_name(user: dict[str, Any], email: str) -> str:
    raw = str(user.get("name") or "").strip()
    if raw:
        return raw
    return email.split("@", 1)[0] if email else "Member"


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    same_site = settings.cookie_samesite
    secure = True if same_site == "none" else settings.use_secure_cookies
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=secure,
        samesite=same_site,
        path="/",
    )


def _set_csrf_cookie(response: Response, token: str, settings: Settings) -> None:
    same_site = settings.cookie_samesite
    secure = True if same_site == "none" else settings.use_secure_cookies
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=False,
        secure=secure,
        samesite=same_site,
        path="/",
    )


def _create_user_compat(store: Any, email: str, password_hash: str, name: str | None) -> Any:
    """Call store.create_user with optional name when the store signature supports it."""
    sig = inspect.signature(store.create_user)
    if "name" in sig.parameters:
        return store.create_user(email, password_hash, name=name)
    return store.create_user(email, password_hash)


@router.get("/csrf", response_model=CsrfResponse)
async def get_csrf_token(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> CsrfResponse:
    """Issue a CSRF token and set its corresponding cookie."""
    token = request.cookies.get(settings.csrf_cookie_name) or generate_token(24)
    _set_csrf_cookie(response, token, settings)
    return CsrfResponse(token=token, headerName=settings.csrf_header_name)


@router.post("/register", response_model=UserResponse, status_code=201, dependencies=[Depends(require_csrf)])
async def register(
    payload: AuthCredentialsRequest,
    response: Response,
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """Register a new user with Argon2id password hashing and start a CSRF-bound session."""
    try:
        email = validate_email_address(payload.email)
    except ValueError as exc:
        raise ApiError(400, "INVALID_INPUT", str(exc), {"email": str(exc)}) from exc

    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise ApiError(400, "INVALID_INPUT", str(exc), {"password": str(exc)}) from exc

    clean_name: str | None = payload.name.strip() if payload.name and payload.name.strip() else None

    existing = await executor.run(store.find_user, email)
    if existing is not None:
        raise ApiError(409, "EMAIL_EXISTS", "An account with this email already exists.", {"email": "Already registered"})

    password_hash = await executor.run(hash_password, payload.password)
    user = await executor.run(_create_user_compat, store, email, password_hash, clean_name)
    user_id = str(user.get("id") or user.get("_id"))

    raw_session = generate_token(32)
    csrf_token = generate_token(24)
    expires_at = utc_now() + timedelta(seconds=settings.session_ttl_seconds)
    try:
        await executor.run(
            store.put_session,
            hash_token(raw_session),
            {
                "userId": user_id,
                "email": email,
                "csrfHash": hash_token(csrf_token),
                "createdAt": utc_iso(),
                "expiresAt": utc_iso(expires_at),
            },
        )
    except Exception:
        # Roll back user record to avoid partial registration failure.
        if hasattr(store, "delete_user"):
            try:
                await executor.run(store.delete_user, user_id)
            except Exception:
                pass
        raise

    _set_session_cookie(response, raw_session, settings)
    _set_csrf_cookie(response, csrf_token, settings)
    display = clean_name or _display_name(user, email)
    return UserResponse(id=user_id, email=email, name=display, role="USER")


@router.post("/login", response_model=UserResponse, dependencies=[Depends(require_csrf)])
async def login(
    payload: AuthCredentialsRequest,
    response: Response,
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """Authenticate an existing user and create an HttpOnly CSRF-bound session cookie."""
    try:
        email = validate_email_address(payload.email)
    except ValueError as exc:
        raise ApiError(400, "INVALID_INPUT", str(exc), {"email": str(exc)}) from exc

    user = await executor.run(store.find_user, email)
    if not user:
        raise ApiError(401, "INVALID_CREDENTIALS", "Invalid email or password.")

    stored_hash = str(user.get("passwordHash") or user.get("password_hash") or "")
    valid = await executor.run(verify_password, payload.password, stored_hash)
    if not valid:
        raise ApiError(401, "INVALID_CREDENTIALS", "Invalid email or password.")

    user_id = str(user.get("id") or user.get("_id"))
    user_email = str(user.get("email", email)).lower()
    raw_session = generate_token(32)
    csrf_token = generate_token(24)
    expires_at = utc_now() + timedelta(seconds=settings.session_ttl_seconds)
    await executor.run(
        store.put_session,
        hash_token(raw_session),
        {
            "userId": user_id,
            "email": user_email,
            "csrfHash": hash_token(csrf_token),
            "createdAt": utc_iso(),
            "expiresAt": utc_iso(expires_at),
        },
    )
    _set_session_cookie(response, raw_session, settings)
    _set_csrf_cookie(response, csrf_token, settings)
    role = "ADMIN" if str(user.get("role") or "USER").upper() == "ADMIN" else "USER"
    return UserResponse(id=user_id, email=user_email, name=_display_name(user, user_email), role=role)


@router.post("/logout", response_model=LogoutResponse, dependencies=[Depends(require_csrf)])
async def logout(
    request: Request,
    response: Response,
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    """Invalidate the current session and clear the session cookie."""
    token_hash = getattr(request.state, "session_token_hash", None)
    if token_hash:
        await executor.run(store.delete_session, token_hash)
    same_site = settings.cookie_samesite
    secure = True if same_site == "none" else settings.use_secure_cookies
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=secure,
        samesite=same_site,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        httponly=False,
        secure=secure,
        samesite=same_site,
    )
    return LogoutResponse()


@router.get("/me", response_model=UserResponse)
async def get_me(user: dict[str, str] = Depends(get_current_user)) -> UserResponse:
    """Return the currently authenticated user's ID, email, and display name."""
    email = user["email"]
    name = user.get("name") or (email.split("@", 1)[0] if email else "Member")
    role = "ADMIN" if str(user.get("role") or "USER").upper() == "ADMIN" else "USER"
    return UserResponse(id=user["id"], email=email, name=name, role=role)
