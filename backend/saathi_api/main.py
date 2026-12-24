"""Main FastAPI application factory and entrypoint for Saathi API."""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from typing import Any

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from saathi_api.dependencies import require_metrics_auth
from saathi_api.exceptions import register_exception_handlers
from saathi_api.metrics import render_metrics, set_dependency_status
from saathi_api.middleware.security import SaathiContextMiddleware
from saathi_api.routers import (
    alerts,
    auth,
    chat,
    checklist,
    claims,
    drills,
    guides,
    inventory,
    plans,
    upload,
    users,
)
from saathi_api.schemas.features import HealthResponse
from saathi_api.security import SlidingWindowRateLimiter
from saathi_api.services.alerts import AlertsService
from saathi_api.services.catalog import CatalogService
from saathi_api.services.chat import ChatService
from saathi_api.services.executor import BoundedExecutor
from saathi_api.settings import Settings

logger = logging.getLogger("saathi_api.main")


def _normalize_dep_status(raw: Any) -> str:
    if isinstance(raw, dict):
        raw = raw.get("status", "ok")
    if isinstance(raw, bool):
        return "ok" if raw else "unavailable"
    val = str(raw or "").lower()
    if val in {"ok", "healthy", "up"}:
        return "ok"
    if val in {"degraded", "partial"}:
        return "degraded"
    return "unavailable"


def create_app(
    store: Any | None = None,
    engine: Any | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    """Create and configure a modular FastAPI application instance."""
    cfg = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        executor = BoundedExecutor(max_workers=cfg.max_worker_threads)
        catalog = CatalogService(cfg.catalog_path)
        alerts_service = AlertsService(
            catalog=catalog,
            provider_url=cfg.alerts_provider_url,
            api_key=cfg.alerts_api_key,
            timeout_seconds=cfg.alerts_timeout_seconds,
            stale_after_seconds=cfg.alerts_stale_after_seconds,
        )
        chat_service = ChatService(catalog=catalog, executor=executor)

        resolved_store = store
        owns_store = False
        if resolved_store is None:
            try:
                from saathi_db import open_store  # type: ignore[import-not-found]

                resolved_store = await executor.run(open_store)
                owns_store = True
            except Exception as exc:
                logger.warning("saathi_db unavailable during startup: %s", exc)
                resolved_store = None

        resolved_engine = engine
        owns_engine = False
        if resolved_engine is None:
            try:
                from saathi_ai import build_engine  # type: ignore[import-not-found]

                resolved_engine = await executor.run(build_engine)
                owns_engine = True
            except Exception as exc:
                logger.warning("saathi_ai unavailable during startup: %s", exc)
                resolved_engine = None

        application.state.settings = cfg
        application.state.executor = executor
        application.state.catalog = catalog
        application.state.alerts = alerts_service
        application.state.chat_service = chat_service
        application.state.store = resolved_store
        application.state.engine = resolved_engine

        try:
            yield
        finally:
            if owns_engine and resolved_engine is not None and hasattr(resolved_engine, "close"):
                try:
                    await executor.run(resolved_engine.close)
                except Exception:
                    logger.exception("Error closing AI engine")
            if owns_store and resolved_store is not None and hasattr(resolved_store, "close"):
                try:
                    await executor.run(resolved_store.close)
                except Exception:
                    logger.exception("Error closing database store")

    application = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    rate_limiter = SlidingWindowRateLimiter(window_seconds=cfg.rate_limit_window_seconds)
    application.state.rate_limiter = rate_limiter

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", cfg.csrf_header_name, "Authorization", "X-Request-ID"],
    )
    application.add_middleware(
        SaathiContextMiddleware,
        settings=cfg,
        rate_limiter=rate_limiter,
    )

    register_exception_handlers(application)

    application.include_router(auth.router)
    application.include_router(users.router)
    application.include_router(guides.router)
    application.include_router(alerts.router)
    application.include_router(plans.router)
    application.include_router(checklist.router)
    application.include_router(chat.router)
    application.include_router(upload.router)
    application.include_router(inventory.router)
    application.include_router(drills.router)
    application.include_router(claims.router)

    @application.get("/health", response_model=HealthResponse, tags=["monitoring"])
    async def health() -> HealthResponse:
        executor: BoundedExecutor = application.state.executor
        catalog: CatalogService = application.state.catalog
        alerts_svc: AlertsService = application.state.alerts
        active_store = application.state.store
        active_engine = application.state.engine

        db_status = "unavailable"
        if active_store is not None:
            try:
                db_status = _normalize_dep_status(await executor.run(active_store.health))
            except Exception:
                db_status = "unavailable"

        ai_status = "unavailable"
        if active_engine is not None:
            try:
                ai_status = _normalize_dep_status(await executor.run(active_engine.health))
            except Exception:
                ai_status = "unavailable"

        content_status = catalog.health()
        alerts_status = alerts_svc.health()

        set_dependency_status("database", db_status)
        set_dependency_status("ai", ai_status)
        set_dependency_status("content", content_status)
        set_dependency_status("alerts", alerts_status)

        if content_status == "unavailable":
            overall = "unavailable"
        elif db_status != "ok" or ai_status != "ok":
            overall = "degraded"
        else:
            overall = "ok"

        return HealthResponse(
            status=overall,  # type: ignore[arg-type]
            database=db_status,  # type: ignore[arg-type]
            ai=ai_status,  # type: ignore[arg-type]
            content=content_status,  # type: ignore[arg-type]
            alerts=alerts_status,  # type: ignore[arg-type]
        )

    @application.get("/metrics", tags=["monitoring"], dependencies=[Depends(require_metrics_auth)])
    async def metrics() -> Response:
        body, content_type = render_metrics()
        return Response(content=body, media_type=content_type)

    return application


app = create_app()
