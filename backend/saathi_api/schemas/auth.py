"""Authentication and user schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CsrfResponse(BaseModel):
    token: str
    headerName: str


class AuthCredentialsRequest(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: str
    name: str = ""
    role: str = "USER"


class LogoutResponse(BaseModel):
    status: str = "logged_out"
