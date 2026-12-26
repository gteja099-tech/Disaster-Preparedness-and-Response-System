import { clearCsrfCache, fetchCsrfToken } from './client';
import { API_BASE_URL, buildWsUrl } from '../config/apiConfig';
import type { Hazard, Lang } from '../types/api';

const API_BASE = API_BASE_URL;

async function adminFetch<T>(
  path: string,
  init: RequestInit = {},
  retryCsrf = true
): Promise<T> {
  const method = (init.method || 'GET').toUpperCase();
  const isMutation = !['GET', 'HEAD', 'OPTIONS'].includes(method);
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (isMutation) {
    const csrf = await fetchCsrfToken();
    headers.set(csrf.headerName, csrf.token);
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    method,
    headers,
    credentials: 'include',
    cache: 'no-store',
  });
  if (res.status === 403 && isMutation && retryCsrf) {
    const preview = await res.clone().json().catch(() => ({}));
    if (preview?.code !== 'ADMIN_REQUIRED' && preview?.code !== 'CONSENT_REQUIRED' && preview?.code !== 'NOT_ENROLLED' && preview?.code !== 'FORBIDDEN') {
      clearCsrfCache();
      return adminFetch<T>(path, init, false);
    }
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      (data && (data.message || data.detail?.message || data.detail)) ||
      `Request failed (${res.status})`;
    const err = new Error(typeof msg === 'string' ? msg : JSON.stringify(msg)) as Error & {
      status?: number;
      code?: string;
    };
    err.status = res.status;
    err.code = data?.code;
    throw err;
  }
  return data as T;
}

export type ExerciseStatus = 'draft' | 'scheduled' | 'active' | 'ended' | 'cancelled' | 'expired';
export type ExerciseSeverity = 'low' | 'moderate' | 'high' | 'severe';
export type ExerciseChannel = 'in_app' | 'fcm' | 'demo_sms';
export type ParticipantSafetyStatus = 'safe' | 'help_needed' | 'cannot_move' | 'contact_me';

export interface SimulationExercise {
  id: string;
  name: string;
  hazardType: Hazard;
  locationName: string;
  center: { type: 'Point'; coordinates: [number, number] };
  radiusMeters?: number | null;
  geometry?: { type: string; coordinates: any } | null;
  severity: ExerciseSeverity;
  status: ExerciseStatus;
  startsAt: string;
  expiresAt: string;
  language: Lang;
  channels: ExerciseChannel[];
  precautionSet: string[];
  precautionSources?: Array<{ id: string; publisher: string; title: string; url: string }>;
  label: string;
  isDemo: boolean;
  inviteToken?: string;
  inviteExpiresAt?: string;
  createdAt?: string;
  activatedAt?: string;
  endedAt?: string;
}

export interface AdminDashboardStats {
  activeSimulations: number;
  scheduledSimulations: number;
  enrolledParticipants: number;
  affectedParticipants: number;
  outsideParticipants?: number;
  unknownLocationParticipants?: number;
  pushSubmitted: number;
  pushProviderAccepted: number;
  pushAcknowledged: number;
  pushFailed: number;
  confirmedSafe: number;
  assistanceRequested: number;
  awaitingResponse: number;
  activeSos: number;
}

export interface FcmStatusSummary {
  enabled: boolean;
  configured: boolean;
  status: 'ready' | 'disabled' | 'unconfigured';
  error?: string | null;
  costTier: string;
}

export interface AdminParticipantRow {
  exerciseId: string;
  exerciseName: string;
  userId: string;
  displayName: string;
  consentLocation: boolean;
  consentNotifications: boolean;
  isAffected: boolean;
  matchLevel?: string | null;
  calculatedDistanceMeters?: number | null;
  locationSource?: string | null;
  locationStale?: boolean;
  latestResponse: string;
  respondedAt?: string | null;
}

export interface ExerciseResponseRow {
  id: string;
  exerciseId: string;
  userId: string;
  displayName: string;
  status: ParticipantSafetyStatus;
  note?: string;
  respondedAt: string;
}

export interface ExerciseSosRow {
  id: string;
  exerciseId: string;
  userId: string;
  displayName: string;
  message: string;
  status: 'active' | 'acknowledged' | 'resolved';
  acknowledgedBy?: string | Array<{ userId: string; displayName: string; at?: string }>;
  createdAt: string;
}

export interface PushNotificationRow {
  id: string;
  dedupeKey: string;
  userId: string;
  exerciseId?: string | null;
  title: string;
  body: string;
  lang: string;
  status: 'queued' | 'submitted' | 'provider_accepted' | 'device_acknowledged' | 'opened' | 'failed';
  providerMessageId?: string | null;
  lastError?: string | null;
  createdAt: string;
  updatedAt?: string;
}

export interface AdminAuditRow {
  id: string;
  actorId?: string;
  actorEmail?: string;
  adminId?: string;
  adminEmail?: string;
  action: string;
  targetType?: string;
  targetId?: string;
  summary: string;
  createdAt: string;
}

export interface AdminDiagnosticRow {
  id: string;
  exerciseId: string;
  hazardType?: string;
  boundaryType?: 'circle' | 'polygon';
  radiusMeters?: number | null;
  participantId: string;
  displayName?: string;
  locationSource?: string;
  accuracyMeters?: number | null;
  calculatedDistanceMeters?: number | null;
  inside: boolean;
  matchLevel?: string | null;
  uncertain?: boolean;
  eligible: boolean;
  notificationGenerated: boolean;
  familyNotifiedCount?: number;
  providerStatus?: string | null;
  reason: string;
  createdAt: string;
}

export interface AdminDashboardResponse {
  stats: AdminDashboardStats;
  exercises: SimulationExercise[];
  recentResponses: ExerciseResponseRow[];
  activeSos: ExerciseSosRow[];
  recentAudit: AdminAuditRow[];
  fcmStatus: FcmStatusSummary;
}

export interface CreateExerciseInput {
  name: string;
  hazardType: Hazard;
  locationName: string;
  lon: number;
  lat: number;
  radiusMeters?: number | null;
  geometry?: { type: string; coordinates: any } | null;
  severity: ExerciseSeverity;
  startsAt?: string;
  expiresAt?: string;
  language: Lang;
  channels: ExerciseChannel[];
  precautionSet?: string[];
  status: 'draft' | 'scheduled' | 'active';
}

export interface ParticipantEnrollment {
  id: string;
  exerciseId: string;
  userId: string;
  displayName: string;
  consentLocation: boolean;
  consentNotifications: boolean;
  status: 'enrolled' | 'withdrawn';
  joinedAt: string;
}

export interface PushDevice {
  id: string;
  deviceLabel: string;
  platform: string;
  active: boolean;
  createdAt?: string;
  updatedAt?: string;
}

export const adminApi = {
  // Admin Dashboard & Exercises
  getDashboard: () => adminFetch<AdminDashboardResponse>('/admin/dashboard'),
  listExercises: (status?: string) =>
    adminFetch<{ items: SimulationExercise[] }>(
      status ? `/admin/exercises?status=${encodeURIComponent(status)}` : '/admin/exercises'
    ),
  createExercise: (body: CreateExerciseInput) =>
    adminFetch<SimulationExercise>('/admin/exercises', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateExercise: (
    id: string,
    body: Partial<Pick<CreateExerciseInput, 'name' | 'locationName' | 'radiusMeters' | 'geometry' | 'severity' | 'expiresAt' | 'language'>>
  ) =>
    adminFetch<SimulationExercise>(`/admin/exercises/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  rotateInvite: (id: string) =>
    adminFetch<{ exerciseId: string; token: string; expiresAt: string }>(
      `/admin/exercises/${encodeURIComponent(id)}/invite`,
      { method: 'POST' }
    ),
  activateExercise: (id: string) =>
    adminFetch<SimulationExercise & { matchedOnActivation: number }>(
      `/admin/exercises/${encodeURIComponent(id)}/activate`,
      { method: 'POST' }
    ),
  endExercise: (id: string) =>
    adminFetch<SimulationExercise>(`/admin/exercises/${encodeURIComponent(id)}/end`, {
      method: 'POST',
    }),
  cancelExercise: (id: string) =>
    adminFetch<SimulationExercise>(`/admin/exercises/${encodeURIComponent(id)}/cancel`, {
      method: 'POST',
    }),

  // Monitoring & Audit
  listParticipants: (exerciseId?: string) =>
    adminFetch<{ items: AdminParticipantRow[]; privacyNote: string }>(
      exerciseId
        ? `/admin/participants?exerciseId=${encodeURIComponent(exerciseId)}`
        : '/admin/participants'
    ),
  listCheckins: (exerciseId?: string) =>
    adminFetch<{ items: ExerciseResponseRow[] }>(
      exerciseId
        ? `/admin/checkins?exerciseId=${encodeURIComponent(exerciseId)}`
        : '/admin/checkins'
    ),
  listSos: (exerciseId?: string) =>
    adminFetch<{ items: ExerciseSosRow[] }>(
      exerciseId ? `/admin/sos?exerciseId=${encodeURIComponent(exerciseId)}` : '/admin/sos'
    ),
  acknowledgeSos: (sosId: string) =>
    adminFetch<ExerciseSosRow>(`/admin/sos/${encodeURIComponent(sosId)}/acknowledge`, {
      method: 'POST',
    }),
  listPushHistory: (exerciseId?: string) =>
    adminFetch<{ items: PushNotificationRow[] }>(
      exerciseId
        ? `/admin/push-history?exerciseId=${encodeURIComponent(exerciseId)}`
        : '/admin/push-history'
    ),
  listAuditLogs: () => adminFetch<{ items: AdminAuditRow[] }>('/admin/audit-logs'),
  listDiagnostics: (exerciseId?: string) =>
    adminFetch<{ items: AdminDiagnosticRow[]; privacyNote: string }>(
      exerciseId
        ? `/admin/diagnostics?exerciseId=${encodeURIComponent(exerciseId)}`
        : '/admin/diagnostics'
    ),
  getSystemStatus: () =>
    adminFetch<{
      database: any;
      ai: any;
      fcm: FcmStatusSummary;
      sms: any;
      sachet: { status: string; lastRetrievedAt?: string | null };
      adminWsConnections: number;
    }>('/admin/system-status'),

  // User Push Registration & Self-Test
  getPushStatus: () =>
    adminFetch<{ fcm: FcmStatusSummary; devices: PushDevice[] }>('/push/status'),
  registerPushToken: (token: string, deviceLabel = 'Web browser', platform = 'web') =>
    adminFetch<PushDevice>('/push/register', {
      method: 'POST',
      body: JSON.stringify({ token, deviceLabel, platform }),
    }),
  unregisterPushToken: (token?: string) =>
    adminFetch<{ removed: number }>(
      token ? `/push/unregister?token=${encodeURIComponent(token)}` : '/push/unregister',
      { method: 'DELETE' }
    ),
  sendSelfTestPush: (lang: Lang = 'en') =>
    adminFetch<{ status: string; acceptedCount?: number; message?: string; notification: PushNotificationRow }>(
      `/push/test?lang=${encodeURIComponent(lang)}`,
      { method: 'POST' }
    ),
  ackPush: (notifId: string) =>
    adminFetch<PushNotificationRow>(`/push/${encodeURIComponent(notifId)}/ack`, {
      method: 'POST',
    }),
  markPushOpened: (notifId: string) =>
    adminFetch<PushNotificationRow>(`/push/${encodeURIComponent(notifId)}/opened`, {
      method: 'POST',
    }),

  // Participant Exercise APIs
  joinExercise: (body: {
    token?: string;
    exerciseId?: string;
    consentLocation: boolean;
    consentNotifications: boolean;
    displayName?: string;
  }) =>
    adminFetch<{ exercise: SimulationExercise; enrollment: ParticipantEnrollment }>(
      '/exercises/join',
      { method: 'POST', body: JSON.stringify(body) }
    ),
  listMyExercises: () =>
    adminFetch<{ items: Array<{ exercise: SimulationExercise; enrollment: ParticipantEnrollment }> }>(
      '/exercises/my'
    ),
  getExerciseDetail: (exerciseId: string) =>
    adminFetch<{
      exercise: SimulationExercise;
      enrollment: ParticipantEnrollment | null;
      myResponses: ExerciseResponseRow[];
      householdReminders?: string[];
    }>(`/exercises/${encodeURIComponent(exerciseId)}`),
  submitExerciseLocation: (
    exerciseId: string,
    body: { lon: number; lat: number; accuracyMeters?: number | null; source: 'gps' | 'simulated' }
  ) =>
    adminFetch<{
      affected: boolean;
      matchLevel?: string | null;
      uncertain: boolean;
      distanceMeters?: number | null;
      centerDistanceMeters?: number | null;
      boundaryRule?: string;
      safetyAssumptionNote?: string;
      familyNotifiedCount?: number;
      diagnosticReason?: string;
      notification?: { pushNotificationId?: string | null; deduplicated: boolean; pushStatus?: string } | null;
    }>(`/exercises/${encodeURIComponent(exerciseId)}/location`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  respondExercise: (
    exerciseId: string,
    body: { status: ParticipantSafetyStatus; note?: string }
  ) =>
    adminFetch<ExerciseResponseRow>(`/exercises/${encodeURIComponent(exerciseId)}/respond`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  triggerExerciseSos: (exerciseId: string, message?: string) =>
    adminFetch<ExerciseSosRow & { disclaimer: string }>(
      `/exercises/${encodeURIComponent(exerciseId)}/sos`,
      { method: 'POST', body: JSON.stringify({ message }) }
    ),
  withdrawExercise: (exerciseId: string) =>
    adminFetch<{ withdrawn: boolean }>(`/exercises/${encodeURIComponent(exerciseId)}/withdraw`, {
      method: 'POST',
    }),
};

export function openAdminDashboardWebSocket(
  onEvent: (msg: { type: string; data: any }) => void,
  onStatusChange?: (connected: boolean) => void
): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let retryTimer: number | undefined;
  let pingTimer: number | undefined;
  let attempt = 0;

  function scheduleReconnect() {
    if (closed) return;
    const delayMs = Math.min(30_000, 2000 * Math.pow(2, attempt));
    attempt = Math.min(attempt + 1, 5);
    retryTimer = window.setTimeout(() => {
      void connect();
    }, delayMs);
  }

  async function connect() {
    if (closed) return;
    let ticket: string | null = null;
    try {
      const t = await adminFetch<{ ticket: string; expiresIn: number }>('/ws/tickets/admin', {
        method: 'POST',
      });
      ticket = t.ticket;
    } catch {
      // Fall back to same-origin cookie auth in local dev if ticket fails transiently
    }
    if (closed) return;
    try {
      ws = new WebSocket(buildWsUrl('/ws/admin/dashboard', ticket));
      ws.onopen = () => {
        attempt = 0;
        onStatusChange?.(true);
        pingTimer = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) ws.send('ping');
        }, 25000);
      };
      ws.onmessage = (ev) => {
        try {
          const parsed = JSON.parse(ev.data);
          if (parsed?.type && parsed.type !== 'pong') {
            onEvent(parsed);
          }
        } catch {
          // Ignore non-JSON frames
        }
      };
      ws.onclose = () => {
        onStatusChange?.(false);
        if (pingTimer) window.clearInterval(pingTimer);
        scheduleReconnect();
      };
      ws.onerror = () => {
        onStatusChange?.(false);
      };
    } catch {
      onStatusChange?.(false);
      scheduleReconnect();
    }
  }

  void connect();
  return () => {
    closed = true;
    onStatusChange?.(false);
    if (retryTimer) window.clearTimeout(retryTimer);
    if (pingTimer) window.clearInterval(pingTimer);
    ws?.close();
  };
}
