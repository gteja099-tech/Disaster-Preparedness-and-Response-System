"""Consistent error types and FastAPI exception handlers."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger("saathi_api.exceptions")


class ErrorResponse(BaseModel):
    """Standard API error envelope."""

    code: str
    message: str
    fieldErrors: dict[str, str] = {}
    requestId: str = ""


class ApiError(Exception):
    """Domain/HTTP error producing a standardized JSON error payload."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        field_errors: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field_errors = field_errors or {}
        self.headers = headers


_STATUS_TO_CODE: dict[int, str] = {
    400: "INVALID_INPUT",
    401: "AUTH_REQUIRED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    413: "FILE_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "UNPROCESSABLE_CONTENT",
    429: "TOO_MANY_REQUESTS",
    503: "SERVICE_UNAVAILABLE",
}


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "") or request.headers.get("X-Request-ID", "")


def build_error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    field_errors: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        code=code,
        message=message,
        fieldErrors=field_errors or {},
        requestId=_request_id(request),
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(),
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized exception handlers to the FastAPI application."""

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return build_error_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            field_errors=exc.field_errors,
            headers=exc.headers,
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        code = _STATUS_TO_CODE.get(exc.status_code, "HTTP_ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return build_error_response(
            request=request,
            status_code=exc.status_code,
            code=code,
            message=message,
            headers=dict(exc.headers) if exc.headers else None,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        field_errors: dict[str, str] = {}
        for err in exc.errors():
            loc = [str(part) for part in err.get("loc", []) if part not in ("body", "query", "path")]
            key = ".".join(loc) if loc else "request"
            field_errors[key] = err.get("msg", "Invalid value")
        return build_error_response(
            request=request,
            status_code=400,
            code="INVALID_INPUT",
            message="Validation failed for one or more fields.",
            field_errors=field_errors,
        )

    def _handle_store_error_response(request: Request, exc: Exception) -> JSONResponse | None:
        code_attr = getattr(exc, "code", None)
        if type(exc).__name__ == "StoreError" and isinstance(code_attr, str):
            store_status_map = {
                "NOT_FOUND": 404,
                "CONFLICT": 409,
                "DUPLICATE": 409,
                "INVALID": 400,
                "UNAVAILABLE": 503,
            }
            status_code = store_status_map.get(code_attr, 500)
            message = str(exc) if status_code < 500 else "Database service is temporarily unavailable."
            return build_error_response(
                request=request,
                status_code=status_code,
                code=code_attr,
                message=message,
            )
        return None

    try:
        from saathi_db.exceptions import StoreError as _DbStoreError  # type: ignore[import-not-found]

        @app.exception_handler(_DbStoreError)
        async def handle_store_error(request: Request, exc: Exception) -> JSONResponse:
            resp = _handle_store_error_response(request, exc)
            if resp is not None:
                return resp
            return build_error_response(
                request=request,
                status_code=500,
                code="INTERNAL_ERROR",
                message="An unexpected internal error occurred.",
            )
    except ImportError:
        pass

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # Map saathi_db StoreError cleanly without coupling hard at import time.
        resp = _handle_store_error_response(request, exc)
        if resp is not None:
            return resp
        logger.exception("Unhandled server error requestId=%s", _request_id(request))
        return build_error_response(
            request=request,
            status_code=500,
            code="INTERNAL_ERROR",
            message="An unexpected internal error occurred.",
        )
