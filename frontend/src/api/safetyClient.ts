import { clearCsrfCache, fetchCsrfToken } from './client';
import { API_BASE_URL, buildWsUrl } from '../config/apiConfig';

const API_BASE = API_BASE_URL;

async function safetyFetch<T>(path: string, init: RequestInit = {}, retryCsrf = true): Promise<T> {
  const method = (init.method || 'GET').toUpperCase();
  const isMutation = !['GET', 'HEAD', 'OPTIONS'].includes(method);
  const headers = new Headers(init.headers);
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (isMutation) {
    const csrf = await fetchCsrfToken();
    headers.set(csrf.headerName, csrf.token);
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: 'include',
    cache: 'no-store',
  });
  if (res.status === 403 && isMutation && retryCsrf) {
    const preview = await res.clone().json().catch(() => ({}));
    if (preview?.code === 'INVALID_CSRF') {
      clearCsrfCache();
      return safetyFetch<T>(path, init, false);
    }
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      (data && (data.message || data.detail?.message || data.detail)) ||
      `Request failed (${res.status})`;
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return data as T;
}

export interface FamilyGroup {
  id: string;
  name: string;
  ownerId: string;
  role: 'owner' | 'admin' | 'member';
  requireApproval?: boolean;
  memberCount?: number;
  pendingCount?: number;
  isDemo?: boolean;
  members?: FamilyMember[];
  invitations?: FamilyInvite[];
}

export interface FamilyMember {
  id: string;
  familyId: string;
  userId: string;
  displayName: string;
  role: 'owner' | 'admin' | 'member';
  status: 'active' | 'pending' | 'removed';
  joinedAt?: string;
}

export interface FamilyInvite {
  id: string;
  familyId: string;
  role: string;
  singleUse: boolean;
  usedCount: number;
  maxUses: number;
  expiresAt: string;
  token?: string;
}

export interface SharedMemberLocation {
  userId: string;
  displayName: string;
  role: string;
  sharingEnabled: boolean;
  paused: boolean;
  precision?: string | null;
  expiresAt?: string | null;
  lon?: number | null;
  lat?: number | null;
  accuracyMeters?: number | null;
  updatedAt?: string | null;
  isStale?: boolean;
  safetyStatus?: string | null;
  safetyUpdatedAt?: string | null;
  sosActive?: boolean;
  sosId?: string | null;
  isDemo?: boolean;
}

export interface SavedLocation {
  id: string;
  label: string;
  areaName?: string;
  district?: string;
  location: { type: 'Point'; coordinates: [number, number] };
  monitoringEnabled: boolean;
  hazardTypes: string[];
  lastCheckedAt?: string | null;
  activeMatches?: AlertMatchSummary[];
}

export interface DisasterAlertDoc {
  id: string;
  officialId: string;
  source: string;
  issuer: string;
  hazardType: string;
  headline: string;
  description: string;
  severity: string;
  urgency: string;
  certainty: string;
  areas: string[];
  geometry?: { type: string; coordinates: any } | null;
  circle?: { lat: number; lon: number; radiusKm: number } | null;
  instructions?: string;
  sourceUrl?: string | null;
  effectiveAt?: string;
  expiresAt?: string;
  retrievedAt?: string;
  isDemo?: boolean;
}

export interface AlertMatchSummary {
  alertId: string;
  headline: string;
  hazardType: string;
  severity: string;
  issuer: string;
  matchLevel: string;
  uncertain: boolean;
  distanceMeters?: number | null;
  isDemo?: boolean;
  newlyMatched?: boolean;
}

export interface EmergencyFacility {
  id: string;
  name: string;
  type: string;
  lat: number;
  lon: number;
  distanceMeters: number;
  address?: string | null;
  phone?: string | null;
  verifiedOperatingShelter: boolean;
  source: string;
  externalMapUrl: string;
}

export interface SosEvent {
  id: string;
  requesterId: string;
  requesterName: string;
  familyIds: string[];
  message: string;
  location?: { type: 'Point'; coordinates: [number, number] } | null;
  accuracyMeters?: number | null;
  status: 'active' | 'resolved' | 'cancelled';
  notificationStatus?: string;
  acknowledgedBy: Array<{ userId: string; displayName: string; acknowledgedAt: string }>;
  isDemo?: boolean;
  createdAt: string;
  resolvedAt?: string | null;
}

export interface CheckinItem {
  id: string;
  familyId: string;
  userId: string;
  displayName: string;
  status: 'awaiting' | 'safe' | 'help_needed' | 'cannot_move' | 'contact_me';
  note?: string;
  respondedAt?: string | null;
  createdAt: string;
  isDemo?: boolean;
}

export interface NotificationItem {
  id: string;
  category: string;
  title: string;
  body: string;
  severity: string;
  sourceUrl?: string | null;
  alertId?: string | null;
  read: boolean;
  isDemo?: boolean;
  createdAt: string;
}

export interface OutboxItem {
  id: string;
  category: string;
  channel: string;
  provider: string;
  status: string;
  recipientMasked?: string;
  message: string;
  isDemo?: boolean;
  createdAt: string;
}

export const safetyApi = {
  // Families
  listFamilies: () => safetyFetch<{ items: FamilyGroup[] }>('/families'),
  getFamily: (id: string) => safetyFetch<FamilyGroup>(`/families/${id}`),
  createFamily: (body: { name: string; requireApproval?: boolean; displayName?: string }) =>
    safetyFetch<FamilyGroup>('/families', { method: 'POST', body: JSON.stringify(body) }),
  updateFamily: (id: string, body: { name?: string; requireApproval?: boolean }) =>
    safetyFetch<FamilyGroup>(`/families/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteFamily: (id: string) =>
    safetyFetch<{ deleted: boolean }>(`/families/${id}`, { method: 'DELETE' }),
  createInvite: (familyId: string, body: { role?: 'member' | 'admin'; expiresInHours?: number; singleUse?: boolean }) =>
    safetyFetch<FamilyInvite>(`/families/${familyId}/invites`, { method: 'POST', body: JSON.stringify(body) }),
  revokeInvite: (familyId: string, inviteId: string) =>
    safetyFetch<{ revoked: boolean }>(`/families/${familyId}/invites/${inviteId}`, { method: 'DELETE' }),
  joinFamily: (token: string, displayName?: string) =>
    safetyFetch<{ family: FamilyGroup; membership: FamilyMember }>('/families/join', {
      method: 'POST',
      body: JSON.stringify({ token, displayName }),
    }),
  updateMember: (familyId: string, userId: string, body: { displayName?: string; role?: 'member' | 'admin'; status?: 'active' | 'removed' }) =>
    safetyFetch<FamilyMember>(`/families/${familyId}/members/${userId}`, { method: 'PATCH', body: JSON.stringify(body) }),
  removeMember: (familyId: string, userId: string) =>
    safetyFetch<{ removed: boolean }>(`/families/${familyId}/members/${userId}`, { method: 'DELETE' }),
  transferOwnership: (familyId: string, newOwnerUserId: string) =>
    safetyFetch<{ transferred: boolean }>(`/families/${familyId}/transfer`, {
      method: 'POST',
      body: JSON.stringify({ newOwnerUserId }),
    }),

  // Location
  getMyLocation: () => safetyFetch<{ share: any; location: any }>('/locations/me'),
  startLocationShare: (body: {
    familyIds: string[];
    precision: 'precise' | 'approximate';
    duration: '15m' | '1h' | '8h' | 'manual';
    paused?: boolean;
    consentGranted: boolean;
  }) => safetyFetch<any>('/locations/share', { method: 'POST', body: JSON.stringify(body) }),
  updateCurrentLocation: (body: { lon: number; lat: number; accuracyMeters?: number | null }) =>
    safetyFetch<{ location: any; alertMatches: AlertMatchSummary[] }>('/locations/current', {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  stopLocationShare: () => safetyFetch<{ stopped: boolean }>('/locations/share', { method: 'DELETE' }),
  getFamilyLocations: (familyId: string) =>
    safetyFetch<{ items: SharedMemberLocation[]; note: string }>(`/families/${familyId}/locations`),

  // Saved locations
  listSavedLocations: () => safetyFetch<{ items: SavedLocation[] }>('/saved-locations'),
  createSavedLocation: (body: {
    label: string;
    lon: number;
    lat: number;
    areaName?: string;
    district?: string;
    monitoringEnabled?: boolean;
  }) => safetyFetch<SavedLocation>('/saved-locations', { method: 'POST', body: JSON.stringify(body) }),
  updateSavedLocation: (id: string, body: Partial<{ label: string; monitoringEnabled: boolean }>) =>
    safetyFetch<SavedLocation>(`/saved-locations/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteSavedLocation: (id: string) =>
    safetyFetch<{ deleted: boolean }>(`/saved-locations/${id}`, { method: 'DELETE' }),

  // Alerts & Facilities
  getCurrentAlerts: (includeDemo = false) =>
    safetyFetch<{
      status: string;
      items: DisasterAlertDoc[];
      source: string;
      sourceUrl: string;
      lastRetrievedAt?: string | null;
      message?: string | null;
    }>(`/alerts/current?includeDemo=${includeDemo}`),
  refreshAlerts: () => safetyFetch<{ status: string; ingested: number }>('/alerts/refresh', { method: 'POST' }),
  getAlertPrecautions: (alertId: string, lang: 'en' | 'hi' | 'te') =>
    safetyFetch<{
      officialWarning: DisasterAlertDoc;
      officialPrecautions: string[];
      personalizedReminders: string[];
      contentLang: string;
      languageNotice?: string | null;
    }>(`/alerts/${alertId}/precautions?lang=${lang}`),
  getNearbyFacilities: (lon: number, lat: number, facilityType?: string, radiusMeters = 5000) => {
    const q = new URLSearchParams({ lon: String(lon), lat: String(lat), radiusMeters: String(radiusMeters) });
    if (facilityType) q.set('facilityType', facilityType);
    return safetyFetch<{
      status: string;
      items: EmergencyFacility[];
      source: string;
      attribution: string;
      retrievedAt: string;
      notice: string;
    }>(`/emergency-facilities?${q.toString()}`);
  },

  // SOS
  triggerSos: (body: { familyIds?: string[]; message?: string; lon?: number | null; lat?: number | null; accuracyMeters?: number | null }) =>
    safetyFetch<SosEvent & { disclaimer?: string }>('/sos', { method: 'POST', body: JSON.stringify(body) }),
  listActiveSos: () => safetyFetch<{ items: SosEvent[] }>('/sos/active'),
  acknowledgeSos: (sosId: string) =>
    safetyFetch<SosEvent>(`/sos/${sosId}/acknowledge`, { method: 'POST' }),
  resolveSos: (sosId: string, status: 'resolved' | 'cancelled' = 'resolved') =>
    safetyFetch<SosEvent>(`/sos/${sosId}/resolve`, { method: 'POST', body: JSON.stringify({ status }) }),

  // Check-ins
  requestCheckin: (body: { familyId: string; targetUserId?: string; alertId?: string }) =>
    safetyFetch<{ items: CheckinItem[] }>('/checkins/request', { method: 'POST', body: JSON.stringify(body) }),
  respondCheckin: (body: { familyId: string; status: 'safe' | 'help_needed' | 'cannot_move' | 'contact_me'; note?: string }) =>
    safetyFetch<CheckinItem>('/checkins/respond', { method: 'POST', body: JSON.stringify(body) }),
  listCheckins: (familyId: string) =>
    safetyFetch<{ items: CheckinItem[]; summary: { safe: number; help_needed: number; awaiting: number; unavailable: number } }>(
      `/families/${familyId}/checkins`
    ),

  // Notifications & Preferences
  listNotifications: () => safetyFetch<{ items: NotificationItem[] }>('/notifications'),
  markNotificationRead: (id: string) =>
    safetyFetch<NotificationItem>(`/notifications/${id}/read`, { method: 'PATCH' }),
  listOutbox: () => safetyFetch<{ items: OutboxItem[]; smsStatus: any }>('/notifications/outbox'),
  getNotificationPrefs: () => safetyFetch<any>('/notification-preferences'),
  patchNotificationPrefs: (body: any) =>
    safetyFetch<any>('/notification-preferences', { method: 'PATCH', body: JSON.stringify(body) }),
  listConsents: () => safetyFetch<{ items: any[] }>('/consents'),
  saveConsent: (scope: string, granted: boolean) =>
    safetyFetch<any>('/consents', { method: 'POST', body: JSON.stringify({ scope, granted }) }),

  // Isolated Demo Simulation Mode
  demoSetup: () => safetyFetch<any>('/demo/setup', { method: 'POST' }),
  demoState: () => safetyFetch<any>('/demo/state'),
  demoTriggerCyclone: () => safetyFetch<any>('/demo/trigger-cyclone', { method: 'POST' }),
  demoMoveMember: (memberUserId: string, lon: number, lat: number) =>
    safetyFetch<any>('/demo/move-member', { method: 'POST', body: JSON.stringify({ memberUserId, lon, lat }) }),
  demoCheckin: (memberUserId: string, status: 'safe' | 'help_needed' | 'cannot_move' | 'contact_me', note?: string) =>
    safetyFetch<any>('/demo/checkin', { method: 'POST', body: JSON.stringify({ memberUserId, status, note }) }),
  demoSos: (memberUserId: string, message?: string) =>
    safetyFetch<any>('/demo/sos', { method: 'POST', body: JSON.stringify({ memberUserId, message }) }),
  demoReset: () => safetyFetch<any>('/demo/reset', { method: 'DELETE' }),
};

export function openFamilyWebSocket(
  familyId: string,
  onEvent: (msg: { type: string; familyId: string; data: any }) => void
): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let timer: number | undefined;
  let pingTimer: number | undefined;
  let attempt = 0;

  function scheduleReconnect() {
    if (closed) return;
    const delayMs = Math.min(30_000, 2000 * Math.pow(2, attempt));
    attempt = Math.min(attempt + 1, 5);
    timer = window.setTimeout(() => {
      void connect();
    }, delayMs);
  }

  async function connect() {
    if (closed) return;
    let ticket: string | null = null;
    try {
      const t = await safetyFetch<{ ticket: string; expiresIn: number }>(
        `/ws/tickets/family/${encodeURIComponent(familyId)}`,
        { method: 'POST' }
      );
      ticket = t.ticket;
    } catch {
      // Fallback to same-origin cookie auth in local dev
    }
    if (closed) return;
    try {
      ws = new WebSocket(buildWsUrl(`/ws/families/${encodeURIComponent(familyId)}`, ticket));
      ws.onopen = () => {
        attempt = 0;
        pingTimer = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) ws.send('ping');
        }, 25000);
      };
      ws.onmessage = (ev) => {
        try {
          const parsed = JSON.parse(ev.data);
          if (parsed?.type && parsed.type !== 'pong') onEvent(parsed);
        } catch {
          // ignore malformed messages
        }
      };
      ws.onclose = () => {
        if (pingTimer) window.clearInterval(pingTimer);
        scheduleReconnect();
      };
    } catch {
      scheduleReconnect();
    }
  }

  void connect();
  return () => {
    closed = true;
    if (timer) window.clearTimeout(timer);
    if (pingTimer) window.clearInterval(pingTimer);
    ws?.close();
  };
}
