"""Prometheus metrics definitions and helpers."""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

REGISTRY = CollectorRegistry(auto_describe=True)

HTTP_REQUESTS_TOTAL = Counter(
    "saathi_http_requests_total",
    "Total HTTP requests processed by Saathi API.",
    labelnames=["method", "path", "status"],
    registry=REGISTRY,
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "saathi_http_request_duration_seconds",
    "HTTP request duration in seconds.",
    labelnames=["method", "path"],
    registry=REGISTRY,
)

CHAT_TOTAL = Counter(
    "saathi_chat_total",
    "Total AI chat requests by mode and hazard.",
    labelnames=["mode", "hazard"],
    registry=REGISTRY,
)

DEPENDENCY_UP = Gauge(
    "saathi_dependency_up",
    "Dependency availability (1 = ok, 0.5 = degraded, 0 = unavailable).",
    labelnames=["dependency"],
    registry=REGISTRY,
)


def set_dependency_status(dependency: str, status: str) -> None:
    """Update saathi_dependency_up gauge without any private data in labels."""
    value = 1.0 if status == "ok" else (0.5 if status == "degraded" else 0.0)
    DEPENDENCY_UP.labels(dependency=dependency).set(value)


def render_metrics() -> tuple[bytes, str]:
    """Render Prometheus exposition bytes and content type."""
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
