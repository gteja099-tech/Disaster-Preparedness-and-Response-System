"""Bounded worker execution for synchronous database and AI operations."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

import anyio
from anyio import to_thread

T = TypeVar("T")


class BoundedExecutor:
    """Limits concurrent synchronous blocking calls offloaded to worker threads."""

    def __init__(self, max_workers: int = 8) -> None:
        self._limiter = anyio.CapacityLimiter(max(1, max_workers))

    async def run(self, func: Callable[..., T], *args: object, **kwargs: object) -> T:
        """Execute a synchronous callable in a bounded worker thread."""
        return await to_thread.run_sync(
            lambda: func(*args, **kwargs),
            limiter=self._limiter,
        )
