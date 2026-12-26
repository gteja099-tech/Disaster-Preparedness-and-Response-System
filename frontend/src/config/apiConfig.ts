/**
 * Centralized API and WebSocket URL configuration for local dev and production.
 *
 * Local development:
 *   VITE_API_BASE_URL unset -> '/api/v1' (proxied by Vite to http://127.0.0.1:8000)
 *   VITE_WS_BASE_URL  unset -> ws(s)://<window.location.host>/api/v1/ws/...
 *
 * Production (Vercel + Render):
 *   VITE_API_BASE_URL=/api/v1                  (same-origin Vercel rewrite -> Render)
 *   VITE_WS_BASE_URL=wss://<render-service>    (direct WSS to Render with short-lived ticket)
 */

export const API_BASE_URL: string = (
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1'
).replace(/\/+$/, '');

export const WS_BASE_URL: string = (
  (import.meta.env.VITE_WS_BASE_URL as string | undefined) || ''
).replace(/\/+$/, '');

export function buildApiUrl(path: string): string {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${normalized}`;
}

export function buildWsUrl(wsPath: string, ticket?: string | null): string {
  const normalized = wsPath.startsWith('/') ? wsPath : `/${wsPath}`;
  let base: string;
  if (WS_BASE_URL) {
    base = `${WS_BASE_URL}${normalized}`;
  } else {
    const proto =
      typeof window !== 'undefined' && window.location.protocol === 'https:'
        ? 'wss:'
        : 'ws:';
    const host =
      typeof window !== 'undefined' ? window.location.host : 'localhost:5173';
    base = `${proto}//${host}${API_BASE_URL}${normalized}`;
  }
  if (ticket) {
    const sep = base.includes('?') ? '&' : '?';
    return `${base}${sep}ticket=${encodeURIComponent(ticket)}`;
  }
  return base;
}

export function isCrossOriginWs(): boolean {
  return Boolean(WS_BASE_URL);
}
