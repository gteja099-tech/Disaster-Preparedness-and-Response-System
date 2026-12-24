# Saathi — Frontend (`frontend/`)

React + TypeScript + Vite frontend for the **Saathi** Disaster Preparedness and Response System on branch `frontend`.

## Stack & Key Libraries
- **Framework**: React 19, TypeScript (strict), Vite 6, React Router 7
- **Styling & Typography**: Tailwind CSS v4 with locally bundled WOFF2 variable fonts (`@fontsource-variable/manrope`, `@fontsource-variable/inter`, `@fontsource-variable/noto-sans-devanagari`, `@fontsource-variable/noto-sans-telugu` — zero external CDN dependency)
- **Forms, Data & Motion**: React Hook Form, Zod, TanStack Query, Motion for React (respects `prefers-reduced-motion`)
- **Offline & Local QR**: Production Service Worker (`public/sw.js`), `qrcode` (local generation, verified with `jsqr` + `pngjs`)
- **Icons & Testing**: Lucide React, Vitest, React Testing Library

## Setup & Commands

```bash
cd frontend
npm install
npm run dev        # Dev server at http://localhost:5173
npm run typecheck  # TypeScript check (tsc --noEmit)
npm test           # Run Vitest + React Testing Library suites
npm run build      # Production build to frontend/dist/
npm run preview    # Preview built app at http://localhost:4173
```

## API Proxy & Environment Configuration

Copy `.env.example` to `.env.local` if you need custom targets or optional flags:

```env
VITE_API_PROXY_TARGET=http://127.0.0.1:8000
VITE_DRILL_HISTORY=false
VITE_DRILL_COACH=false
```

- Every browser request uses a relative **`/api/v1/*`** path with `credentials: 'include'`.
- Vite dev proxy forwards `/api/v1/*` to `http://127.0.0.1:8000` and **strips `/api/v1` exactly once**:
  - `/api/v1/health` → `http://127.0.0.1:8000/health`
  - `/api/v1/chat` → `http://127.0.0.1:8000/chat`
  - `/api/v1/upload` → `http://127.0.0.1:8000/upload`
- The frontend never connects directly to MongoDB, Groq Cloud, FAISS, or private AI services.
- All mutations retrieve `{ token, headerName }` from `GET /api/v1/auth/csrf` and include the named CSRF header automatically (with one automatic refresh on `403`).

## Integration Checklist for Team Leader

Expected FastAPI endpoints (relative to backend root after `/api/v1` strip):
- **Health & Auth**: `GET /health`, `GET /auth/csrf`, `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`
- **Public Catalog**: `GET /locations`, `GET /guides`, `GET /helplines`, `GET /alerts`
- **Plans & Checklist**: `POST /plans`, `GET /plans`, `GET /plans/{id}`, `PUT /plans/{id}`, `DELETE /plans/{id}`, `PATCH /plans/{id}/checklist/{itemId}`
- **Practice (optional behind feature flags)**: `POST /plans/{id}/drills`, `GET /plans/{id}/drills`, `DELETE /plans/{id}/drills/{drillId}`, `GET /plans/{id}/drills/{drillId}/coach`
- **AI & Verification**: `POST /chat`, `POST /upload`, `POST /plans/{id}/kit-scan`, `POST /claims/check`
- **Inventory & Budget**: `GET /plans/{id}/inventory`, `PUT /plans/{id}/inventory/{itemId}`, `DELETE /plans/{id}/inventory/{itemId}`, `POST /plans/{id}/budget`

### Development Preview Mode
When FastAPI is not running yet, `/login` provides explicit **Sample Household A** and **Sample Household B** preview buttons backed by clearly labeled fixtures in `src/fixtures/demoFixtures.ts`. Failed real API calls are **never** silently replaced with fake success responses.

### Production / Vercel Deployment
`vercel.json` includes SPA fallback rewrites (`/(.*) -> /index.html`). In production, configure your reverse proxy or hosting rewrite rule to forward `/api/v1/*` to the backend service while stripping `/api/v1` once.

## Security & Offline Safeguards
- No API keys, database URLs, or secrets exist in `frontend/`.
- `public/sw.js` caches only versioned public assets and explicitly saved public guides/helplines (keyed by `lang|locationId|hazard|revision`). Private routes (`/plans`, `/auth`, `/alerts`, `/chat`, `/claims`, `/documents`, `/upload`) and all non-GET mutations remain strictly **network-only**.
- Private practice drill state, recall answers, and session badges reset on account switch or sign-out.
- HTML plan downloads redact phone numbers and meeting points unless explicitly opted in.
- Emergency QR cards start empty, enforce a strict field allowlist, and warn that any scanner can read their contents.
