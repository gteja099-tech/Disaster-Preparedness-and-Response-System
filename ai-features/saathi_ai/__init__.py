"""Saathi AI package public interface.

Backend integration entry point:
    from saathi_ai import build_engine
    engine = build_engine(settings)
"""

from __future__ import annotations

from typing import Any

from saathi_ai.engine import SaathiEngine
from saathi_ai.settings import Settings, load_settings

__version__ = "0.1.0"

__all__ = [
    "SaathiEngine",
    "Settings",
    "__version__",
    "build_engine",
    "load_settings",
]


def build_engine(settings: Settings | dict[str, Any] | None = None) -> SaathiEngine:
    """Create and initialize a reusable Saathi AI engine.

    Args:
        settings: Optional Settings instance, dictionary of overrides, or None
            to load exclusively from environment variables and defaults.

    Returns:
        Initialized SaathiEngine exposing answer, organize, check_claim, coach,
        simplify, scan, health, and close.
    """
    resolved = load_settings(settings)
    return SaathiEngine(resolved)
