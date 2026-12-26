# SAATHI — AI-Powered Disaster Preparedness and Response Assistant

Saathi is a source-grounded disaster preparedness and response assistant built for floods, cyclones, earthquakes, fires, landslides, and severe storms in India. It combines verified official disaster guidance (NDMA, IMD, NIDM, IRCS, MHA/ERSS, APSDMA, GVMC, Telangana Fire & GHMC) with Retrieval-Augmented Generation (RAG), personalized family planning, interactive drills, emergency supply inventory & INR budgeting, misinformation checking, PDF simplification, and offline public guides.

> **Important safety notice:** Saathi does **not** replace official disaster warnings, emergency response services, or professional medical advice. In immediate danger, dial **112** (ERSS), **101** (Fire), **108** (Ambulance), or **1077** (District Disaster Control Room).

## Problem Statement

During natural disasters such as floods, cyclones, earthquakes, landslides, fires, and severe storms, households often lack immediate access to reliable preparedness information, clear evacuation steps, essential supply lists, and verified emergency contacts. Saathi addresses this gap with verified educational guidance, personalized family plans, and source-cited Q&A—while keeping emergency access available without login.

## Architecture & Team Modules

| Module | Directory | Stack | Responsibilities |
| --- | --- | --- | --- |
| Frontend | `frontend/` | React 19, TypeScript, Vite 6, Tailwind CSS 4, Vitest, PWA | Premium editorial UI, guides, 5-step plan wizard, checklist, contacts, AI chat, drills, inventory & budget, kit scanner, claim checker, PDF simplifier, QR card, offline public guides |
| Backend | `backend/` | Python 3.12, FastAPI, Uvicorn, Pydantic v2, Argon2id, Prometheus | Auth/CSRF sessions, REST APIs, catalog normalization, safety gating, PII redaction, upload validation, AI orchestration, alerts adapter, metrics |
| AI Engine | `ai-features/` | `saathi_ai`, FAISS, Hugging Face `sentence-transformers`, Groq Cloud, Langfuse | Verified release catalog (10 guides, 107 facts, 44 supplies, 16 approved sources), dense + lexical retrieval, citation validation, claim checking, PDF simplification, optional kit scanning |
| Database & Ops | `database/`, `monitoring/`, `scripts/`, `integration-tests/` | MongoDB, PyMongo, `$jsonSchema`, Prometheus, Grafana | Repository layer (`users`, `sessions`, `plans` with embedded checklist/inventory/drills), strict validation, TTL & unique indexes, observability, one-command startup |

## Requirements

- **Python** 3.11 or 3.12 (verified with Python 3.12.5 in `.venv`)
- **Node.js** 20+ and npm (verified with Node v24.18.0, npm 11.16.0)
- **MongoDB** Community Server (`mongodb://127.0.0.1:27017`) or MongoDB Atlas URI
- Optional: **Groq Cloud API key** for LLM-generated RAG answers
- Optional: **Docker** for Prometheus + Grafana (`monitoring/docker-compose.yml`)

## Quick Start (Windows PowerShell 5.1)

```powershell
# 1. One-time setup (creates .venv, installs editable Python packages & npm ci)
.\scripts\setup.ps1

# 2. Start FastAPI backend + Vite React frontend
.\scripts\start.ps1

# 3. Stop only Saathi-owned processes
.\scripts\stop.ps1
```

### Local URLs

- **Frontend:** http://localhost:5173
- **Backend API:** http://127.0.0.1:8000
- **Swagger UI:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/health

The Vite dev server proxies `/api/v1/*` to `http://127.0.0.1:8000/*` (stripping `/api/v1` exactly once).

## Environment Configuration

Copy `.env.example` to `.env` (never commit `.env`). Key variables:

- `MONGODB_URI`, `MONGODB_DB` (default `mongodb://127.0.0.1:27017`, `saathi`)
- `SAATHI_ENVIRONMENT`, `SAATHI_CORS_ORIGINS`, `SAATHI_METRICS_TOKEN`
- `SAATHI_ALERTS_PROVIDER_URL`, `SAATHI_ALERTS_API_KEY` (optional live alerts feed)
- `SAATHI_CATALOG_PATH`, `SAATHI_SOURCE_REGISTRY_PATH`, `SAATHI_INDEX_DIR`
- `SAATHI_EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
- `SAATHI_ENABLE_EMBEDDINGS=true`
- `ENABLE_GROQ=false`, `GROQ_API_KEY=`, `GROQ_MODEL=qwen/qwen3.8-27b`
- `LANGFUSE_ENABLED=false`, `LANGFUSE_PUBLIC_KEY=`, `LANGFUSE_SECRET_KEY=`, `LANGFUSE_BASE_URL`
- `SAATHI_ENABLE_OCR=false`, `SAATHI_ENABLE_VISION=false`, `SAATHI_VISION_MODEL=`

Frontend flags in `frontend/.env`:

- `VITE_API_PROXY_TARGET=http://127.0.0.1:8000`
- `VITE_DRILL_HISTORY=true`
- `VITE_DRILL_COACH=true`
- `VITE_ENABLE_DEV_MOCK=false`

## MongoDB Setup

Start MongoDB locally on `127.0.0.1:27017` (or set `MONGODB_URI` to Atlas), then run:

```powershell
.\.venv\Scripts\python.exe -m saathi_db.init_db --env-file .env
```

This idempotently creates/updates `users`, `sessions`, and `plans` collections with strict `$jsonSchema` validation and indexes (`uniq_users_email_normalized`, `ttl_sessions_expires_at`, `idx_plans_owner_updated`, etc.).

## Dense Embeddings & FAISS Index Setup

After installing CPU PyTorch and `sentence-transformers`:

```powershell
.\.venv\Scripts\python.exe -m saathi_ai.build_index --download-model
```

If embedding weights are absent, Saathi automatically falls back to deterministic lexical retrieval.

## Running Tests

Run everything in one command:

```powershell
.\scripts\test.ps1
```

Or run individually:

```powershell
# Frontend
npm run --prefix frontend typecheck
npm run --prefix frontend test
npm run --prefix frontend build

# Backend (16 tests)
Push-Location backend; ..\.venv\Scripts\python.exe -m pytest -ra; Pop-Location

# Database (25 unit tests + 7 live MongoDB tests when MongoDB is reachable)
Push-Location database; ..\.venv\Scripts\python.exe -m pytest -ra; Pop-Location

# AI unit tests & 42-question evaluation
Push-Location ai-features; ..\.venv\Scripts\python.exe -m pytest -ra; ..\.venv\Scripts\python.exe -m saathi_ai.evaluate; Pop-Location

# Cross-module integration tests (real saathi_api + saathi_db + saathi_ai)
.\.venv\Scripts\python.exe -m pytest integration-tests/test_end_to_end_integration.py -ra
```

## Troubleshooting & Known Limitations

- **MongoDB unavailable locally:** If `mongod` is not installed or running, `/health` reports `database: "unavailable"` and auth/plan endpoints return `503`. Start MongoDB Community Server or set `MONGODB_URI` to Atlas.
- **Groq API key missing:** `ENABLE_GROQ=false` keeps the assistant in verified local **extractive** mode (never mislabeled as Generative AI).
- **Live alerts provider unconfigured:** `/alerts` honestly returns `status: "unavailable"` with official NDMA/IMD links instead of fabricated alerts.
- **Local vision model unconfigured:** `/plans/{id}/kit-scan` strips EXIF metadata, returns `VISION_UNAVAILABLE`, and never auto-completes checklist items.
- **Hindi & Telugu release guidance:** Approved release content is currently English (`en`); draft Hindi/Telugu translations stay excluded from official guidance with transparent fallback notices.

## Suggested Hackathon Demo Flow

1. Open http://localhost:5173 — show the editorial landing page, emergency access (112/1077/108/101), and public disaster guides without login.
2. Register a family account (e.g., Visakhapatnam) and generate a **Cyclone** plan for **3 adults + 1 child** — show personalized summary, supply checklist, and contacts.
3. Mark checklist items complete, refresh, and demonstrate persistence and versioned updates.
4. Open **AI Assistant**: test an urgent query (`trapped in rising water`), a supported cyclone question (with source citations), and an unsupported question (honest abstention).
5. Open **Misinformation Checker** and verify a safety myth (`Rubber shoes protect against lightning` -> `contradicted` with official evidence).
6. Run **Family Practice & Drill** with multiple scenarios and view AI Coach reflection questions.
7. Configure **Inventory & Budget** in INR (showing unknown price vs ₹0) and download the privacy-safe HTML emergency plan.
