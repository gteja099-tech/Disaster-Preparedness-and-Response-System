# Saathi Backend API

FastAPI backend for **Saathi**, an AI-powered disaster preparedness and response assistant.

## Structure

```text
backend/
  saathi_api/
    main.py            # FastAPI app & create_app(store=None, engine=None)
    settings.py        # Environment configuration (SAATHI_* prefix)
    dependencies.py    # DI providers (store, engine, catalog, auth, CSRF)
    security.py        # Argon2id hashing, token hashing, rate limiter
    exceptions.py      # Standardized JSON error responses
    metrics.py         # Prometheus metrics & exposition
    routers/           # Modular API routers
    schemas/           # Pydantic v2 camelCase schemas
    services/          # Catalog, alerts, planning, uploads, chat, executor
    middleware/        # Request ID, security headers, rate limiting, auth
    utils/             # UTC timestamps & PII redaction
  tests/               # Pytest + TestClient suite & in-memory doubles
  pyproject.toml
  README.md
```

## Quickstart (Local)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m uvicorn saathi_api.main:app --host 127.0.0.1 --port 8000
```

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Environment Variables (`SAATHI_*`)

| Variable | Default | Description |
|---|---|---|
| `SAATHI_ENVIRONMENT` | `development` | `development`, `staging`, `production`, or `test` |
| `SAATHI_CORS_ORIGINS` | `["http://localhost:5173", ...]` | Allowed frontend origins |
| `SAATHI_COOKIE_SECURE` | `false` (auto `true` in `production`) | `Secure` flag on session/CSRF cookies |
| `SAATHI_METRICS_TOKEN` | `saathi-metrics-secret` | Bearer token for `GET /metrics` |
| `SAATHI_CATALOG_PATH` | `../ai-features/content/release/catalog.v1.json` | Path to official content catalog |
| `SAATHI_ALERTS_PROVIDER_URL` | `None` | Authorized official alerts JSON feed URL |
| `SAATHI_ALERTS_API_KEY` | `None` | Bearer key for alerts provider |
| `SAATHI_MAX_WORKER_THREADS` | `8` | Bounded thread pool limit for sync DB/AI calls |

## Render Deployment

- **Root Directory**: `backend`
- **Build Command**: `pip install .` (plus sibling `database/` and `ai-features/` packages when integrated)
- **Start Command**: `python -m uvicorn saathi_api.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/health`
- Set `SAATHI_ENVIRONMENT=production` so `Secure` cookies and HSTS headers are enabled.

## Integration Notes

- **Database (`saathi_db`)**: Exposes `open_store()` returning a repository implementing `create_user`, `find_user`, `get_user`, `put_session`, `get_session`, `delete_session`, `create_plan`, `get_plan`, `list_plans`, `replace_plan`, `set_done`, `delete_plan`, `list_inventory`, `put_inventory`, `delete_inventory`, `budget_snapshot`, `add_drill`, `list_drills`, `get_drill`, `delete_drill`, `health`, and `close`.
- **AI (`saathi_ai`)**: Exposes `build_engine()` returning an engine implementing `answer`, `organize`, `check_claim`, `coach`, `simplify`, `scan`, `health`, and `close`.
- **Frontend**: Fetch `GET /auth/csrf` first with `credentials: "include"`, then send `X-CSRF-Token` on all `POST`, `PUT`, `PATCH`, and `DELETE` requests.
