# Saathi Database Architecture & Backend Integration Guide

## 1. Overview

The `saathi_db` package provides the synchronous MongoDB persistence layer for **Saathi — AI-Powered Disaster Preparedness and Response Assistant**, compatible with both local MongoDB (`mongodb://127.0.0.1:27017`) and **MongoDB Atlas** (`mongodb+srv://...`).

- **Database name**: `saathi` (configurable via `MONGODB_DB`)
- **Primary keys (`_id`)**: String UUIDv4 for `users` and `plans`; cryptographic session token digest (e.g., SHA-256 hex) for `sessions`
- **Timestamps**: Stored as native BSON UTC `Date` (millisecond precision) for TTL/sorting; returned as ISO-8601 UTC strings ending in `Z` for JSON compatibility
- **Monetary values**: Stored and aggregated strictly as **integer paise** (`int`, never `float` or `bool`)

## 2. Collections & Relationships

```text
users (_id: UUID)
  ├── 1 : N ── sessions (_id: tokenHash, userId -> users._id)
  └── 1 : N ── plans (_id: UUID, ownerId -> users._id)
                 ├── embedded checklist[]    (atomic $map update + recomputed doneCount/totalCount)
                 ├── embedded inventory[]    (max 200 items, independent item version, integer paise)
                 └── embedded drillRuns[]    (latest 50 runs retained newest-first)
```

### A. `users`

| Field | Type | Constraints |
| --- | --- | --- |
| `_id` | `string` (UUIDv4) | Primary key |
| `email` | `string` | Valid email, trimmed |
| `emailNormalized` | `string` | Lowercase trimmed, **unique index** |
| `passwordHash` | `string` | Secure hash supplied by backend (Argon2id/bcrypt/scrypt); **never plaintext** |
| `createdAt` | `date` (UTC) | Set on creation |
| `updatedAt` | `date` (UTC) | Set on creation |

### B. `sessions`

| Field | Type | Constraints |
| --- | --- | --- |
| `_id` | `string` | Session token digest (never raw cookie/token) |
| `userId` | `string` | References `users._id` |
| `csrfHash` | `string` | Hashed CSRF token |
| `createdAt` | `date` (UTC) | Session creation timestamp |
| `expiresAt` | `date` (UTC) | **TTL index** (`expireAfterSeconds: 0`) + explicit check in `get_session()` |

> MongoDB's background TTL monitor runs roughly every 60 seconds, so `get_session()` also checks `expiresAt <= utc_now()` immediately, deletes expired records best-effort, and returns `None`.

### C. `plans`

| Field | Type | Notes |
| --- | --- | --- |
| `_id` | `string` (UUIDv4) | Primary key |
| `ownerId` | `string` | Strict ownership scope for all queries/mutations |
| `version` | `int` (>= 1) | Optimistic concurrency counter for plan/checklist/drill writes |
| `createdAt` / `updatedAt` | `date` (UTC) | Timestamps |
| `input` | `object` | `title`, `hazard`, `locationId`, `lang`, `household`, `contacts`, `meetingPoint`, `backupMeetingPoint`, `checkIn`, `channel` |
| `input.household` | `object` | `adults`, `children`, `olderAdults`, `mobilitySupport`, `medicationReminder`, `pets` |
| `input.contacts[]` | `array` | Max 25; each `{name, role, phone, isPrimary}` |
| `guide` | `object \| array \| string` | Preparedness guide content |
| `summary` | `string \| object` | Plan summary |
| `summaryMode` | `string` | E.g., `grounded`, `fallback`, `template` |
| `checklist[]` | `array` | Max 500; each `{id, label, note, category, done, sourceIds}` |
| `communication` | `object` | Family communication preferences |
| `messages[]` | `array` | Max 500; sanitized non-private display messages |
| `doneCount` / `totalCount` | `int` | Always recalculated server-side from `checklist` |
| `inventory[]` | `array` | Max 200; each `{itemId, version, ownedUnits, neededUnits, unitPricePaise, priority, expiryDate}` |
| `drillRuns[]` | `array` | Max **50**; each `{id, planVersion, createdAt, scenarios, checks, gaps, total}` |

### Drill History Retention Policy

Each plan embeds at most **50** saved family drill records (`MAX_DRILL_RUNS = 50`). When a new drill is added via `add_drill()`, MongoDB atomically executes:

```json
{ "$push": { "drillRuns": { "$each": [run], "$position": 0, "$slice": 50 } } }
```

This keeps drill records ordered **newest-first** and drops the oldest entry once count exceeds 50, bounding document size safely well below MongoDB's 16 MB BSON limit.

### Inventory Versioning Policy

Each embedded inventory item maintains its own `version` counter (independent of `plans.version`) so concurrent kit updates do not cause false conflicts against checklist toggles or plan edits.

## 3. Managed Indexes

| Collection | Index Name | Keys | Options |
| --- | --- | --- | --- |
| `users` | `uniq_users_email_normalized` | `{ emailNormalized: 1 }` | `unique: true` |
| `users` | `idx_users_created_at` | `{ createdAt: -1 }` | — |
| `sessions` | `ttl_sessions_expires_at` | `{ expiresAt: 1 }` | `expireAfterSeconds: 0` |
| `sessions` | `idx_sessions_user_id` | `{ userId: 1 }` | — |
| `plans` | `idx_plans_owner_updated` | `{ ownerId: 1, updatedAt: -1, _id: -1 }` | Covers paginated history |
| `plans` | `idx_plans_owner_hazard` | `{ ownerId: 1, "input.hazard": 1 }` | — |
| `plans` | `idx_plans_owner_inventory_item` | `{ ownerId: 1, "inventory.itemId": 1 }` | — |
| `plans` | `idx_plans_owner_drill_id` | `{ ownerId: 1, "drillRuns.id": 1 }` | — |

## 4. Security Rules Enforced

1. **Strict ownership scoping**: Every plan, checklist, inventory, and drill query filters by `ownerId`. Cross-user access returns `None` (`get_*`) or `StoreError("NOT_FOUND")` (mutations / `list_*` / `budget_snapshot`) so record existence is never leaked.
2. **Optimistic concurrency**: `replace_plan`, `set_done`, `delete_plan`, and `add_drill` require matching `plans.version`; `put_inventory` (update) and `delete_inventory` require matching `inventory.version`. Stale writes raise `StoreError("CONFLICT", ..., details={"currentVersion": ...})`.
3. **Atomic updates**: Checklist toggles use a single MongoDB aggregation-pipeline update to update the item and recompute `doneCount`/`totalCount` atomically.
4. **Prohibited data guard**: `validators.py` recursively rejects binary data (`bytes`/`bytearray`) and keys linked to plaintext passwords, API keys, raw uploads/documents, photographs, voice recordings, QR card contents, and private AI prompts.
5. **Credential-safe logging**: `DatabaseSettings.__repr__()` and `safe_uri()` redact MongoDB usernames, passwords, and query strings.

## 5. Backend Integration Guide (FastAPI)

Install the package from the repository root:

```powershell
python -m pip install -e ./database
```

Open one shared store during FastAPI lifespan startup and close it on shutdown:

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from saathi_db import open_store, StoreError

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = open_store(None)  # reads MONGODB_URI / MONGODB_DB from env or .env
    try:
        yield
    finally:
        app.state.store.close()

app = FastAPI(lifespan=lifespan)
```

`open_store(settings)` also accepts a `DatabaseSettings` object, a dict (`{"MONGODB_URI": ..., "MONGODB_DB": ...}` or lowercase keys), or any FastAPI Pydantic Settings object with `mongodb_uri`/`mongodb_db` attributes.

### Exact Store Interface

| Method | Return | Errors |
| --- | --- | --- |
| `create_user(email, password_hash)` | `dict` | `DUPLICATE`, `INVALID`, `UNAVAILABLE` |
| `find_user(email)` | `dict \| None` | `INVALID`, `UNAVAILABLE` |
| `get_user(user_id)` | `dict \| None` | `INVALID`, `UNAVAILABLE` |
| `put_session(token_hash, session)` | `dict` | `DUPLICATE`, `INVALID`, `UNAVAILABLE` |
| `get_session(token_hash)` | `dict \| None` | `INVALID`, `UNAVAILABLE` |
| `delete_session(token_hash)` | `bool` | `INVALID`, `UNAVAILABLE` |
| `create_plan(owner_id, plan)` | `dict` | `INVALID`, `UNAVAILABLE` |
| `get_plan(owner_id, plan_id)` | `dict \| None` | `INVALID`, `UNAVAILABLE` |
| `list_plans(owner_id, page=1, size=20)` | `dict` (`items`, `page`, `size`, `total`, `totalPages`, `hasNext`) | `INVALID`, `UNAVAILABLE` |
| `replace_plan(owner_id, plan_id, version, replacement)` | `dict` | `NOT_FOUND`, `CONFLICT`, `INVALID`, `UNAVAILABLE` |
| `set_done(owner_id, plan_id, version, item_id, done)` | `dict` | `NOT_FOUND`, `CONFLICT`, `INVALID`, `UNAVAILABLE` |
| `delete_plan(owner_id, plan_id, version)` | `dict` | `NOT_FOUND`, `CONFLICT`, `INVALID`, `UNAVAILABLE` |
| `list_inventory(owner_id, plan_id)` | `list[dict]` | `NOT_FOUND`, `INVALID`, `UNAVAILABLE` |
| `put_inventory(owner_id, plan_id, item_id, payload)` | `dict` | `NOT_FOUND`, `CONFLICT`, `INVALID`, `UNAVAILABLE` |
| `delete_inventory(owner_id, plan_id, item_id, version)` | `dict` | `NOT_FOUND`, `CONFLICT`, `INVALID`, `UNAVAILABLE` |
| `budget_snapshot(owner_id, plan_id)` | `dict` (all money in integer paise) | `NOT_FOUND`, `INVALID`, `UNAVAILABLE` |
| `add_drill(owner_id, plan_id, version, run)` | `dict` | `NOT_FOUND`, `CONFLICT`, `DUPLICATE`, `INVALID`, `UNAVAILABLE` |
| `list_drills(owner_id, plan_id, size=50)` | `list[dict]` | `NOT_FOUND`, `INVALID`, `UNAVAILABLE` |
| `get_drill(owner_id, plan_id, drill_id)` | `dict \| None` | `INVALID`, `UNAVAILABLE` |
| `delete_drill(owner_id, plan_id, drill_id)` | `dict` | `NOT_FOUND`, `INVALID`, `UNAVAILABLE` |
| `health()` | `dict` (`status`: `"ok"` or `"unavailable"`) | *(never raises on outage)* |
| `close()` | `None` | *(idempotent)* |

### Recommended HTTP Mapping for `StoreError`

| `StoreError.code` | HTTP Status |
| --- | --- |
| `NOT_FOUND` | `404 Not Found` |
| `CONFLICT` | `409 Conflict` |
| `DUPLICATE` | `409 Conflict` |
| `INVALID` | `422 Unprocessable Entity` |
| `UNAVAILABLE` | `503 Service Unavailable` |

## 6. Environment Variables

See [`.env.example`](../.env.example) for the complete list of documented environment variables. Database-specific optional tuning variables:

- `MONGODB_URI` (default `mongodb://127.0.0.1:27017`)
- `MONGODB_DB` (default `saathi`)
- `MONGODB_APP_NAME` (default `saathi-db`)
- `MONGODB_SERVER_SELECTION_TIMEOUT_MS` (default `5000`)
- `MONGODB_CONNECT_TIMEOUT_MS` (default `5000`)
- `MONGODB_SOCKET_TIMEOUT_MS` (default `10000`)
- `MONGODB_MAX_POOL_SIZE` (default `50`)
- `MONGODB_MIN_POOL_SIZE` (default `0`)
- `MONGODB_MAX_IDLE_TIME_MS` (default `60000`)

## 7. Local Execution & Initialization

1. Copy `.env.example` to `.env`.
2. Start local MongoDB (`mongod`) listening on `127.0.0.1:27017`.
3. Install `saathi_db`:
   ```powershell
   python -m pip install -e ./database[dev]
   ```
4. Initialize collections, `$jsonSchema` validators, and indexes:
   ```powershell
   python -m saathi_db.init_db
   ```
   Or using helper script:
   ```powershell
   .\scripts\init_db.ps1
   ```

## 8. MongoDB Atlas Configuration

1. Create a cluster in MongoDB Atlas (M0 free tier works for development/demos).
2. Create a database user with `readWrite` permission on the `saathi` database (and `dbAdmin` if running `init_db` to apply `collMod` validators).
3. Configure Network Access (IP allowlist) for your laptop IP / Render egress IPs.
4. Copy the SRV connection string into your local `.env` (never commit it):
   ```env
   MONGODB_URI=mongodb+srv://<username>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority
   MONGODB_DB=saathi
   ```
5. Run `python -m saathi_db.init_db` once against Atlas.

## 9. MongoDB Compass Verification

1. Open MongoDB Compass and connect using your `MONGODB_URI` (local `mongodb://127.0.0.1:27017` or Atlas SRV URI).
2. Expand the **`saathi`** database and confirm collections exist:
   - `users`
   - `sessions`
   - `plans`
3. Open each collection's **Indexes** tab and verify:
   - `users`: `uniq_users_email_normalized` (`Unique`), `idx_users_created_at`
   - `sessions`: `ttl_sessions_expires_at` (`TTL: 0`), `idx_sessions_user_id`
   - `plans`: `idx_plans_owner_updated`, `idx_plans_owner_hazard`, `idx_plans_owner_inventory_item`, `idx_plans_owner_drill_id`
4. Open each collection's **Validation** tab and confirm strict `$jsonSchema` rules are active (`Validation Action: Error`, `Validation Level: Strict`).

## 10. Testing Commands

```powershell
# All tests (live MongoDB tests auto-skip if mongod is unreachable)
python -m pytest database/tests -v

# Unit tests only
python -m pytest database/tests/test_settings_and_validators.py database/tests/test_store_unit.py -v

# Force live MongoDB integration tests (fail instead of skip if unreachable)
$env:SAATHI_REQUIRE_MONGO = "1"
$env:TEST_MONGODB_URI = "mongodb://127.0.0.1:27017"
python -m pytest database/tests/test_mongodb_integration.py -v
```
