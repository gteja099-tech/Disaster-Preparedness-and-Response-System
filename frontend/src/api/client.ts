import type {
  ApiErrorBody,
  AuthUser,
  BudgetResponse,
  ChatRequest,
  ChatResponse,
  ClaimCheckResponse,
  CreatePlanPayload,
  CsrfTokenResponse,
  DocSimplifyResponse,
  DrillCoachResponse,
  DrillRunResponse,
  GuideContent,
  Hazard,
  HealthResponse,
  HelplineEntry,
  InventoryItem,
  InventoryListResponse,
  KitScanResponse,
  Lang,
  LocationId,
  LocationInfo,
  OfficialAlert,
  Plan,
  PlanInput,
  ScenarioKey,
} from '../types/api';

import { API_BASE_URL } from '../config/apiConfig';

const API_BASE = API_BASE_URL;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fieldErrors: Record<string, string>;
  readonly requestId?: string;

  constructor(status: number, body: Partial<ApiErrorBody>, fallbackMessage: string) {
    super(body.message || fallbackMessage);
    this.name = 'ApiError';
    this.status = status;
    this.code = body.code || `HTTP_${status}`;
    this.fieldErrors = body.fieldErrors || {};
    this.requestId = body.requestId;
  }
}

let cachedCsrf: CsrfTokenResponse | null = null;
let csrfInFlight: Promise<CsrfTokenResponse> | null = null;

export function clearCsrfCache(): void {
  cachedCsrf = null;
  csrfInFlight = null;
}

export async function fetchCsrfToken(force = false): Promise<CsrfTokenResponse> {
  if (cachedCsrf && !force) return cachedCsrf;
  if (csrfInFlight && !force) return csrfInFlight;
  csrfInFlight = (async () => {
    const res = await fetch(`${API_BASE}/auth/csrf`, {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' },
      cache: 'no-store',
    });
    if (!res.ok) {
      throw await parseError(res, 'Could not retrieve security token.');
    }
    const data = (await res.json()) as CsrfTokenResponse;
    cachedCsrf = data;
    return data;
  })();
  try {
    return await csrfInFlight;
  } finally {
    csrfInFlight = null;
  }
}

async function parseError(res: Response, fallback: string): Promise<ApiError> {
  try {
    const text = await res.text();
    if (text) {
      const json = JSON.parse(text) as Partial<ApiErrorBody>;
      return new ApiError(res.status, json, fallback);
    }
  } catch {
    // Non-JSON error body
  }
  return new ApiError(res.status, { code: `HTTP_${res.status}` }, fallback);
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  formData?: FormData;
  signal?: AbortSignal;
  needsCsrf?: boolean;
  retryOn403Csrf?: boolean;
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const method = opts.method ?? 'GET';
  const isMutation = method !== 'GET';
  const needsCsrf = opts.needsCsrf ?? isMutation;
  const headers = new Headers({ Accept: 'application/json' });

  if (needsCsrf) {
    try {
      const csrf = await fetchCsrfToken();
      headers.set(csrf.headerName, csrf.token);
    } catch (err) {
      // Surface CSRF failure honestly instead of silently dropping header
      throw err;
    }
  }

  let body: BodyInit | undefined;
  if (opts.formData) {
    body = opts.formData;
  } else if (opts.body !== undefined) {
    headers.set('Content-Type', 'application/json');
    body = JSON.stringify(opts.body);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    credentials: 'include',
    headers,
    body,
    signal: opts.signal,
    cache: 'no-store',
  });

  if (res.status === 403 && needsCsrf && opts.retryOn403Csrf !== false) {
    clearCsrfCache();
    return request<T>(path, { ...opts, retryOn403Csrf: false });
  }

  if (!res.ok) {
    throw await parseError(res, `Request failed (${res.status}).`);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

export const api = {
  // Health
  getHealth: (signal?: AbortSignal) => request<HealthResponse>('/health', { signal }),

  // Auth
  getMe: (signal?: AbortSignal) => request<AuthUser>('/auth/me', { signal }),
  register: async (payload: { name: string; email: string; password: string }) => {
    const user = await request<AuthUser>('/auth/register', {
      method: 'POST',
      body: payload,
    });
    clearCsrfCache();
    await fetchCsrfToken(true).catch(() => undefined);
    return user;
  },
  login: async (email: string, password: string) => {
    const user = await request<AuthUser>('/auth/login', {
      method: 'POST',
      body: { email, password },
    });
    clearCsrfCache();
    await fetchCsrfToken(true).catch(() => undefined);
    return user;
  },
  logout: async () => {
    await request<void>('/auth/logout', { method: 'POST' });
    clearCsrfCache();
  },

  // Public catalog
  getLocations: (signal?: AbortSignal) =>
    request<{ items: LocationInfo[] }>('/locations', { signal }),
  getGuide: (hazard: Hazard, locationId: LocationId, lang: Lang, signal?: AbortSignal) =>
    request<GuideContent>(
      `/guides?hazard=${encodeURIComponent(hazard)}&locationId=${encodeURIComponent(locationId)}&lang=${encodeURIComponent(lang)}`,
      { signal }
    ),
  getHelplines: (locationId: LocationId, lang: Lang, signal?: AbortSignal) =>
    request<{ items: HelplineEntry[] }>(
      `/helplines?locationId=${encodeURIComponent(locationId)}&lang=${encodeURIComponent(lang)}`,
      { signal }
    ),
  getAlerts: (locationId: LocationId, signal?: AbortSignal) =>
    request<{
      items: OfficialAlert[];
      status?: string;
      notice?: string;
      officialUrl?: string;
    }>(
      `/alerts?locationId=${encodeURIComponent(locationId)}`,
      { signal }
    ),

  // Plans CRUD
  createPlan: (payload: CreatePlanPayload, signal?: AbortSignal) =>
    request<Plan>('/plans', { method: 'POST', body: payload, signal }),
  listPlans: (signal?: AbortSignal) => request<{ items: Plan[] }>('/plans', { signal }),
  getPlan: (id: string, signal?: AbortSignal) =>
    request<Plan>(`/plans/${encodeURIComponent(id)}`, { signal }),
  updatePlan: (id: string, version: number, input: PlanInput, confirmReset = false, signal?: AbortSignal) =>
    request<Plan>(`/plans/${encodeURIComponent(id)}`, {
      method: 'PUT',
      body: { version, input, confirmReset },
      signal,
    }),
  deletePlan: (id: string, signal?: AbortSignal) =>
    request<void>(`/plans/${encodeURIComponent(id)}`, { method: 'DELETE', signal }),
  patchChecklistItem: (
    planId: string,
    itemId: string,
    version: number,
    done: boolean,
    signal?: AbortSignal
  ) =>
    request<Plan>(
      `/plans/${encodeURIComponent(planId)}/checklist/${encodeURIComponent(itemId)}`,
      {
        method: 'PATCH',
        body: { version, done },
        signal,
      }
    ),

  // Drills & Coach
  saveDrillRun: (
    planId: string,
    payload: { version: number; scenarios: ScenarioKey[]; offlineAgreed: boolean },
    signal?: AbortSignal
  ) =>
    request<DrillRunResponse>(`/plans/${encodeURIComponent(planId)}/drills`, {
      method: 'POST',
      body: payload,
      signal,
    }),
  listDrillRuns: (planId: string, size = 5, signal?: AbortSignal) =>
    request<{ items: DrillRunResponse[] }>(
      `/plans/${encodeURIComponent(planId)}/drills?size=${encodeURIComponent(String(size))}`,
      { signal }
    ),
  deleteDrillRun: (planId: string, drillId: string, signal?: AbortSignal) =>
    request<void>(
      `/plans/${encodeURIComponent(planId)}/drills/${encodeURIComponent(drillId)}`,
      { method: 'DELETE', signal }
    ),
  getDrillCoach: (planId: string, drillId: string, lang: Lang, signal?: AbortSignal) =>
    request<DrillCoachResponse>(
      `/plans/${encodeURIComponent(planId)}/drills/${encodeURIComponent(drillId)}/coach?lang=${encodeURIComponent(lang)}`,
      { signal }
    ),

  // Evidence, Vision & Document Simplifier
  scanKit: (
    planId: string,
    file: Blob,
    filename: string,
    version: number,
    lang: Lang,
    signal?: AbortSignal
  ) => {
    const fd = new FormData();
    fd.append('file', file, filename);
    fd.append('version', String(version));
    fd.append('lang', lang);
    return request<KitScanResponse>(`/plans/${encodeURIComponent(planId)}/kit-scan`, {
      method: 'POST',
      formData: fd,
      signal,
    });
  },
  checkClaim: (
    payload: { claim: string; hazard: Hazard; locationId: LocationId; lang: Lang },
    signal?: AbortSignal
  ) =>
    request<ClaimCheckResponse>('/claims/check', {
      method: 'POST',
      body: payload,
      signal,
    }),
  // Uses POST /upload per FastAPI contract
  simplifyDocument: (file: File, lang: Lang, consent = true, signal?: AbortSignal) => {
    const fd = new FormData();
    fd.append('file', file, file.name);
    fd.append('lang', lang);
    fd.append('consent', consent ? 'true' : 'false');
    return request<DocSimplifyResponse>('/upload', {
      method: 'POST',
      formData: fd,
      signal,
    });
  },

  // AI Assistant
  chat: (payload: ChatRequest, signal?: AbortSignal) =>
    request<ChatResponse>('/chat', {
      method: 'POST',
      body: payload,
      signal,
    }),

  // Inventory & Budget
  getInventory: (planId: string, signal?: AbortSignal) =>
    request<InventoryListResponse>(`/plans/${encodeURIComponent(planId)}/inventory`, {
      signal,
    }),
  putInventoryItem: (
    planId: string,
    itemId: string,
    payload: Omit<InventoryItem, 'itemId'>,
    signal?: AbortSignal
  ) =>
    request<InventoryItem>(
      `/plans/${encodeURIComponent(planId)}/inventory/${encodeURIComponent(itemId)}`,
      { method: 'PUT', body: payload, signal }
    ),
  deleteInventoryItem: (
    planId: string,
    itemId: string,
    version: number,
    signal?: AbortSignal
  ) =>
    request<void>(
      `/plans/${encodeURIComponent(planId)}/inventory/${encodeURIComponent(itemId)}?version=${encodeURIComponent(String(version))}`,
      { method: 'DELETE', signal }
    ),
  calculateBudget: (planId: string, budgetPaise: number, signal?: AbortSignal) =>
    request<BudgetResponse>(`/plans/${encodeURIComponent(planId)}/budget`, {
      method: 'POST',
      body: { budgetPaise },
      signal,
    }),
};

export function describeApiError(err: unknown): string {
  if (err instanceof ApiError) {
    switch (err.status) {
      case 401:
        return 'Please sign in to continue.';
      case 403:
        return 'Security token expired or permission denied. Please retry.';
      case 404:
        return 'The requested record was not found or belongs to another account.';
      case 409:
        return 'This record was updated elsewhere. Latest values loaded so you can reconcile.';
      case 413:
        return 'The uploaded file exceeds the allowed size limit.';
      case 415:
        return 'Unsupported file format.';
      case 422:
        return err.message || 'The input or file could not be processed reliably.';
      case 429:
        return 'Too many requests. Please pause briefly and try again.';
      case 502:
      case 503:
      case 504:
        return err.message || 'The backend service is temporarily unavailable.';
      default:
        return err.message;
    }
  }
  if (err instanceof DOMException && err.name === 'AbortError') {
    return 'Request cancelled.';
  }
  if (err instanceof TypeError) {
    return 'Unable to reach the backend at /api/v1. Confirm FastAPI is running on port 8000 or switch to offline guides.';
  }
  return err instanceof Error ? err.message : 'Unexpected error.';
}
