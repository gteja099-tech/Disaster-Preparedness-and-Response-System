import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  Crosshair,
  LogOut,
  MapPin,
  ShieldAlert,
} from 'lucide-react';
import {
  adminApi,
  type ExerciseResponseRow,
  type ParticipantEnrollment,
  type ParticipantSafetyStatus,
  type SimulationExercise,
} from '../api/adminClient';
import { enablePushNotifications, getClientFcmStatus } from '../services/fcm';
import { useApp } from '../services/appContext';
import { AdminSimulationMap } from './admin/AdminMap';

export function ExerciseJoinPage() {
  const [params] = useSearchParams();
  const token = params.get('token') || '';
  const { user, authChecked } = useApp();
  const navigate = useNavigate();

  const [displayName, setDisplayName] = useState(user?.name || '');
  const [consentLocation, setConsentLocation] = useState(false);
  const [consentNotifications, setConsentNotifications] = useState(false);
  const [pushMessage, setPushMessage] = useState<string | null>(null);
  const [joining, setJoining] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fcmCfg] = useState(() => getClientFcmStatus());

  useEffect(() => {
    if (user?.name && !displayName) setDisplayName(user.name);
  }, [user, displayName]);

  if (!authChecked) {
    return <div className="max-w-xl mx-auto p-10 text-[#526762]">Checking session…</div>;
  }

  if (!user) {
    const returnTo = `/exercise/join${token ? `?token=${encodeURIComponent(token)}` : ''}`;
    return (
      <div className="max-w-lg mx-auto px-4 py-12">
        <div className="bg-white rounded-3xl border border-[#DCE2DC] p-7 space-y-5 text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF8E7] border border-[#E7C983] text-[#854A0E] px-3 py-1 text-[12px] font-bold">
            <AlertTriangle size={14} /> SIMULATION — NO REAL EMERGENCY
          </span>
          <h1 className="font-display font-extrabold text-[26px] text-[#0C302A]">
            Sign in to Join Disaster Exercise
          </h1>
          <p className="text-[15px] text-[#526762]">
            Please sign in with an individual participant account before enrolling in this controlled drill.
          </p>
          <div className="flex flex-wrap justify-center gap-3">
            <Link to={`/login?next=${encodeURIComponent(returnTo)}`} className="btn-teal">
              Sign in
            </Link>
            <Link to={`/register?next=${encodeURIComponent(returnTo)}`} className="btn-outline">
              Create account
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const handleEnablePush = async () => {
    const res = await enablePushNotifications();
    setPushMessage(res.message);
    if (res.ok) setConsentNotifications(true);
  };

  const handleJoin = async () => {
    if (!token.trim()) {
      setError('Missing invitation token. Scan the QR code shared by the exercise administrator.');
      return;
    }
    setError(null);
    setJoining(true);
    try {
      const joined = await adminApi.joinExercise({
        token: token.trim(),
        consentLocation,
        consentNotifications,
        displayName: displayName.trim() || user.name,
      });
      navigate(`/exercise/${joined.exercise.id}`, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not join exercise.');
    } finally {
      setJoining(false);
    }
  };

  return (
    <div className="max-w-xl mx-auto px-4 sm:px-6 py-8 space-y-5">
      <div className="bg-white rounded-3xl border border-[#DCE2DC] p-6 sm:p-7 space-y-5">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF8E7] border border-[#E7C983] text-[#854A0E] px-3 py-1 text-[12px] font-bold">
          <AlertTriangle size={14} /> SIMULATION — NO REAL EMERGENCY
        </span>
        <div>
          <h1 className="font-display font-extrabold text-[26px] text-[#0C302A]">
            Join Controlled Disaster Exercise
          </h1>
          <p className="text-[14.5px] text-[#526762] mt-1">
            Only participants who explicitly agree receive simulation notifications. You can withdraw anytime.
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-[#FFF3F2] border border-[#F0B4AE] px-3.5 py-2.5 text-[13.5px] text-[#B42318]">
            {error}
          </div>
        )}

        <div className="field">
          <label htmlFor="enr-name">Display name for this exercise</label>
          <input
            id="enr-name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="Your name"
          />
        </div>

        <div className="space-y-3">
          <label className="flex items-start gap-3 p-3.5 rounded-2xl border border-[#DCE2DC] bg-[#FAF9F6] cursor-pointer">
            <input
              type="checkbox"
              checked={consentLocation}
              onChange={(e) => setConsentLocation(e.target.checked)}
              className="mt-1 accent-[#0E4F4A]"
            />
            <span className="text-[13.5px] text-[#0C302A]">
              <strong>Allow location matching for this exercise.</strong> Temporary coordinates are matched against the simulation boundary and automatically expire. Platform admins only see whether you are affected, never raw GPS.
            </span>
          </label>

          <label className="flex items-start gap-3 p-3.5 rounded-2xl border border-[#DCE2DC] bg-[#FAF9F6] cursor-pointer">
            <input
              type="checkbox"
              checked={consentNotifications}
              onChange={(e) => setConsentNotifications(e.target.checked)}
              className="mt-1 accent-[#0E4F4A]"
            />
            <span className="text-[13.5px] text-[#0C302A]">
              <strong>Allow simulation push notifications.</strong> Notifications always begin with <code>SIMULATION —</code> and never contact real emergency services.
            </span>
          </label>
        </div>

        <div className="rounded-2xl border border-[#DCE2DC] p-4 space-y-2.5 bg-[#F8F8F6]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-[13.5px] font-semibold text-[#0C302A] flex items-center gap-1.5">
              <Bell size={15} /> Browser Push Notifications
            </div>
            <button type="button" onClick={() => void handleEnablePush()} className="btn-outline text-[12.5px] py-1 px-3 min-h-[34px]">
              Enable Notifications
            </button>
          </div>
          {!fcmCfg.configured && (
            <p className="text-[12px] text-[#854A0E]">
              Firebase Web Push keys are not configured in this environment yet — in-app alerts and the Demo SMS Inbox remain fully active.
            </p>
          )}
          {pushMessage && <p className="text-[12.5px] text-[#0E4F4A]">{pushMessage}</p>}
        </div>

        <button
          type="button"
          disabled={joining}
          onClick={() => void handleJoin()}
          className="btn-teal w-full justify-center"
        >
          {joining ? 'Enrolling…' : 'Agree & Join Exercise'}
        </button>
      </div>
    </div>
  );
}

export function ExerciseAlertPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [exercise, setExercise] = useState<SimulationExercise | null>(null);
  const [enrollment, setEnrollment] = useState<ParticipantEnrollment | null>(null);
  const [responses, setResponses] = useState<ExerciseResponseRow[]>([]);
  const [householdReminders, setHouseholdReminders] = useState<string[]>([]);
  const [matchResult, setMatchResult] = useState<{
    affected: boolean;
    distanceMeters?: number | null;
    matchLevel?: string | null;
  } | null>(null);
  const [simLat, setSimLat] = useState('');
  const [simLon, setSimLon] = useState('');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!id) return;
    try {
      const res = await adminApi.getExerciseDetail(id);
      setExercise(res.exercise);
      setEnrollment(res.enrollment);
      setResponses(res.myResponses);
      setHouseholdReminders(res.householdReminders || []);
      const c = res.exercise.center?.coordinates;
      if (c && !simLat) {
        setSimLon(String(c[0]));
        setSimLat(String(c[1]));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load exercise.');
    }
  };

  useEffect(() => {
    void load();
  }, [id]);

  const checkLocation = async (source: 'gps' | 'simulated', lat: number, lon: number, acc?: number) => {
    if (!id) return;
    setBusy(true);
    setError(null);
    try {
      const res = await adminApi.submitExerciseLocation(id, {
        lat,
        lon,
        accuracyMeters: acc ?? (source === 'simulated' ? 25 : null),
        source,
      });
      setMatchResult(res);
      setStatusMsg(
        res.affected
          ? `SIMULATION MATCH: Inside affected area (${res.matchLevel || 'matched'}). Review precautions below and confirm your safety.`
          : `Outside simulated area${res.distanceMeters ? ` (~${(res.distanceMeters / 1000).toFixed(2)} km away)` : ''}. Outside a warning boundary never guarantees real-world safety.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Location check failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setError('Geolocation is unavailable on this browser.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => void checkLocation('gps', pos.coords.latitude, pos.coords.longitude, pos.coords.accuracy),
      () => setError('Location permission denied. You can use the labelled simulated location option for testing.')
    );
  };

  const handleRespond = async (status: ParticipantSafetyStatus) => {
    if (!id) return;
    setBusy(true);
    setError(null);
    try {
      const r = await adminApi.respondExercise(id, { status });
      setResponses((prev) => [r, ...prev]);
      setStatusMsg(`Safety status recorded: ${status.replace(/_/g, ' ')}. Admin dashboard updated.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save response.');
    } finally {
      setBusy(false);
    }
  };

  const handleSos = async () => {
    if (!id) return;
    setBusy(true);
    try {
      const res = await adminApi.triggerExerciseSos(id, 'Simulated assistance request from exercise screen');
      setStatusMsg(res.disclaimer);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send simulated SOS.');
    } finally {
      setBusy(false);
    }
  };

  const handleWithdraw = async () => {
    if (!id) return;
    await adminApi.withdrawExercise(id);
    navigate('/dashboard');
  };

  if (error && !exercise) {
    return (
      <div className="max-w-xl mx-auto px-4 py-12 text-center space-y-3">
        <div className="rounded-2xl bg-[#FFF3F2] border border-[#F0B4AE] p-5 text-[#B42318]">{error}</div>
        <Link to="/dashboard" className="btn-outline">Go to dashboard</Link>
      </div>
    );
  }

  if (!exercise) return <div className="max-w-xl mx-auto p-10 text-[#526762]">Loading simulation…</div>;

  const coords = exercise.center?.coordinates || [83.3185, 17.7285];

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-5">
      {/* Permanent simulation banner */}
      <div className="rounded-2xl bg-[#FFF8E7] border-2 border-[#E7C983] p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 text-[#854A0E] font-extrabold text-[14px] tracking-wide">
          <AlertTriangle size={20} className="shrink-0" />
          SIMULATION — NO REAL EMERGENCY
        </div>
        <span className="text-[12px] font-semibold text-[#854A0E] uppercase">
          Status: {exercise.status} · Severity: {exercise.severity}
        </span>
      </div>

      {statusMsg && (
        <div className="rounded-2xl bg-[#E6F2ED] border border-[#B6D9CC] p-4 text-[14px] text-[#0E4F4A] font-medium">
          {statusMsg}
        </div>
      )}
      {error && (
        <div className="rounded-2xl bg-[#FFF3F2] border border-[#F0B4AE] p-4 text-[14px] text-[#B42318]">
          {error}
        </div>
      )}

      <div className="bg-white rounded-3xl border border-[#DCE2DC] p-6 space-y-4">
        <div>
          <h1 className="font-display font-extrabold text-[26px] sm:text-[32px] text-[#0C302A]">
            {exercise.name}
          </h1>
          <p className="text-[14.5px] text-[#526762] mt-1 capitalize">
            {exercise.hazardType.replace('_', ' ')} · {exercise.locationName} · Valid until{' '}
            {new Date(exercise.expiresAt).toLocaleString()}
          </p>
        </div>

        {/* Large accessible safety confirmation buttons */}
        <div className="space-y-2.5">
          <h2 className="font-display font-bold text-[17px] text-[#0C302A]">
            Confirm your safety status (simulation)
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRespond('safe')}
              className="py-4 px-5 rounded-2xl bg-[#0E4F4A] hover:bg-[#0C302A] text-white font-bold text-[16px] flex items-center justify-center gap-2 transition-colors"
            >
              <CheckCircle2 size={20} /> I'm Safe
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRespond('help_needed')}
              className="py-4 px-5 rounded-2xl bg-[#FFF8E7] hover:bg-[#FDEFC7] text-[#854A0E] border-2 border-[#E7C983] font-bold text-[16px]"
            >
              I Need Help
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRespond('cannot_move')}
              className="py-4 px-5 rounded-2xl bg-[#FFF3F2] hover:bg-[#FFE4E2] text-[#B42318] border-2 border-[#F0B4AE] font-bold text-[16px]"
            >
              I Cannot Move
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRespond('contact_me')}
              className="py-4 px-5 rounded-2xl bg-[#EFF6FF] hover:bg-[#DBEAFE] text-[#1D4ED8] border-2 border-[#BFDBFE] font-bold text-[16px]"
            >
              Contact Me
            </button>
          </div>
        </div>

        {/* Reviewed Precautions */}
        <div className="rounded-2xl bg-[#F8F8F6] border border-[#E3E7E2] p-5 space-y-3">
          <h2 className="font-display font-bold text-[17px] text-[#0C302A]">
            Reviewed Preparedness Precautions
          </h2>
          <ul className="list-disc pl-5 space-y-1.5 text-[14.5px] text-[#394E49]">
            {(exercise.precautionSet || []).map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ul>
          {exercise.precautionSources && exercise.precautionSources.length > 0 && (
            <div className="pt-2 border-t border-[#E3E7E2] text-[12px] text-[#526762]">
              <span className="font-semibold">Sources: </span>
              {exercise.precautionSources.map((src, i) => (
                <span key={src.id || i}>
                  {i > 0 ? ' · ' : ''}
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-[#0E4F4A] underline"
                  >
                    {src.publisher || src.title}
                  </a>
                </span>
              ))}
            </div>
          )}
        </div>

        {householdReminders.length > 0 && (
          <div className="rounded-2xl bg-[#E6F2ED] border border-[#B6D9CC] p-5 space-y-2">
            <h2 className="font-display font-bold text-[16px] text-[#0C302A]">
              Personalized Household Reminders
            </h2>
            <ul className="list-disc pl-5 space-y-1 text-[14px] text-[#0E4F4A]">
              {householdReminders.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Location matching */}
      {enrollment?.consentLocation && (
        <div className="bg-white rounded-3xl border border-[#DCE2DC] p-6 space-y-4">
          <h2 className="font-display font-bold text-[19px] text-[#0C302A] flex items-center gap-2">
            <MapPin size={18} className="text-[#0E4F4A]" /> Check Location Against Exercise Boundary
          </h2>
          <div className="flex flex-wrap gap-2.5">
            <button type="button" disabled={busy} onClick={handleUseGps} className="btn-teal text-[13.5px]">
              <Crosshair size={15} /> Use My Real GPS
            </button>
          </div>
          <div className="rounded-xl bg-[#FAF9F6] border border-[#DCE2DC] p-3.5 space-y-2">
            <div className="text-[12px] font-semibold text-[#526762]">
              Simulated location test option (explicitly labelled)
            </div>
            <div className="flex flex-wrap gap-2 items-center">
              <input
                type="number"
                step="0.0001"
                value={simLat}
                onChange={(e) => setSimLat(e.target.value)}
                aria-label="Simulated latitude"
                className="w-32 px-3 py-1.5 text-[13px] rounded-lg border border-[#C9D0C8]"
              />
              <input
                type="number"
                step="0.0001"
                value={simLon}
                onChange={(e) => setSimLon(e.target.value)}
                aria-label="Simulated longitude"
                className="w-32 px-3 py-1.5 text-[13px] rounded-lg border border-[#C9D0C8]"
              />
              <button
                type="button"
                disabled={busy}
                onClick={() => void checkLocation('simulated', Number(simLat), Number(simLon))}
                className="btn-outline text-[12.5px] py-1.5 px-3 min-h-[34px]"
              >
                Test simulated point
              </button>
            </div>
          </div>
          {matchResult && (
            <div className="text-[13.5px] font-medium text-[#0C302A]">
              Latest match: {matchResult.affected ? 'INSIDE simulated area' : 'OUTSIDE simulated area'}
            </div>
          )}
          <AdminSimulationMap
            centerLon={coords[0]}
            centerLat={coords[1]}
            zoom={12}
            heightClass="h-[300px]"
            exercises={[exercise]}
          />
        </div>
      )}

      {/* Actions footer */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          disabled={busy}
          onClick={() => void handleSos()}
          className="btn-outline text-[#B42318] border-[#F0B4AE] hover:bg-[#FFF3F2]"
        >
          <ShieldAlert size={16} /> Send Simulated SOS (Demo Only)
        </button>
        <div className="flex gap-2">
          <Link to="/family/map" className="btn-outline">View family status</Link>
          <button type="button" onClick={() => void handleWithdraw()} className="btn-outline">
            <LogOut size={15} /> Withdraw
          </button>
        </div>
      </div>

      {responses.length > 0 && (
        <div className="bg-white rounded-2xl border border-[#DCE2DC] p-4 text-[13px] text-[#526762]">
          Latest recorded response: <strong className="text-[#0C302A] capitalize">{responses[0].status.replace(/_/g, ' ')}</strong> at{' '}
          {new Date(responses[0].respondedAt).toLocaleString()}
        </div>
      )}
    </div>
  );
}
