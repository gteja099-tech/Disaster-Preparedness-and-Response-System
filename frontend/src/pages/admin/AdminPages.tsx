import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import QRCode from 'qrcode';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Copy,
  Crosshair,
  Eye,
  Lock,
  Play,
  PlusCircle,
  QrCode,
  RefreshCw,
  Search,
  ShieldAlert,
  Square,
  Trash2,
  Undo2,
  X,
} from 'lucide-react';
import {
  adminApi,
  type AdminAuditRow,
  type AdminDiagnosticRow,
  type AdminParticipantRow,
  type ExerciseChannel,
  type ExerciseResponseRow,
  type ExerciseSeverity,
  type ExerciseSosRow,
  type PushNotificationRow,
  type SimulationExercise,
} from '../../api/adminClient';
import { api } from '../../api/client';
import { useApp } from '../../services/appContext';
import type { Hazard, Lang } from '../../types/api';
import { useAdminData } from './AdminLayout';
import { AdminSimulationMap } from './AdminMap';

const CITY_PRESETS = [
  { label: 'Visakhapatnam (College / Coast)', lat: 17.7285, lon: 83.3185 },
  { label: 'Hyderabad (City Center)', lat: 17.385, lon: 78.4867 },
  { label: 'Vijayawada', lat: 16.5062, lon: 80.648 },
  { label: 'Chennai', lat: 13.0827, lon: 80.2707 },
  { label: 'Mumbai', lat: 19.076, lon: 72.8777 },
  { label: 'New Delhi', lat: 28.6139, lon: 77.209 },
];

const RADIUS_PRESETS = [
  { label: '500 m', meters: 500 },
  { label: '1 km', meters: 1000 },
  { label: '2 km', meters: 2000 },
  { label: '5 km', meters: 5000 },
  { label: '10 km', meters: 10000 },
  { label: '25 km', meters: 25000 },
];

const HAZARD_OPTIONS: Array<{ value: Hazard; label: string }> = [
  { value: 'flood', label: 'Flood' },
  { value: 'cyclone', label: 'Cyclone' },
  { value: 'earthquake', label: 'Earthquake' },
  { value: 'fire', label: 'Fire' },
  { value: 'landslide', label: 'Landslide' },
  { value: 'severe_storm', label: 'Severe storm' },
];

function StatusPill({ value }: { value: string }) {
  const styles: Record<string, string> = {
    active: 'bg-[#E6F2ED] text-[#0E4F4A] border-[#B6D9CC]',
    scheduled: 'bg-[#EFF6FF] text-[#1D4ED8] border-[#BFDBFE]',
    draft: 'bg-[#F8F8F6] text-[#526762] border-[#C9D0C8]',
    ended: 'bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]',
    cancelled: 'bg-[#FFF3F2] text-[#B42318] border-[#F0B4AE]',
    expired: 'bg-[#FFF8E7] text-[#854A0E] border-[#E7C983]',
    safe: 'bg-[#E6F2ED] text-[#0E4F4A] border-[#B6D9CC]',
    help_needed: 'bg-[#FFF8E7] text-[#854A0E] border-[#E7C983]',
    cannot_move: 'bg-[#FFF3F2] text-[#B42318] border-[#F0B4AE]',
    contact_me: 'bg-[#EFF6FF] text-[#1D4ED8] border-[#BFDBFE]',
    provider_accepted: 'bg-[#E6F2ED] text-[#0E4F4A] border-[#B6D9CC]',
    device_acknowledged: 'bg-[#0E4F4A] text-white border-[#0E4F4A]',
    opened: 'bg-[#0C302A] text-white border-[#0C302A]',
    queued: 'bg-[#FFF8E7] text-[#854A0E] border-[#E7C983]',
    failed: 'bg-[#FFF3F2] text-[#B42318] border-[#F0B4AE]',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11.5px] font-semibold border capitalize whitespace-nowrap ${
        styles[value] || 'bg-[#F8F8F6] text-[#526762] border-[#C9D0C8]'
      }`}
    >
      {value.replace(/_/g, ' ')}
    </span>
  );
}

function InviteQrModal({
  exercise,
  token,
  onClose,
}: {
  exercise: SimulationExercise;
  token: string;
  onClose: () => void;
}) {
  const [qrUrl, setQrUrl] = useState<string>('');
  const [copied, setCopied] = useState(false);
  const joinUrl = `${window.location.origin}/exercise/join?token=${encodeURIComponent(token)}`;

  useEffect(() => {
    void QRCode.toDataURL(joinUrl, { width: 260, margin: 2, color: { dark: '#0C302A', light: '#FFFFFF' } })
      .then(setQrUrl)
      .catch(() => setQrUrl(''));
  }, [joinUrl]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(joinUrl);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      // ignore
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-[#0C302A]/50 flex items-center justify-center p-4">
      <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-5 shadow-2xl border border-[#DCE2DC]">
        <div className="flex items-start justify-between gap-3">
          <div>
            <span className="inline-block text-[11px] font-bold uppercase tracking-wide text-[#854A0E] bg-[#FFF8E7] border border-[#E7C983] rounded-full px-2.5 py-0.5 mb-2">
              SIMULATION — NO REAL EMERGENCY
            </span>
            <h2 className="font-display font-bold text-[20px] text-[#0C302A]">
              Participant QR Invite
            </h2>
            <p className="text-[13.5px] text-[#526762] mt-0.5">{exercise.name}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-[#F1EEE8] text-[#526762]"
            aria-label="Close QR dialog"
          >
            <X size={18} />
          </button>
        </div>

        <div className="bg-[#F8F8F6] rounded-2xl p-5 flex flex-col items-center gap-3 border border-[#E3E7E2]">
          {qrUrl ? (
            <img src={qrUrl} alt={`QR code to join ${exercise.name}`} className="w-[220px] h-[220px] rounded-xl bg-white p-2 border border-[#DCE2DC]" />
          ) : (
            <div className="w-[220px] h-[220px] flex items-center justify-center text-[13px] text-[#526762]">
              Generating QR…
            </div>
          )}
          <p className="text-[12px] text-[#526762] text-center">
            Scan on mobile to log in, grant location &amp; push consent, and join this isolated drill.
          </p>
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            readOnly
            value={joinUrl}
            aria-label="Participant join URL"
            className="flex-1 min-w-0 px-3 py-2 text-[12.5px] rounded-xl border border-[#C9D0C8] bg-[#F8F8F6] text-[#0C302A]"
          />
          <button type="button" onClick={() => void handleCopy()} className="btn-teal px-4 text-[13px]">
            <Copy size={14} aria-hidden="true" /> {copied ? 'Copied' : 'Copy'}
          </button>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 1. Admin Login                                                      */
/* ------------------------------------------------------------------ */
export function AdminLoginPage() {
  const { user, login } = useApp();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user?.role === 'ADMIN') {
      navigate('/admin/dashboard', { replace: true });
    }
  }, [user, navigate]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      const me = await api.getMe();
      if (me.role !== 'ADMIN') {
        setError(
          'This account does not have platform administrator permissions. Public registration cannot grant admin access.'
        );
        return;
      }
      navigate('/admin/dashboard', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F1EEE8] flex items-center justify-center p-4 sm:p-6">
      <div className="w-full max-w-[440px] bg-white rounded-3xl border border-[#D8DFD7] shadow-[0_8px_30px_rgba(12,48,42,0.06)] p-7 sm:p-8 space-y-6">
        <div className="space-y-2">
          <div className="w-11 h-11 rounded-2xl bg-[#0E4F4A] text-white flex items-center justify-center">
            <Lock size={20} aria-hidden="true" />
          </div>
          <h1 className="font-display font-extrabold text-[28px] text-[#0C302A] leading-tight">
            Admin Control Panel
          </h1>
          <p className="text-[14.5px] text-[#526762]">
            Sign in with a provisioned platform administrator account to manage controlled disaster simulations.
          </p>
        </div>

        <div className="rounded-xl bg-[#FFF8E7] border border-[#E7C983] px-3.5 py-2.5 text-[12.5px] text-[#854A0E] font-medium flex gap-2">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            No public admin signup. Create the initial admin account using{' '}
            <code className="font-mono text-[11.5px]">scripts/create_admin.py</code>.
          </span>
        </div>

        {error && (
          <div className="rounded-xl bg-[#FFF3F2] border border-[#F0B4AE] px-3.5 py-2.5 text-[13.5px] text-[#B42318]">
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div className="field">
            <label htmlFor="admin-email">Administrator email</label>
            <input
              id="admin-email"
              type="email"
              required
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@example.com"
            />
          </div>
          <div className="field">
            <label htmlFor="admin-password">Password</label>
            <input
              id="admin-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button type="submit" disabled={submitting} className="btn-teal w-full justify-center">
            {submitting ? 'Verifying…' : 'Sign in to Admin Portal'}
          </button>
        </form>

        <div className="pt-2 border-t border-[#E6EAE5] flex items-center justify-between text-[13px]">
          <Link to="/" className="text-[#0E4F4A] font-medium inline-flex items-center gap-1 hover:underline">
            <ArrowLeft size={14} aria-hidden="true" /> Return to Saathi
          </Link>
          <span className="text-[#6B7E79]">RBAC enforced server-side</span>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 2. Admin Dashboard                                                  */
/* ------------------------------------------------------------------ */
export function AdminDashboardPage() {
  const { dashboard, loading, error, wsConnected, refresh } = useAdminData();
  const [qrState, setQrState] = useState<{ ex: SimulationExercise; token: string } | null>(null);
  const [actionBusy, setActionBusy] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const stats = dashboard?.stats;
  const exercises = dashboard?.exercises || [];
  const activeExercises = exercises.filter((e) => e.status === 'active');
  const mapCenter = activeExercises[0]?.center?.coordinates || exercises[0]?.center?.coordinates || [83.3185, 17.7285];

  const handleGenerateQr = async (ex: SimulationExercise) => {
    setActionBusy(ex.id);
    try {
      const res = await adminApi.rotateInvite(ex.id);
      setQrState({ ex, token: res.token });
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Failed to generate QR code.');
    } finally {
      setActionBusy(null);
    }
  };

  const handleEnd = async (ex: SimulationExercise) => {
    setActionBusy(ex.id);
    try {
      await adminApi.endExercise(ex.id);
      setFeedback(`Ended simulation "${ex.name}".`);
      await refresh();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Could not end simulation.');
    } finally {
      setActionBusy(null);
    }
  };

  const statCards = [
    { label: 'Active simulations', value: stats?.activeSimulations ?? 0, tone: 'teal' },
    { label: 'Enrolled participants', value: stats?.enrolledParticipants ?? 0, tone: 'neutral' },
    { label: 'Inside affected areas', value: stats?.affectedParticipants ?? 0, tone: 'warn' },
    { label: 'Outside boundary', value: stats?.outsideParticipants ?? 0, tone: 'neutral' },
    { label: 'Unknown location', value: stats?.unknownLocationParticipants ?? 0, tone: 'neutral' },
    { label: 'Push submitted', value: stats?.pushSubmitted ?? 0, tone: 'neutral' },
    { label: 'Device acknowledged', value: stats?.pushAcknowledged ?? 0, tone: 'teal' },
    { label: 'Confirmed safe', value: stats?.confirmedSafe ?? 0, tone: 'teal' },
    { label: 'Requesting assistance', value: stats?.assistanceRequested ?? 0, tone: 'danger' },
    { label: 'Awaiting response', value: stats?.awaitingResponse ?? 0, tone: 'warn' },
    { label: 'Active demo SOS', value: stats?.activeSos ?? 0, tone: 'danger' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display font-extrabold text-[28px] sm:text-[34px] text-[#0C302A] leading-tight">
            Admin Dashboard
          </h1>
          <p className="text-[15px] text-[#526762] mt-1">
            Live aggregate exercise metrics from MongoDB Atlas ({wsConnected ? 'WebSocket live' : 'manual/polling'}). No raw participant GPS exposed.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button type="button" onClick={() => void refresh()} className="btn-outline text-[14px]">
            <RefreshCw size={15} aria-hidden="true" /> Refresh
          </button>
          <Link to="/admin/simulations/new" className="btn-teal text-[14px]">
            <PlusCircle size={16} aria-hidden="true" /> Create Simulation
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl bg-[#FFF3F2] border border-[#F0B4AE] px-4 py-3 text-[14px] text-[#B42318]">
          {error}
        </div>
      )}
      {feedback && (
        <div className="rounded-2xl bg-[#E6F2ED] border border-[#B6D9CC] px-4 py-3 text-[14px] text-[#0E4F4A] flex items-center justify-between">
          <span>{feedback}</span>
          <button type="button" onClick={() => setFeedback(null)} aria-label="Dismiss">
            <X size={15} />
          </button>
        </div>
      )}

      {/* FCM honest status banner */}
      {dashboard?.fcmStatus && !dashboard.fcmStatus.configured && (
        <div className="rounded-2xl bg-[#FFF8E7] border border-[#E7C983] px-4 py-3 text-[13.5px] text-[#854A0E] flex flex-wrap items-center justify-between gap-2">
          <span>
            <strong>Firebase Cloud Messaging:</strong>{' '}
            {dashboard.fcmStatus.status === 'disabled'
              ? 'Disabled (FCM_ENABLED=false). In-app alerts and Demo SMS Inbox still work normally.'
              : 'Unconfigured on backend (missing Firebase service account credentials). Pushes remain queued honestly.'}
          </span>
          <Link to="/admin/settings" className="underline font-semibold whitespace-nowrap">
            View setup details
          </Link>
        </div>
      )}

      {/* 9 Real-Time KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-3.5">
        {statCards.map((card) => (
          <div
            key={card.label}
            className={`rounded-2xl border p-4 bg-white ${
              card.tone === 'danger' && card.value > 0
                ? 'border-[#F0B4AE] bg-[#FFF3F2]'
                : card.tone === 'warn' && card.value > 0
                ? 'border-[#E7C983] bg-[#FFF8E7]'
                : 'border-[#DCE2DC]'
            }`}
          >
            <div className="text-[12px] font-medium text-[#526762]">{card.label}</div>
            <div
              className={`font-display font-extrabold text-[28px] mt-1 tabular-nums ${
                card.tone === 'danger' && card.value > 0
                  ? 'text-[#B42318]'
                  : card.tone === 'warn' && card.value > 0
                  ? 'text-[#854A0E]'
                  : 'text-[#0C302A]'
              }`}
            >
              {loading ? '—' : card.value}
            </div>
          </div>
        ))}
      </div>

      {/* Map + Active Simulations */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display font-bold text-[19px] text-[#0C302A]">
              Interactive Exercise Map
            </h2>
            <Link to="/admin/map" className="text-[13px] font-semibold text-[#0E4F4A] hover:underline">
              Expand map
            </Link>
          </div>
          <AdminSimulationMap
            centerLon={mapCenter[0]}
            centerLat={mapCenter[1]}
            zoom={12}
            heightClass="h-[360px]"
            exercises={exercises}
          />
        </div>

        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display font-bold text-[19px] text-[#0C302A]">
              Active Simulations
            </h2>
            <Link to="/admin/simulations" className="text-[13px] font-semibold text-[#0E4F4A] hover:underline">
              View all
            </Link>
          </div>

          {activeExercises.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#C9D0C8] p-6 text-center space-y-3">
              <p className="text-[14px] text-[#526762]">No active disaster simulations right now.</p>
              <Link to="/admin/simulations/new" className="btn-teal text-[13px]">
                Create simulation
              </Link>
            </div>
          ) : (
            <ul className="space-y-3">
              {activeExercises.map((ex) => (
                <li
                  key={ex.id}
                  className="rounded-xl border border-[#DCE2DC] p-3.5 space-y-2.5 bg-[#FAF9F6]"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-semibold text-[14.5px] text-[#0C302A] truncate">
                        {ex.name}
                      </div>
                      <div className="text-[12px] text-[#526762] capitalize">
                        {ex.hazardType.replace('_', ' ')} · {ex.locationName || 'Selected area'} ·{' '}
                        {ex.radiusMeters ? `${(ex.radiusMeters / 1000).toFixed(1)} km` : 'Polygon'}
                      </div>
                    </div>
                    <StatusPill value={ex.severity} />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={actionBusy === ex.id}
                      onClick={() => void handleGenerateQr(ex)}
                      className="btn-outline text-[12px] py-1 px-2.5 min-h-[32px]"
                    >
                      <QrCode size={13} aria-hidden="true" /> QR Invite
                    </button>
                    <button
                      type="button"
                      disabled={actionBusy === ex.id}
                      onClick={() => void handleEnd(ex)}
                      className="btn-outline text-[12px] py-1 px-2.5 min-h-[32px] text-[#B42318] border-[#F0B4AE] hover:bg-[#FFF3F2]"
                    >
                      <Square size={12} aria-hidden="true" /> End
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Bottom: Safety Responses & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-3">
          <h2 className="font-display font-bold text-[19px] text-[#0C302A]">
            Recent Participant Check-Ins
          </h2>
          {(dashboard?.recentResponses || []).length === 0 ? (
            <p className="text-[14px] text-[#526762]">No participant responses recorded yet.</p>
          ) : (
            <ul className="divide-y divide-[#ECEFE9]">
              {dashboard!.recentResponses.slice(0, 8).map((r) => (
                <li key={r.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div>
                    <div className="font-medium text-[14px] text-[#0C302A]">{r.displayName}</div>
                    <div className="text-[12px] text-[#526762]">
                      {new Date(r.respondedAt).toLocaleString()}
                      {r.note ? ` · "${r.note}"` : ''}
                    </div>
                  </div>
                  <StatusPill value={r.status} />
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-3">
          <h2 className="font-display font-bold text-[19px] text-[#0C302A]">
            Recent Admin Activity
          </h2>
          {(dashboard?.recentAudit || []).length === 0 ? (
            <p className="text-[14px] text-[#526762]">No administrative actions logged yet.</p>
          ) : (
            <ul className="divide-y divide-[#ECEFE9]">
              {dashboard!.recentAudit.slice(0, 8).map((a) => (
                <li key={a.id} className="py-2.5">
                  <div className="text-[13.5px] font-medium text-[#0C302A]">{a.summary}</div>
                  <div className="text-[12px] text-[#526762]">
                    {a.actorEmail || a.adminEmail || 'admin'} · {new Date(a.createdAt).toLocaleString()}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {qrState && (
        <InviteQrModal exercise={qrState.ex} token={qrState.token} onClose={() => setQrState(null)} />
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 3. Create Disaster Simulation                                       */
/* ------------------------------------------------------------------ */
export function CreateSimulationPage() {
  const { refresh } = useAdminData();
  const navigate = useNavigate();

  const nowIso = new Date().toISOString().slice(0, 16);
  const sixHoursIso = new Date(Date.now() + 6 * 3600_000).toISOString().slice(0, 16);

  const [name, setName] = useState('Campus Flood Exercise');
  const [hazardType, setHazardType] = useState<Hazard>('flood');
  const [severity, setSeverity] = useState<ExerciseSeverity>('high');
  const [locationName, setLocationName] = useState('Visakhapatnam College Area');
  const [searchQuery, setSearchQuery] = useState('');
  const [lat, setLat] = useState(17.7285);
  const [lon, setLon] = useState(83.3185);
  const [areaMode, setAreaMode] = useState<'circle' | 'polygon'>('circle');
  const [radiusMeters, setRadiusMeters] = useState(2000);
  const [polygonPts, setPolygonPts] = useState<Array<[number, number]>>([]);
  const [startsAt, setStartsAt] = useState(nowIso);
  const [expiresAt, setExpiresAt] = useState(sixHoursIso);
  const [language, setLanguage] = useState<Lang>('en');
  const [channels, setChannels] = useState<ExerciseChannel[]>(['in_app', 'fcm', 'demo_sms']);
  const [recenterKey, setRecenterKey] = useState(0);

  const [previewOpen, setPreviewOpen] = useState(false);
  const [confirmActivateOpen, setConfirmActivateOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdQr, setCreatedQr] = useState<{ ex: SimulationExercise; token: string } | null>(null);

  const toggleChannel = (ch: ExerciseChannel) => {
    setChannels((prev) => (prev.includes(ch) ? prev.filter((c) => c !== ch) : [...prev, ch]));
  };

  const handleSearchLocation = async () => {
    if (!searchQuery.trim()) return;
    setError(null);
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(searchQuery.trim())}`
      );
      const data = (await res.json()) as Array<{ lat: string; lon: string; display_name: string }>;
      if (!data.length) {
        setError('Location not found. Try a city name or click directly on the map.');
        return;
      }
      setLat(Number(Number(data[0].lat).toFixed(6)));
      setLon(Number(Number(data[0].lon).toFixed(6)));
      setLocationName(data[0].display_name.split(',').slice(0, 2).join(', '));
      setRecenterKey((k) => k + 1);
    } catch {
      setError('Location search unavailable right now. Select a preset or click on the map.');
    }
  };

  const handleUseMyLocation = () => {
    if (!navigator.geolocation) {
      setError('Browser geolocation is unavailable.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(Number(pos.coords.latitude.toFixed(6)));
        setLon(Number(pos.coords.longitude.toFixed(6)));
        setLocationName('Current admin location (consented)');
        setRecenterKey((k) => k + 1);
      },
      () => setError('Location permission denied or unavailable.')
    );
  };

  const handleMapClick = (clickLat: number, clickLon: number) => {
    if (areaMode === 'polygon') {
      setPolygonPts((prev) => [...prev, [clickLat, clickLon]]);
    } else {
      setLat(clickLat);
      setLon(clickLon);
    }
  };

  const buildGeometry = () => {
    if (areaMode !== 'polygon' || polygonPts.length < 3) return null;
    const ring = polygonPts.map(([pLat, pLon]) => [pLon, pLat]);
    ring.push([polygonPts[0][1], polygonPts[0][0]]);
    return { type: 'Polygon', coordinates: [ring] };
  };

  const submitExercise = async (targetStatus: 'draft' | 'scheduled' | 'active') => {
    setError(null);
    if (areaMode === 'polygon' && polygonPts.length < 3) {
      setError('Draw at least 3 vertices on the map for a polygon boundary, or switch to radius mode.');
      return;
    }
    setSaving(true);
    try {
      const created = await adminApi.createExercise({
        name: name.trim(),
        hazardType,
        locationName: locationName.trim() || 'Selected exercise area',
        lat,
        lon,
        radiusMeters: areaMode === 'circle' ? radiusMeters : null,
        geometry: buildGeometry(),
        severity,
        startsAt: new Date(startsAt).toISOString(),
        expiresAt: new Date(expiresAt).toISOString(),
        language,
        channels: channels.length ? channels : ['in_app'],
        status: targetStatus,
      });
      await refresh();
      if (created.inviteToken) {
        setCreatedQr({ ex: created, token: created.inviteToken });
      } else {
        navigate('/admin/simulations');
      }
      setConfirmActivateOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create simulation.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF8E7] border border-[#E7C983] text-[#854A0E] px-3 py-0.5 text-[11.5px] font-bold mb-2">
            <AlertTriangle size={13} aria-hidden="true" /> SIMULATION — NO REAL EMERGENCY
          </span>
          <h1 className="font-display font-extrabold text-[28px] sm:text-[34px] text-[#0C302A] leading-tight">
            Create Disaster Simulation
          </h1>
          <p className="text-[15px] text-[#526762] mt-1">
            Stored strictly separately from live official warnings. Only enrolled participants receive simulation notifications.
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl bg-[#FFF3F2] border border-[#F0B4AE] px-4 py-3 text-[14px] text-[#B42318]">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Form */}
        <div className="xl:col-span-5 bg-white rounded-2xl border border-[#DCE2DC] p-5 sm:p-6 space-y-5">
          <div className="field">
            <label htmlFor="ex-name">Exercise name</label>
            <input id="ex-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} />
          </div>

          <div className="grid grid-cols-2 gap-3.5">
            <div className="field">
              <label htmlFor="ex-hazard">Disaster type</label>
              <select
                id="ex-hazard"
                value={hazardType}
                onChange={(e) => setHazardType(e.target.value as Hazard)}
              >
                {HAZARD_OPTIONS.map((h) => (
                  <option key={h.value} value={h.value}>
                    {h.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="ex-severity">Severity</label>
              <select
                id="ex-severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as ExerciseSeverity)}
              >
                <option value="low">Low</option>
                <option value="moderate">Moderate</option>
                <option value="high">High</option>
                <option value="severe">Severe</option>
              </select>
            </div>
          </div>

          <div className="field">
            <label htmlFor="ex-location">Location label</label>
            <input
              id="ex-location"
              value={locationName}
              onChange={(e) => setLocationName(e.target.value)}
              placeholder="e.g., College campus, Visakhapatnam"
            />
          </div>

          <div className="grid grid-cols-2 gap-3.5">
            <div className="field">
              <label htmlFor="ex-lat">Latitude</label>
              <input
                id="ex-lat"
                type="number"
                step="0.0001"
                value={lat}
                onChange={(e) => setLat(Number(e.target.value))}
              />
            </div>
            <div className="field">
              <label htmlFor="ex-lon">Longitude</label>
              <input
                id="ex-lon"
                type="number"
                step="0.0001"
                value={lon}
                onChange={(e) => setLon(Number(e.target.value))}
              />
            </div>
          </div>

          {/* Affected area mode */}
          <div className="space-y-2.5">
            <label className="text-[13.5px] font-semibold text-[#0C302A]">Affected area</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setAreaMode('circle')}
                className={`py-2 rounded-xl text-[13px] font-semibold border ${
                  areaMode === 'circle'
                    ? 'bg-[#0E4F4A] text-white border-[#0E4F4A]'
                    : 'bg-white text-[#0C302A] border-[#C9D0C8]'
                }`}
              >
                Circular radius
              </button>
              <button
                type="button"
                onClick={() => setAreaMode('polygon')}
                className={`py-2 rounded-xl text-[13px] font-semibold border ${
                  areaMode === 'polygon'
                    ? 'bg-[#0E4F4A] text-white border-[#0E4F4A]'
                    : 'bg-white text-[#0C302A] border-[#C9D0C8]'
                }`}
              >
                Draw polygon
              </button>
            </div>

            {areaMode === 'circle' ? (
              <div className="space-y-2">
                <div className="flex flex-wrap gap-1.5">
                  {RADIUS_PRESETS.map((p) => (
                    <button
                      key={p.meters}
                      type="button"
                      onClick={() => setRadiusMeters(p.meters)}
                      className={`px-3 py-1 rounded-full text-[12px] font-semibold border ${
                        radiusMeters === p.meters
                          ? 'bg-[#E6F2ED] text-[#0E4F4A] border-[#0E4F4A]'
                          : 'bg-white text-[#526762] border-[#C9D0C8]'
                      }`}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
                <div className="field">
                  <label htmlFor="ex-radius">Custom radius (meters)</label>
                  <input
                    id="ex-radius"
                    type="number"
                    min={100}
                    max={200000}
                    value={radiusMeters}
                    onChange={(e) => setRadiusMeters(Math.max(100, Number(e.target.value)))}
                  />
                </div>
              </div>
            ) : (
              <div className="rounded-xl bg-[#F8F8F6] border border-[#DCE2DC] p-3 text-[12.5px] text-[#526762] space-y-2">
                <div>
                  Click points on the map to draw the polygon boundary ({polygonPts.length} vertices added).
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={!polygonPts.length}
                    onClick={() => setPolygonPts((p) => p.slice(0, -1))}
                    className="btn-outline text-[12px] py-1 px-2.5 min-h-[30px]"
                  >
                    <Undo2 size={13} /> Undo
                  </button>
                  <button
                    type="button"
                    disabled={!polygonPts.length}
                    onClick={() => setPolygonPts([])}
                    className="btn-outline text-[12px] py-1 px-2.5 min-h-[30px]"
                  >
                    <Trash2 size={13} /> Clear
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3.5">
            <div className="field">
              <label htmlFor="ex-start">Start time</label>
              <input
                id="ex-start"
                type="datetime-local"
                value={startsAt}
                onChange={(e) => setStartsAt(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="ex-end">Expiration time</label>
              <input
                id="ex-end"
                type="datetime-local"
                value={expiresAt}
                onChange={(e) => setExpiresAt(e.target.value)}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="ex-lang">Notification language</label>
            <select
              id="ex-lang"
              value={language}
              onChange={(e) => setLanguage(e.target.value as Lang)}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी (Hindi)</option>
              <option value="te">తెలుగు (Telugu)</option>
            </select>
          </div>

          <div className="space-y-2">
            <span className="text-[13.5px] font-semibold text-[#0C302A]">Notification channels</span>
            <div className="flex flex-wrap gap-2">
              {([
                ['in_app', 'In-app alert'],
                ['fcm', 'Firebase Web Push'],
                ['demo_sms', 'Demo SMS Inbox (free)'],
              ] as Array<[ExerciseChannel, string]>).map(([key, label]) => (
                <label
                  key={key}
                  className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#C9D0C8] bg-[#FAF9F6] text-[12.5px] cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={channels.includes(key)}
                    onChange={() => toggleChannel(key)}
                    className="accent-[#0E4F4A]"
                  />
                  {label}
                </label>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2 pt-2 border-t border-[#E6EAE5]">
            <button type="button" onClick={() => setPreviewOpen(true)} className="btn-outline text-[13px]">
              <Eye size={14} /> Preview
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void submitExercise('draft')}
              className="btn-outline text-[13px]"
            >
              Save draft
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void submitExercise('scheduled')}
              className="btn-outline text-[13px]"
            >
              Schedule
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => setConfirmActivateOpen(true)}
              className="btn-teal text-[13px]"
            >
              <Play size={14} /> Activate simulation
            </button>
            <Link to="/admin/dashboard" className="btn-outline text-[13px]">
              Cancel
            </Link>
          </div>
        </div>

        {/* Interactive Map Column */}
        <div className="xl:col-span-7 bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-4">
          <div className="flex flex-wrap gap-2">
            <div className="flex-1 min-w-[200px] flex gap-2">
              <input
                type="text"
                placeholder="Search place (e.g., Visakhapatnam beach road)"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && void handleSearchLocation()}
                className="flex-1 min-w-0 px-3 py-2 text-[13.5px] rounded-xl border border-[#C9D0C8]"
              />
              <button type="button" onClick={() => void handleSearchLocation()} className="btn-outline px-3 text-[13px]">
                <Search size={15} /> Search
              </button>
            </div>
            <button type="button" onClick={handleUseMyLocation} className="btn-outline px-3 text-[13px]">
              <Crosshair size={15} /> My location
            </button>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {CITY_PRESETS.map((c) => (
              <button
                key={c.label}
                type="button"
                onClick={() => {
                  setLat(c.lat);
                  setLon(c.lon);
                  setLocationName(c.label);
                  setRecenterKey((k) => k + 1);
                }}
                className="px-2.5 py-1 rounded-full bg-[#F8F8F6] hover:bg-[#E6F2ED] border border-[#DCE2DC] text-[12px] text-[#0C302A]"
              >
                {c.label}
              </button>
            ))}
          </div>

          <AdminSimulationMap
            centerLat={lat}
            centerLon={lon}
            zoom={13}
            recenterKey={recenterKey}
            heightClass="h-[520px]"
            draftCircle={{ lat, lon, radiusMeters, severity }}
            draftPolygon={areaMode === 'polygon' ? polygonPts : undefined}
            onMapClick={handleMapClick}
          />
          <p className="text-[12.5px] text-[#526762]">
            {areaMode === 'polygon'
              ? 'Polygon mode active: click on the map to add vertices. At least 3 points required.'
              : 'Radius mode active: click anywhere on the map to move the simulation center.'}
          </p>
        </div>
      </div>

      {/* Preview Modal */}
      {previewOpen && (
        <div className="fixed inset-0 z-50 bg-[#0C302A]/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-lg w-full p-6 space-y-4 border border-[#DCE2DC]">
            <div className="flex items-center justify-between">
              <span className="text-[11.5px] font-bold bg-[#FFF8E7] text-[#854A0E] border border-[#E7C983] rounded-full px-3 py-0.5">
                SIMULATION — NO REAL EMERGENCY
              </span>
              <button type="button" onClick={() => setPreviewOpen(false)} aria-label="Close">
                <X size={18} />
              </button>
            </div>
            <h2 className="font-display font-bold text-[22px] text-[#0C302A]">{name}</h2>
            <div className="text-[14px] text-[#526762] space-y-1">
              <p><strong>Hazard:</strong> {hazardType.replace('_', ' ')} ({severity})</p>
              <p><strong>Location:</strong> {locationName} ({lat}, {lon})</p>
              <p><strong>Area:</strong> {areaMode === 'circle' ? `${(radiusMeters / 1000).toFixed(2)} km radius` : `${polygonPts.length}-vertex polygon`}</p>
              <p><strong>Language:</strong> {language.toUpperCase()}</p>
              <p><strong>Channels:</strong> {channels.join(', ')}</p>
            </div>
            <button type="button" onClick={() => setPreviewOpen(false)} className="btn-teal w-full justify-center">
              Close preview
            </button>
          </div>
        </div>
      )}

      {/* Explicit Activation Confirmation */}
      {confirmActivateOpen && (
        <div className="fixed inset-0 z-50 bg-[#0C302A]/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4 border border-[#DCE2DC]">
            <h2 className="font-display font-bold text-[20px] text-[#0C302A]">
              Confirm Simulation Activation
            </h2>
            <p className="text-[14px] text-[#526762]">
              This will activate <strong>{name}</strong> as an isolated <strong>SIMULATION — NO REAL EMERGENCY</strong>.
              Only users who explicitly enroll via QR code and consent will be notified. Unrelated users and live NDMA alerts are never affected.
            </p>
            <div className="flex gap-2 justify-end">
              <button type="button" onClick={() => setConfirmActivateOpen(false)} className="btn-outline">
                Cancel
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={() => void submitExercise('active')}
                className="btn-teal"
              >
                {saving ? 'Activating…' : 'Confirm & Activate'}
              </button>
            </div>
          </div>
        </div>
      )}

      {createdQr && (
        <InviteQrModal
          exercise={createdQr.ex}
          token={createdQr.token}
          onClose={() => {
            setCreatedQr(null);
            navigate('/admin/simulations');
          }}
        />
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 4. Simulations List                                                 */
/* ------------------------------------------------------------------ */
export function SimulationsListPage() {
  const [params, setParams] = useSearchParams();
  const filter = params.get('filter') || 'all';
  const [items, setItems] = useState<SimulationExercise[]>([]);
  const [loading, setLoading] = useState(true);
  const [qrState, setQrState] = useState<{ ex: SimulationExercise; token: string } | null>(null);
  const [confirmEx, setConfirmEx] = useState<SimulationExercise | null>(null);
  const { refresh } = useAdminData();

  const load = async () => {
    setLoading(true);
    try {
      const res = await adminApi.listExercises();
      setItems(res.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const filtered = items.filter((e) => {
    if (filter === 'active') return e.status === 'active';
    if (filter === 'scheduled') return e.status === 'scheduled' || e.status === 'draft';
    if (filter === 'history') return ['ended', 'cancelled', 'expired'].includes(e.status);
    return true;
  });

  const handleAction = async (ex: SimulationExercise, action: 'activate' | 'end' | 'cancel' | 'qr') => {
    if (action === 'qr') {
      const res = await adminApi.rotateInvite(ex.id);
      setQrState({ ex, token: res.token });
      return;
    }
    if (action === 'activate') await adminApi.activateExercise(ex.id);
    if (action === 'end') await adminApi.endExercise(ex.id);
    if (action === 'cancel') await adminApi.cancelExercise(ex.id);
    setConfirmEx(null);
    await load();
    await refresh();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">Simulations</h1>
          <p className="text-[14.5px] text-[#526762]">
            All exercises carry the permanent label SIMULATION — NO REAL EMERGENCY.
          </p>
        </div>
        <Link to="/admin/simulations/new" className="btn-teal text-[14px]">
          <PlusCircle size={16} /> Create Simulation
        </Link>
      </div>

      <div className="flex flex-wrap gap-2">
        {['all', 'active', 'scheduled', 'history'].map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setParams(tab === 'all' ? {} : { filter: tab })}
            className={`px-4 py-1.5 rounded-full text-[13px] font-semibold capitalize border ${
              filter === tab
                ? 'bg-[#0E4F4A] text-white border-[#0E4F4A]'
                : 'bg-white text-[#526762] border-[#C9D0C8]'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      <div className="bg-white rounded-2xl border border-[#DCE2DC] overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-[#526762]">Loading simulations…</div>
        ) : filtered.length === 0 ? (
          <div className="p-8 text-center text-[#526762]">No simulations match this filter.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13.5px]">
              <thead className="bg-[#F8F8F6] text-[#526762] border-b border-[#E3E7E2]">
                <tr>
                  <th className="py-3 px-4 font-semibold">Exercise</th>
                  <th className="py-3 px-4 font-semibold">Hazard</th>
                  <th className="py-3 px-4 font-semibold">Area</th>
                  <th className="py-3 px-4 font-semibold">Severity</th>
                  <th className="py-3 px-4 font-semibold">Status</th>
                  <th className="py-3 px-4 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ECEFE9]">
                {filtered.map((ex) => (
                  <tr key={ex.id}>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-[#0C302A]">{ex.name}</div>
                      <div className="text-[12px] text-[#526762]">{ex.locationName}</div>
                    </td>
                    <td className="py-3 px-4 capitalize">{ex.hazardType.replace('_', ' ')}</td>
                    <td className="py-3 px-4">
                      {ex.geometry ? 'Custom polygon' : ex.radiusMeters ? `${(ex.radiusMeters / 1000).toFixed(2)} km` : '—'}
                    </td>
                    <td className="py-3 px-4">
                      <StatusPill value={ex.severity} />
                    </td>
                    <td className="py-3 px-4">
                      <StatusPill value={ex.status} />
                    </td>
                    <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => void handleAction(ex, 'qr')}
                        className="btn-outline text-[12px] py-1 px-2.5 min-h-[30px]"
                      >
                        <QrCode size={12} /> QR
                      </button>
                      {(ex.status === 'draft' || ex.status === 'scheduled') && (
                        <button
                          type="button"
                          onClick={() => setConfirmEx(ex)}
                          className="btn-teal text-[12px] py-1 px-2.5 min-h-[30px]"
                        >
                          Activate
                        </button>
                      )}
                      {ex.status === 'active' && (
                        <button
                          type="button"
                          onClick={() => void handleAction(ex, 'end')}
                          className="btn-outline text-[12px] py-1 px-2.5 min-h-[30px]"
                        >
                          End
                        </button>
                      )}
                      {['draft', 'scheduled', 'active'].includes(ex.status) && (
                        <button
                          type="button"
                          onClick={() => void handleAction(ex, 'cancel')}
                          className="btn-outline text-[12px] py-1 px-2.5 min-h-[30px] text-[#B42318] border-[#F0B4AE]"
                        >
                          Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {confirmEx && (
        <div className="fixed inset-0 z-50 bg-[#0C302A]/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4">
            <h2 className="font-display font-bold text-[20px]">Activate {confirmEx.name}?</h2>
            <p className="text-[14px] text-[#526762]">
              Only enrolled participants who consented will be evaluated and notified. Labelled SIMULATION — NO REAL EMERGENCY.
            </p>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setConfirmEx(null)} className="btn-outline">
                Cancel
              </button>
              <button type="button" onClick={() => void handleAction(confirmEx, 'activate')} className="btn-teal">
                Confirm Activation
              </button>
            </div>
          </div>
        </div>
      )}

      {qrState && (
        <InviteQrModal exercise={qrState.ex} token={qrState.token} onClose={() => setQrState(null)} />
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 5. Interactive Full Map Page                                        */
/* ------------------------------------------------------------------ */
export function AdminMapPage() {
  const { dashboard } = useAdminData();
  const exercises = dashboard?.exercises || [];
  const center = exercises[0]?.center?.coordinates || [83.3185, 17.7285];
  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">
          Interactive Disaster Map
        </h1>
        <p className="text-[14.5px] text-[#526762]">
          Active boundaries shown solid; draft/scheduled shown dashed. Private participant GPS coordinates are not plotted.
        </p>
      </div>
      <AdminSimulationMap
        centerLon={center[0]}
        centerLat={center[1]}
        zoom={11}
        heightClass="h-[620px]"
        exercises={exercises}
      />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 6. Participants (Privacy-Preserving — NO Raw GPS)                   */
/* ------------------------------------------------------------------ */
export function AdminParticipantsPage() {
  const [params] = useSearchParams();
  const affectedOnly = params.get('filter') === 'affected';
  const [rows, setRows] = useState<AdminParticipantRow[]>([]);
  const [privacyNote, setPrivacyNote] = useState('');

  useEffect(() => {
    void adminApi.listParticipants().then((res) => {
      setRows(res.items);
      setPrivacyNote(res.privacyNote);
    });
  }, []);

  const visible = affectedOnly ? rows.filter((r) => r.isAffected) : rows;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">
          {affectedOnly ? 'Affected Participants' : 'Demo Participants'}
        </h1>
        <p className="text-[14px] text-[#526762]">
          {privacyNote || 'Precise participant GPS coordinates are not exposed to administrators.'}
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-[#DCE2DC] overflow-x-auto">
        {visible.length === 0 ? (
          <div className="p-8 text-center text-[#526762]">No matching enrolled participants.</div>
        ) : (
          <table className="w-full text-left text-[13.5px]">
            <thead className="bg-[#F8F8F6] text-[#526762] border-b border-[#E3E7E2]">
              <tr>
                <th className="py-3 px-4 font-semibold">Participant</th>
                <th className="py-3 px-4 font-semibold">Exercise</th>
                <th className="py-3 px-4 font-semibold">Consents</th>
                <th className="py-3 px-4 font-semibold">Boundary Match</th>
                <th className="py-3 px-4 font-semibold">Safety Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEFE9]">
              {visible.map((r) => (
                <tr key={`${r.exerciseId}-${r.userId}`}>
                  <td className="py-3 px-4 font-medium text-[#0C302A]">{r.displayName}</td>
                  <td className="py-3 px-4">{r.exerciseName}</td>
                  <td className="py-3 px-4 text-[12px] text-[#526762]">
                    Loc: {r.consentLocation ? 'Yes' : 'No'} · Push: {r.consentNotifications ? 'Yes' : 'No'}
                  </td>
                  <td className="py-3 px-4">
                    {r.isAffected ? (
                      <span className="inline-flex px-2.5 py-0.5 rounded-full text-[11.5px] font-semibold bg-[#FFF8E7] text-[#854A0E] border border-[#E7C983]">
                        Inside ({r.matchLevel || 'matched'})
                      </span>
                    ) : (
                      <span className="text-[#526762]">Not inside / awaiting</span>
                    )}
                  </td>
                  <td className="py-3 px-4">
                    <StatusPill value={r.latestResponse} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 7. Safety Check-Ins                                                 */
/* ------------------------------------------------------------------ */
export function AdminCheckinsPage() {
  const [rows, setRows] = useState<ExerciseResponseRow[]>([]);
  useEffect(() => {
    void adminApi.listCheckins().then((r) => setRows(r.items));
  }, []);
  return (
    <div className="space-y-4">
      <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">Safety Check-Ins</h1>
      <div className="bg-white rounded-2xl border border-[#DCE2DC] divide-y divide-[#ECEFE9]">
        {rows.length === 0 ? (
          <div className="p-8 text-center text-[#526762]">No safety responses yet.</div>
        ) : (
          rows.map((r) => (
            <div key={r.id} className="p-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="font-semibold text-[#0C302A]">{r.displayName}</div>
                <div className="text-[12.5px] text-[#526762]">
                  {new Date(r.respondedAt).toLocaleString()} {r.note ? `· "${r.note}"` : ''}
                </div>
              </div>
              <StatusPill value={r.status} />
            </div>
          ))
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 8. Simulated SOS Requests                                           */
/* ------------------------------------------------------------------ */
export function AdminSosPage() {
  const [rows, setRows] = useState<ExerciseSosRow[]>([]);
  const { refresh } = useAdminData();

  const load = () => adminApi.listSos().then((r) => setRows(r.items));
  useEffect(() => {
    void load();
  }, []);

  const handleAck = async (id: string) => {
    await adminApi.acknowledgeSos(id);
    await load();
    await refresh();
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">
          Simulated SOS Requests
        </h1>
        <p className="text-[14px] text-[#526762]">
          Strictly demonstration-mode requests. Never automatically contacts 112 or emergency services.
        </p>
      </div>
      <div className="space-y-3">
        {rows.length === 0 ? (
          <div className="bg-white rounded-2xl border border-[#DCE2DC] p-8 text-center text-[#526762]">
            No simulated SOS requests.
          </div>
        ) : (
          rows.map((s) => (
            <div
              key={s.id}
              className="bg-white rounded-2xl border border-[#F0B4AE] p-5 flex flex-wrap items-center justify-between gap-4"
            >
              <div className="flex gap-3">
                <ShieldAlert className="text-[#B42318] shrink-0 mt-0.5" size={20} />
                <div>
                  <div className="font-bold text-[#0C302A]">{s.displayName}</div>
                  <div className="text-[13.5px] text-[#526762]">{s.message}</div>
                  <div className="text-[12px] text-[#6B7E79] mt-0.5">
                    {new Date(s.createdAt).toLocaleString()}
                    {s.acknowledgedBy
                      ? Array.isArray(s.acknowledgedBy) && s.acknowledgedBy.length > 0
                        ? ` · Acknowledged by ${s.acknowledgedBy.map((a) => a.displayName).join(', ')}`
                        : typeof s.acknowledgedBy === 'string'
                        ? ` · Acknowledged by ${s.acknowledgedBy}`
                        : ''
                      : ''}
                  </div>
                </div>
              </div>
              {s.status === 'active' ? (
                <button type="button" onClick={() => void handleAck(s.id)} className="btn-teal text-[13px]">
                  <CheckCircle2 size={14} /> Acknowledge
                </button>
              ) : (
                <StatusPill value={s.status} />
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 9. Notification Centre & Push History                               */
/* ------------------------------------------------------------------ */
export function AdminPushHistoryPage() {
  const [rows, setRows] = useState<PushNotificationRow[]>([]);
  useEffect(() => {
    void adminApi.listPushHistory().then((r) => setRows(r.items));
  }, []);

  const counts = rows.reduce<Record<string, number>>((acc, r) => {
    acc[r.status] = (acc[r.status] || 0) + 1;
    return acc;
  }, {});

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">
          Push Notification History &amp; Delivery Status
        </h1>
        <p className="text-[14px] text-[#526762]">
          Provider acceptance is tracked separately from confirmed device acknowledgement and opens.
        </p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {['queued', 'submitted', 'provider_accepted', 'device_acknowledged', 'failed'].map((st) => (
          <div key={st} className="bg-white rounded-2xl border border-[#DCE2DC] p-3.5">
            <div className="text-[11.5px] font-medium text-[#526762] capitalize">
              {st.replace(/_/g, ' ')}
            </div>
            <div className="font-display font-bold text-[24px] text-[#0C302A]">
              {counts[st] || 0}
            </div>
          </div>
        ))}
      </div>

      <div className="bg-white rounded-2xl border border-[#DCE2DC] overflow-x-auto">
        {rows.length === 0 ? (
          <div className="p-8 text-center text-[#526762]">No push notifications recorded yet.</div>
        ) : (
          <table className="w-full text-left text-[13px]">
            <thead className="bg-[#F8F8F6] text-[#526762] border-b border-[#E3E7E2]">
              <tr>
                <th className="py-3 px-4 font-semibold">Title</th>
                <th className="py-3 px-4 font-semibold">Lang</th>
                <th className="py-3 px-4 font-semibold">Status</th>
                <th className="py-3 px-4 font-semibold">Time</th>
                <th className="py-3 px-4 font-semibold">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEFE9]">
              {rows.map((p) => (
                <tr key={p.id}>
                  <td className="py-3 px-4 font-medium text-[#0C302A]">{p.title}</td>
                  <td className="py-3 px-4 uppercase">{p.lang}</td>
                  <td className="py-3 px-4">
                    <StatusPill value={p.status} />
                  </td>
                  <td className="py-3 px-4 text-[#526762] whitespace-nowrap">
                    {new Date(p.createdAt).toLocaleString()}
                  </td>
                  <td className="py-3 px-4 text-[12px] text-[#526762]">
                    {p.lastError || p.providerMessageId || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 10. System Status, Feeds, Audit & Settings                          */
/* ------------------------------------------------------------------ */
export function AdminSystemPage({ view }: { view: 'feeds' | 'health' | 'settings' }) {
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void adminApi
      .getSystemStatus()
      .then(setStatus)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-6 text-[#526762]">Loading system status…</div>;

  return (
    <div className="space-y-5">
      <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">
        {view === 'feeds'
          ? 'Official Alert Feed Status'
          : view === 'health'
          ? 'System Health'
          : 'Admin & Firebase Push Settings'}
      </h1>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-2">
          <h2 className="font-display font-bold text-[17px]">NDMA SACHET Official Feed</h2>
          <p className="text-[13.5px] text-[#526762]">Status: <strong>{status?.sachet?.status || 'unknown'}</strong></p>
          <p className="text-[13px] text-[#526762]">Last sync: {status?.sachet?.lastRetrievedAt || 'Not synced yet'}</p>
        </div>
        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-2">
          <h2 className="font-display font-bold text-[17px]">Firebase Cloud Messaging (Free Web Push)</h2>
          <p className="text-[13.5px] text-[#526762]">Status: <strong>{status?.fcm?.status || 'unconfigured'}</strong></p>
          <p className="text-[13px] text-[#526762]">Tier: {status?.fcm?.costTier}</p>
          {status?.fcm?.error && <p className="text-[12px] text-[#854A0E]">{status.fcm.error}</p>}
        </div>
        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-2">
          <h2 className="font-display font-bold text-[17px]">MongoDB Atlas</h2>
          <p className="text-[13.5px] text-[#526762]">Status: <strong>{status?.database?.status || 'unknown'}</strong></p>
          <p className="text-[13px] text-[#526762]">Latency: {status?.database?.latencyMs ?? '—'} ms</p>
        </div>
        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-2">
          <h2 className="font-display font-bold text-[17px]">SMS Adapter (Kept Free/Disabled)</h2>
          <p className="text-[13.5px] text-[#526762]">Enabled: <strong>{status?.sms?.enabled ? 'Yes' : 'No (demo inbox)'}</strong></p>
          <p className="text-[13px] text-[#526762]">Admin WebSockets connected: {status?.adminWsConnections ?? 0}</p>
        </div>
      </div>

      {view === 'settings' && (
        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-5 space-y-2 text-[13.5px] text-[#526762]">
          <h2 className="font-display font-bold text-[17px] text-[#0C302A]">
            Security &amp; Credential Separation
          </h2>
          <p>• Service account JSON stays strictly on the FastAPI backend via <code className="font-mono text-[12px]">FIREBASE_CREDENTIALS_PATH</code> or <code className="font-mono text-[12px]">FIREBASE_SERVICE_ACCOUNT_JSON</code>.</p>
          <p>• Paid SMS remains disabled (<code className="font-mono text-[12px]">SMS_ENABLED=false</code>); Demo SMS Inbox captures simulated texts for free evaluation.</p>
          <p>• Platform administrators cannot view raw private GPS coordinates of participants.</p>
        </div>
      )}
    </div>
  );
}

export function AdminDiagnosticsPage() {
  const [rows, setRows] = useState<AdminDiagnosticRow[]>([]);
  const [privacyNote, setPrivacyNote] = useState('');
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    void adminApi
      .listDiagnostics()
      .then((res) => {
        setRows(res.items);
        setPrivacyNote(res.privacyNote);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">
            Simulation Diagnostics
          </h1>
          <p className="text-[14px] text-[#526762]">
            Authorized evaluation trace showing calculated Haversine distance, boundary decision, eligibility, push status, and skip reasons. {privacyNote}
          </p>
        </div>
        <button type="button" onClick={load} className="btn-outline text-[13.5px]">
          <RefreshCw size={14} aria-hidden="true" /> Refresh
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-[#DCE2DC] overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-[#526762]">Loading diagnostics…</div>
        ) : rows.length === 0 ? (
          <div className="p-8 text-center text-[#526762]">
            No geofence evaluations recorded yet. Enroll a participant and submit a location check.
          </div>
        ) : (
          <table className="w-full text-left text-[12.5px]">
            <thead className="bg-[#F8F8F6] text-[#526762] border-b border-[#E3E7E2]">
              <tr>
                <th className="py-3 px-3 font-semibold">Time</th>
                <th className="py-3 px-3 font-semibold">Participant</th>
                <th className="py-3 px-3 font-semibold">Hazard / Shape</th>
                <th className="py-3 px-3 font-semibold">Distance</th>
                <th className="py-3 px-3 font-semibold">Accuracy</th>
                <th className="py-3 px-3 font-semibold">Match</th>
                <th className="py-3 px-3 font-semibold">Alert</th>
                <th className="py-3 px-3 font-semibold">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEFE9]">
              {rows.map((d) => (
                <tr key={d.id}>
                  <td className="py-2.5 px-3 whitespace-nowrap text-[#526762]">
                    {new Date(d.createdAt).toLocaleTimeString()}
                  </td>
                  <td className="py-2.5 px-3 font-medium text-[#0C302A]">
                    {d.displayName || d.participantId.slice(0, 8)}
                    <div className="text-[11px] text-[#6B7E79]">{d.locationSource}</div>
                  </td>
                  <td className="py-2.5 px-3 capitalize">
                    {(d.hazardType || '').replace('_', ' ')} · {d.boundaryType}
                    {d.radiusMeters ? ` (${(d.radiusMeters / 1000).toFixed(1)} km)` : ''}
                  </td>
                  <td className="py-2.5 px-3 tabular-nums">
                    {d.calculatedDistanceMeters != null ? `${Math.round(d.calculatedDistanceMeters)} m` : '—'}
                  </td>
                  <td className="py-2.5 px-3 tabular-nums">
                    {d.accuracyMeters != null ? `±${Math.round(d.accuracyMeters)} m` : '—'}
                  </td>
                  <td className="py-2.5 px-3">
                    {d.inside ? (
                      <span className="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#FFF8E7] text-[#854A0E] border border-[#E7C983]">
                        {d.uncertain ? 'Uncertain' : 'Inside'}
                      </span>
                    ) : (
                      <span className="inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#F1F5F9] text-[#475569] border border-[#CBD5E1]">
                        Outside
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-3">
                    {d.notificationGenerated ? `Yes (${d.providerStatus || 'queued'})` : 'No'}
                    {d.familyNotifiedCount ? ` · +${d.familyNotifiedCount} fam` : ''}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-[11px] text-[#394E49]">{d.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export function AdminAuditPage() {
  const [rows, setRows] = useState<AdminAuditRow[]>([]);
  useEffect(() => {
    void adminApi.listAuditLogs().then((r) => setRows(r.items));
  }, []);
  return (
    <div className="space-y-4">
      <h1 className="font-display font-extrabold text-[28px] text-[#0C302A]">Audit History</h1>
      <div className="bg-white rounded-2xl border border-[#DCE2DC] divide-y divide-[#ECEFE9]">
        {rows.length === 0 ? (
          <div className="p-8 text-center text-[#526762]">No audit records logged yet.</div>
        ) : (
          rows.map((a) => (
            <div key={a.id} className="p-4">
              <div className="font-semibold text-[14px] text-[#0C302A]">{a.summary}</div>
              <div className="text-[12px] text-[#526762]">
                {a.action} · {a.actorEmail || a.adminEmail || 'admin'} · {new Date(a.createdAt).toLocaleString()}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
