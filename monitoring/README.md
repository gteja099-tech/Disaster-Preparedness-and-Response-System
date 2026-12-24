# Saathi Monitoring (Prometheus + Grafana)

This monitoring stack is **optional** for local development. It scrapes the FastAPI `/metrics` endpoint securely using a Bearer token and provides a pre-provisioned Grafana dashboard containing **zero private user data**.

## Expected Metric Names (for the Backend Branch)

| Metric | Type | Labels | Purpose |
| --- | --- | --- | --- |
| `saathi_http_requests_total` | Counter | `method`, `route`, `status` | Request count & error rate |
| `saathi_http_request_duration_seconds` | Histogram | `method`, `route` | p50 / p95 / p99 request latency |
| `saathi_database_up` | Gauge | *(none)* | `1` when MongoDB ping succeeds, `0` otherwise |
| `saathi_ai_up` | Gauge | *(none)* | `1` when Groq/RAG is available, `0` otherwise |
| `saathi_chat_responses_total` | Counter | `mode` | Response mode counts (`grounded`, `fallback`, `template`, etc.) |

> **Privacy Rule**: Never emit emails, user IDs, owner IDs, phone numbers, session tokens, prompts, messages, or uploaded data as Prometheus labels. `prometheus.yml` also drops common sensitive label names via `metric_relabel_configs` as defense in depth.

## Running Locally

1. Create an untracked token file matching `METRICS_TOKEN` in `.env`:
   ```powershell
   Set-Content -Path monitoring/metrics_token -Value "your-local-metrics-token" -NoNewline
   ```
2. Start Prometheus and Grafana:
   ```powershell
   $env:METRICS_TOKEN_FILE = "./metrics_token"
   docker compose -f monitoring/docker-compose.yml up -d
   ```
3. Open:
   - Prometheus: `http://localhost:9090`
   - Grafana: `http://localhost:3000` (default user `admin`, password from `GRAFANA_ADMIN_PASSWORD` or `saathi-local-dev` for local dev only)
4. Stop cleanly:
   ```powershell
   docker compose -f monitoring/docker-compose.yml down
   ```

## Security Notes

- Both services bind only to `127.0.0.1` in local Compose.
- Override `GRAFANA_ADMIN_PASSWORD` before sharing or deploying.
- Never commit `monitoring/metrics_token`.
