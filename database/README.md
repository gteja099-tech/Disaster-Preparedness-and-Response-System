# `saathi_db` — Saathi MongoDB Database Package

Importable, synchronous PyMongo database layer for **Saathi — AI-Powered Disaster Preparedness and Response Assistant**.

## Install

```powershell
python -m pip install -e ./database[dev]
```

## Initialize Database

```powershell
python -m saathi_db.init_db
```

Health check only (no schema or index changes):

```powershell
python -m saathi_db.init_db --check-only
```

## Run Tests

```powershell
# Run all tests (unit tests always run; MongoDB integration tests run when MongoDB is reachable)
python -m pytest database/tests -v

# Require live MongoDB (fail instead of skip if unreachable)
$env:SAATHI_REQUIRE_MONGO = "1"
python -m pytest database/tests -v
```

## Usage

```python
from saathi_db import open_store, StoreError

store = open_store(None)  # Loads MONGODB_URI and MONGODB_DB from environment / .env
try:
    print(store.health())
finally:
    store.close()
```

For full schema definitions, indexes, retention policy, Atlas setup, Compass verification, and backend integration guidelines, see [docs/database-architecture.md](../docs/database-architecture.md).
