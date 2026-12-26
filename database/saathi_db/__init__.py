"""Public interface for the Saathi MongoDB database package (``saathi_db``)."""

from __future__ import annotations

from collections.abc import Mapping
from types import TracebackType
from typing import Any

from pymongo import MongoClient

from .connection import MongoConnection
from .exceptions import (
    CONFLICT,
    DUPLICATE,
    ERROR_CODES,
    INVALID,
    NOT_FOUND,
    UNAVAILABLE,
    StoreError,
)
from .indexes import ensure_indexes
from .repositories import (
    ChecklistRepository,
    DrillRepository,
    InventoryRepository,
    PlanRepository,
    SessionRepository,
    UserRepository,
)
from .safety_repository import SAFETY_COLLECTION_NAMES, SafetyRepository, ensure_safety_indexes
from .admin_sim_repository import ADMIN_SIM_COLLECTION_NAMES, AdminSimRepository, ensure_admin_sim_indexes
from .settings import DatabaseSettings, Settings, coerce_settings
from .validators import MAX_DRILL_RUNS, MAX_INVENTORY_ITEMS


COLLECTION_NAMES: tuple[str, ...] = ("users", "sessions", "plans") + SAFETY_COLLECTION_NAMES + ADMIN_SIM_COLLECTION_NAMES


class SaathiStore:
    """Synchronous MongoDB facade exposed by :func:`open_store`."""

    def __init__(
        self,
        connection: MongoConnection,
        *,
        init_schema: bool = False,
    ) -> None:
        self._conn = connection
        db = connection.database
        self.users = UserRepository(db["users"])
        self.sessions = SessionRepository(db["sessions"])
        self.plans = PlanRepository(db["plans"])
        self.checklists = ChecklistRepository(db["plans"])
        self.inventory = InventoryRepository(db["plans"])
        self.drills = DrillRepository(db["plans"])
        self.safety = SafetyRepository(db)
        self.admin_sim = AdminSimRepository(db)
        if init_schema:
            from .init_db import init_database

            init_database(db)

    @property
    def database_name(self) -> str:
        return self._conn.settings.mongodb_db

    def init_db(self) -> dict[str, Any]:
        """Idempotently initialize collections, validators, and indexes."""
        from .init_db import init_database

        return init_database(self._conn.database)

    # --- Users ---
    def create_user(
        self,
        email: str,
        password_hash: str,
        name: str | None = None,
    ) -> dict[str, Any]:
        return self.users.create_user(email, password_hash, name=name)

    def delete_user(self, user_id: str) -> bool:
        return self.users.delete_user(user_id)

    def find_user(self, email: str) -> dict[str, Any] | None:
        return self.users.find_user(email)

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        return self.users.get_user(user_id)

    def set_user_role(self, user_id: str, role: str) -> bool:
        return self.users.set_user_role(user_id, role)

    # --- Sessions ---
    def put_session(self, token_hash: str, session: dict[str, Any]) -> dict[str, Any]:
        return self.sessions.put_session(token_hash, session)

    def get_session(self, token_hash: str) -> dict[str, Any] | None:
        return self.sessions.get_session(token_hash)

    def delete_session(self, token_hash: str) -> bool:
        return self.sessions.delete_session(token_hash)

    # --- Plans ---
    def create_plan(self, owner_id: str, plan: dict[str, Any]) -> dict[str, Any]:
        return self.plans.create_plan(owner_id, plan)

    def get_plan(self, owner_id: str, plan_id: str) -> dict[str, Any] | None:
        return self.plans.get_plan(owner_id, plan_id)

    def list_plans(self, owner_id: str, page: int = 1, size: int = 20) -> dict[str, Any]:
        return self.plans.list_plans(owner_id, page=page, size=size)

    def replace_plan(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        replacement: dict[str, Any],
    ) -> dict[str, Any]:
        return self.plans.replace_plan(owner_id, plan_id, version, replacement)

    def set_done(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        item_id: str,
        done: bool,
    ) -> dict[str, Any]:
        return self.checklists.set_done(owner_id, plan_id, version, item_id, done)

    def delete_plan(self, owner_id: str, plan_id: str, version: int) -> dict[str, Any]:
        return self.plans.delete_plan(owner_id, plan_id, version)

    # --- Inventory ---
    def list_inventory(self, owner_id: str, plan_id: str) -> list[dict[str, Any]]:
        return self.inventory.list_inventory(owner_id, plan_id)

    def put_inventory(
        self,
        owner_id: str,
        plan_id: str,
        item_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return self.inventory.put_inventory(owner_id, plan_id, item_id, payload)

    def delete_inventory(
        self,
        owner_id: str,
        plan_id: str,
        item_id: str,
        version: int,
    ) -> dict[str, Any]:
        return self.inventory.delete_inventory(owner_id, plan_id, item_id, version)

    def budget_snapshot(self, owner_id: str, plan_id: str) -> dict[str, Any]:
        return self.inventory.budget_snapshot(owner_id, plan_id)

    # --- Drills ---
    def add_drill(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        run: dict[str, Any],
    ) -> dict[str, Any]:
        return self.drills.add_drill(owner_id, plan_id, version, run)

    def list_drills(
        self,
        owner_id: str,
        plan_id: str,
        size: int = MAX_DRILL_RUNS,
    ) -> list[dict[str, Any]]:
        return self.drills.list_drills(owner_id, plan_id, size=size)

    def get_drill(
        self,
        owner_id: str,
        plan_id: str,
        drill_id: str,
    ) -> dict[str, Any] | None:
        return self.drills.get_drill(owner_id, plan_id, drill_id)

    def delete_drill(
        self,
        owner_id: str,
        plan_id: str,
        drill_id: str,
    ) -> dict[str, Any]:
        return self.drills.delete_drill(owner_id, plan_id, drill_id)

    # --- Lifecycle & Health ---
    def health(self) -> dict[str, Any]:
        return self._conn.health()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> SaathiStore:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


def open_store(
    settings: DatabaseSettings | Mapping[str, Any] | Any | None = None,
    *,
    init_schema: bool = False,
    client: MongoClient[dict[str, Any]] | None = None,
) -> SaathiStore:
    """Open a reusable :class:`SaathiStore` connected to MongoDB or Atlas."""
    resolved = coerce_settings(settings)
    connection = MongoConnection(resolved, client=client)
    return SaathiStore(connection, init_schema=init_schema)


def __getattr__(name: str) -> Any:
    # Lazily expose init_database so ``python -m saathi_db.init_db`` avoids runpy warnings.
    if name == "init_database":
        from .init_db import init_database

        return init_database
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "open_store",
    "SaathiStore",
    "StoreError",
    "DatabaseSettings",
    "Settings",
    "NOT_FOUND",
    "CONFLICT",
    "DUPLICATE",
    "INVALID",
    "UNAVAILABLE",
    "ERROR_CODES",
    "COLLECTION_NAMES",
    "MAX_DRILL_RUNS",
    "MAX_INVENTORY_ITEMS",
    "init_database",
    "ensure_indexes",
]
