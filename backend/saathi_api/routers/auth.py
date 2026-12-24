"""Authentication and CSRF endpoints."""

from __future__ import annotations

from datetime import timedelta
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


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.use_secure_cookies,
        samesite="lax",
        path="/",
    )


@router.get("/csrf", response_model=CsrfResponse)
async def get_csrf_token(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> CsrfResponse:
    """Issue a CSRF token and set its corresponding cookie."""
    token = request.cookies.get(settings.csrf_cookie_name) or generate_token(24)
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=False,
        secure=settings.use_secure_cookies,
        samesite="lax",
        path="/",
    )
    return CsrfResponse(token=token, headerName=settings.csrf_header_name)


@router.post("/register", response_model=UserResponse, status_code=201, dependencies=[Depends(require_csrf)])
async def register(
    payload: AuthCredentialsRequest,
    response: Response,
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """Register a new user with Argon2id password hashing and start a session."""
    try:
        email = validate_email_address(payload.email)
    except ValueError as exc:
        raise ApiError(400, "INVALID_INPUT", str(exc), {"email": str(exc)}) from exc

    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise ApiError(400, "INVALID_INPUT", str(exc), {"password": str(exc)}) from exc

    existing = await executor.run(store.find_user, email)
    if existing is not None:
        raise ApiError(409, "EMAIL_EXISTS", "An account with this email already exists.", {"email": "Already registered"})

    password_hash = await executor.run(hash_password, payload.password)
    user = await executor.run(store.create_user, email, password_hash)
    user_id = str(user.get("id") or user.get("_id"))

    raw_session = generate_token(32)
    expires_at = utc_now() + timedelta(seconds=settings.session_ttl_seconds)
    await executor.run(
        store.put_session,
        hash_token(raw_session),
        {
            "userId": user_id,
            "email": email,
            "createdAt": utc_iso(),
            "expiresAt": utc_iso(expires_at),
        },
    )
    _set_session_cookie(response, raw_session, settings)
    return UserResponse(id=user_id, email=email)


@router.post("/login", response_model=UserResponse, dependencies=[Depends(require_csrf)])
async def login(
    payload: AuthCredentialsRequest,
    response: Response,
    store: Any = Depends(get_store),
    executor: BoundedExecutor = Depends(get_executor),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """Authenticate an existing user and create an HttpOnly session cookie."""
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
    raw_session = generate_token(32)
    expires_at = utc_now() + timedelta(seconds=settings.session_ttl_seconds)
    await executor.run(
        store.put_session,
        hash_token(raw_session),
        {
            "userId": user_id,
            "email": str(user.get("email", email)),
            "createdAt": utc_iso(),
            "expiresAt": utc_iso(expires_at),
        },
    )
    _set_session_cookie(response, raw_session, settings)
    return UserResponse(id=user_id, email=str(user.get("email", email)))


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
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.use_secure_cookies,
        samesite="lax",
    )
    return LogoutResponse()


@router.get("/me", response_model=UserResponse)
async def get_me(user: dict[str, str] = Depends(get_current_user)) -> UserResponse:
    """Return the currently authenticated user's ID and email."""
    return UserResponse(id=user["id"], email=user["email"])
