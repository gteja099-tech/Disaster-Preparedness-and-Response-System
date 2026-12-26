"""Authenticated user profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from saathi_api.dependencies import get_current_user
from saathi_api.schemas.auth import UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
async def read_user_profile(user: dict[str, str] = Depends(get_current_user)) -> UserResponse:
    """Return authenticated user profile."""
    email = user["email"]
    name = user.get("name") or (email.split("@", 1)[0] if email else "Member")
    return UserResponse(id=user["id"], email=email, name=name)
