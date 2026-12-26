import { useCallback, useEffect, useState } from 'react';
import { Bell, Lock, MessageSquareWarning } from 'lucide-react';
import { Link } from 'react-router-dom';
import { safetyApi, type NotificationItem, type OutboxItem } from '../api/safetyClient';
import { PageContainer, PageTitle } from '../components/layout/PageContainer';
import { EmptyState, NoticeBanner, StatusPill } from '../components/ui/SaathiUI';
import { useApp } from '../services/appContext';

// ------------------------------------------------------------------ #
// 1. Alert History (/notifications)
// ------------------------------------------------------------------ #
export function AlertHistoryPage() {
  const { user } = useApp();
  const [items, setItems] = useState<NotificationItem[]>([]);

  const load = useCallback(async () => {
    if (!user) return;
    const res = await safetyApi.listNotifications();
    setItems(res.items);
  }, [user]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!user) {
    return (
      <PageContainer size="md">
        <EmptyState icon={<Bell size={24} />} title="Sign in to view alert history" description="Your personal disaster warning notices, check-in requests, and SOS events appear here." action={<Link to="/login" className="btn-teal">Sign in</Link>} />
      </PageContainer>
    );
  }

  return (
    <PageContainer size="lg" className="space-y-6">
      <PageTitle
        eyebrow="Notifications"
        title="Alert History"
        description="Deduplicated warning notifications, family check-ins, and SOS records delivered to your account."
      />
      <div className="bg-white border border-[#DCE2DC] rounded-2xl p-6">
        {items.length === 0 ? (
          <p className="text-[15px] text-[#526762]">No notifications recorded yet.</p>
        ) : (
          <ul className="divide-y divide-[#ECEFE9]">
            {items.map((n) => (
              <li key={n.id} className="py-4 flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1 max-w-2xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill tone={n.isDemo ? 'warning' : n.severity === 'extreme' || n.severity === 'severe' ? 'danger' : 'neutral'}>
                      {n.isDemo ? 'SIMULATION' : n.severity}
                    </StatusPill>
                    <p className="font-semibold text-[15.5px] text-[#0C302A]">{n.title}</p>
                  </div>
                  <p className="text-[14px] text-[#526762]">{n.body}</p>
                  <p className="text-[12.5px] text-[#667873]">{n.createdAt}</p>
                </div>
                {!n.read && (
                  <button type="button" onClick={async () => { await safetyApi.markNotificationRead(n.id); await load(); }} className="btn-outline text-[13px] py-1 px-3 min-h-[34px]">
                    Mark read
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 2. SMS Preferences & Demo Outbox (/notifications/sms)
// ------------------------------------------------------------------ #
export function SmsPreferencesPage() {
  const { user } = useApp();
  const [prefs, setPrefs] = useState<any>(null);
  const [outbox, setOutbox] = useState<OutboxItem[]>([]);
  const [smsStatus, setSmsStatus] = useState<any>(null);
  const [phone, setPhone] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!user) return;
    const [p, ob] = await Promise.all([safetyApi.getNotificationPrefs(), safetyApi.listOutbox()]);
    setPrefs(p);
    setOutbox(ob.items);
    setSmsStatus(ob.smsStatus);
  }, [user]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!user) {
    return (
      <PageContainer size="md">
        <EmptyState icon={<MessageSquareWarning size={24} />} title="Sign in to manage SMS alerts" description="Configure your masked mobile number, alert language, and opt-in consent." action={<Link to="/login" className="btn-teal">Sign in</Link>} />
      </PageContainer>
    );
  }

  async function save(patch: any) {
    setErr(null);
    setMsg(null);
    try {
      await safetyApi.patchNotificationPrefs(patch);
      setMsg('Preferences saved.');
      setPhone('');
      await load();
    } catch (e: any) {
      setErr(e.message);
    }
  }

  return (
    <PageContainer size="lg" className="space-y-6">
      <PageTitle
        eyebrow="Notifications"
        title="SMS Preferences"
        description="Opt-in location-based SMS notifications using reviewed multilingual templates. Raw phone numbers are never exposed or logged."
      />

      {smsStatus && !smsStatus.liveConfigured && (
        <NoticeBanner tone="warning" title="Live SMS delivery disabled (demonstration inbox active)">
          MSG91 Indian DLT credentials are not configured. Messages below are shown as <strong>demo_only</strong> previews — no real SMS is sent or falsely marked delivered.
        </NoticeBanner>
      )}
      {err && <NoticeBanner tone="danger">{err}</NoticeBanner>}
      {msg && <NoticeBanner tone="success">{msg}</NoticeBanner>}

      {prefs && (
        <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="field">
              <label htmlFor="sms-phone">Mobile number (India, 10 digits)</label>
              <input id="sms-phone" placeholder={prefs.phoneMasked || '9876543210'} value={phone} onChange={(e) => setPhone(e.target.value)} />
              {prefs.phoneMasked && <span className="text-[12.5px] text-[#526762]">Saved (masked): {prefs.phoneMasked}</span>}
            </div>
            <div className="field">
              <label htmlFor="sms-lang">Preferred alert language</label>
              <select id="sms-lang" value={prefs.language || 'en'} onChange={(e) => void save({ language: e.target.value })}>
                <option value="en">English</option>
                <option value="hi">हिन्दी</option>
                <option value="te">తెలుగు</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button type="button" onClick={() => void save({ phoneNumber: phone, verifyPhoneConfirm: true })} disabled={!phone.trim()} className="btn-teal">
              Save masked number
            </button>
            <button type="button" onClick={() => void save({ smsEnabled: !prefs.smsEnabled })} className="btn-outline">
              {prefs.smsEnabled ? 'Disable SMS alerts' : 'Enable SMS alerts'}
            </button>
          </div>
        </section>
      )}

      <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-3">
        <h2 className="font-display font-bold text-[18px] text-[#0C302A]">Demonstration SMS Inbox ({outbox.length})</h2>
        {outbox.length === 0 ? (
          <p className="text-[14px] text-[#526762]">No queued or preview SMS messages yet.</p>
        ) : (
          <ul className="space-y-3">
            {outbox.map((o) => (
              <li key={o.id} className="p-4 rounded-xl border border-[#DCE2DC] bg-[#F8F8F6] space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <StatusPill tone={o.status === 'demo_only' ? 'warning' : 'neutral'}>{o.status}</StatusPill>
                  <span className="text-[12.5px] text-[#526762]">{o.category} · {o.recipientMasked}</span>
                </div>
                <p className="text-[14px] text-[#0C302A]">{o.message}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 3. Location Privacy & Consents (/notifications/privacy)
// ------------------------------------------------------------------ #
const CONSENT_SCOPES = [
  { scope: 'location_access', title: 'Accessing current location', desc: 'Allow browser GPS reads only when you press a button.' },
  { scope: 'family_location_share', title: 'Sharing location with family', desc: 'Show your current location inside selected family groups.' },
  { scope: 'saved_location_monitoring', title: 'Monitoring saved locations', desc: 'Check saved places (Home, Office) against official warnings.' },
  { scope: 'sms_alerts', title: 'Receiving SMS alerts', desc: 'Allow opt-in SMS templates when configured.' },
  { scope: 'family_warning_alerts', title: 'Family warning notices', desc: 'Let authorized members know when your shared location matches an official warning.' },
  { scope: 'sos_location_share', title: 'Sharing location during SOS', desc: 'Attach your latest location when you activate SOS.' },
];

export function LocationPrivacyPage() {
  const { user } = useApp();
  const [consents, setConsents] = useState<any[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!user) return;
    const res = await safetyApi.listConsents();
    setConsents(res.items);
  }, [user]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!user) {
    return (
      <PageContainer size="md">
        <EmptyState icon={<Lock size={24} />} title="Sign in to review privacy controls" description="Review and revoke each location and notification permission independently." action={<Link to="/login" className="btn-teal">Sign in</Link>} />
      </PageContainer>
    );
  }

  const latestByScope: Record<string, boolean> = {};
  for (const c of consents) {
    if (!(c.scope in latestByScope)) latestByScope[c.scope] = Boolean(c.granted);
  }

  return (
    <PageContainer size="lg" className="space-y-6">
      <PageTitle
        eyebrow="Notifications & Privacy"
        title="Location Privacy"
        description="Every permission is separate and revocable at any time. Login never enables tracking automatically."
        actions={
          <button
            type="button"
            onClick={async () => {
              await safetyApi.stopLocationShare();
              setMsg('Active location sharing stopped and coordinates deleted.');
              await load();
            }}
            className="btn-emergency"
          >
            Stop all sharing now
          </button>
        }
      />

      {msg && <NoticeBanner tone="success">{msg}</NoticeBanner>}

      <div className="bg-white border border-[#DCE2DC] rounded-2xl divide-y divide-[#ECEFE9]">
        {CONSENT_SCOPES.map((s) => {
          const granted = latestByScope[s.scope] ?? false;
          return (
            <div key={s.scope} className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="min-w-0 flex-1">
                <p className="font-semibold text-[15.5px] text-[#0C302A]">{s.title}</p>
                <p className="text-[14px] text-[#526762]">{s.desc}</p>
              </div>
              <button
                type="button"
                onClick={async () => {
                  await safetyApi.saveConsent(s.scope, !granted);
                  await load();
                }}
                className={granted ? 'btn-teal text-[13.5px] py-1.5 px-4 min-h-[38px] shrink-0 whitespace-nowrap' : 'btn-outline text-[13.5px] py-1.5 px-4 min-h-[38px] shrink-0 whitespace-nowrap'}
              >
                {granted ? 'Granted (Revoke)' : 'Off (Grant)'}
              </button>
            </div>
          );
        })}
      </div>
    </PageContainer>
  );
}
