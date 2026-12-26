import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Bell,
  ExternalLink,
  MapPin,
  Phone,
  RefreshCw,
  ShieldAlert,
  WifiOff,
} from 'lucide-react';
import { adminApi, type FcmStatusSummary, type PushDevice } from '../api/adminClient';
import { api } from '../api/client';
import {
  disablePushNotifications,
  enablePushNotifications,
  getClientFcmStatus,
} from '../services/fcm';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { NoticeBanner } from '../components/ui/SaathiUI';
import { LOCATION_LABELS, NAV_COPY } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { HelplineEntry, Lang, LocationId } from '../types/api';
import { EMERGENCY_NUMBERS, LOCATION_LIST } from '../utils/disasterMeta';

export function AlertsPage() {
  const {
    lang,
    locationId,
    setLocationId,
    alerts,
    alertsStatus,
    alertsNotice,
    alertsError,
    refreshAlerts,
  } = useApp();
  const [helplines, setHelplines] = useState<HelplineEntry[]>([]);

  useEffect(() => {
    void refreshAlerts(locationId);
  }, [locationId, refreshAlerts]);

  useEffect(() => {
    let active = true;
    api
      .getHelplines(locationId, lang)
      .then((res) => {
        if (active) setHelplines(res.items);
      })
      .catch(() => {
        if (active) setHelplines([]);
      });
    return () => {
      active = false;
    };
  }, [locationId, lang]);

  return (
    <PageTransition>
      <PageHeader
        eyebrow={`Emergency help · ${LOCATION_LABELS[lang][locationId]}`}
        title="Emergency assistance"
        subtitle="Call official emergency services directly. You never need an account to view emergency numbers or warnings."
        actions={
          <div className="inline-flex items-center gap-2 bg-white border border-[#C9D0C8] rounded-full px-3.5 h-[44px]">
            <MapPin size={16} className="text-[#0E4F4A]" aria-hidden="true" />
            <label htmlFor="alerts-loc" className="sr-only">
              Select location
            </label>
            <select
              id="alerts-loc"
              value={locationId}
              onChange={(e) => setLocationId(e.target.value as LocationId)}
              className="bg-transparent text-[14.5px] font-medium text-[#0C302A] focus:outline-none cursor-pointer"
            >
              {LOCATION_LIST.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name[lang]}
                </option>
              ))}
            </select>
          </div>
        }
      />

      <div className="max-w-[1080px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-10">
        {/* Immediate Emergency Call Panel */}
        <section
          id="emergency"
          className="bg-[#FFF3F2] border border-[#F0B4AE] rounded-3xl p-6 sm:p-8 space-y-6"
        >
          <div>
            <h2 className="font-display font-extrabold text-[28px] sm:text-[34px] text-[#B42318] leading-tight">
              In immediate danger, dial 112
            </h2>
            <p className="text-[16px] text-[#7A271A] mt-1.5 max-w-2xl">
              Tap any number below to call directly from your phone. Never wait for an app
              or AI reply during a life-safety emergency.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
            {EMERGENCY_NUMBERS.map((item) => (
              <a
                key={item.number}
                href={`tel:${item.number}`}
                className="bg-white border border-[#F0B4AE] hover:border-[#B42318] rounded-2xl p-4 flex flex-col justify-between gap-2 shadow-[0_1px_2px_rgba(180,35,24,0.08)] transition-colors"
              >
                <div className="flex items-center justify-between">
                  <span className="font-display font-extrabold text-[32px] leading-none text-[#B42318] tabular-nums">
                    {item.number}
                  </span>
                  <span className="w-9 h-9 rounded-full bg-[#FFF3F2] text-[#B42318] flex items-center justify-center">
                    <Phone size={16} aria-hidden="true" />
                  </span>
                </div>
                <div>
                  <p className="font-semibold text-[15px] text-[#0C302A]">{item.label}</p>
                  <p className="text-[13px] text-[#526762]">{item.desc}</p>
                </div>
              </a>
            ))}
          </div>

          <div className="flex flex-wrap gap-2.5 pt-1">
            <a
              href="https://ndma.gov.in/"
              target="_blank"
              rel="noopener noreferrer"
              className="btn-outline border-[#E5A39E] text-[#B42318] hover:bg-[#FFE4E2]"
            >
              NDMA official website <ExternalLink size={14} aria-hidden="true" />
            </a>
            <a
              href="https://mausam.imd.gov.in/"
              target="_blank"
              rel="noopener noreferrer"
              className="btn-outline border-[#E5A39E] text-[#B42318] hover:bg-[#FFE4E2]"
            >
              IMD weather warnings <ExternalLink size={14} aria-hidden="true" />
            </a>
          </div>
        </section>

        {/* Official warnings */}
        <section className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="heading-lg text-[#0C302A]">Official warnings</h2>
            <button
              type="button"
              onClick={() => refreshAlerts(locationId)}
              className="btn-outline text-[14px] py-1.5 px-4 min-h-[38px]"
            >
              <RefreshCw size={14} aria-hidden="true" /> Refresh
            </button>
          </div>

          {alertsError && (
            <NoticeBanner tone="warning" title="Live warnings unavailable right now">
              {alertsError} Never assume it is safe because warnings could not be loaded —
              check official IMD or district portals directly.
            </NoticeBanner>
          )}

          {!alertsError && alerts.length === 0 && (
            <NoticeBanner tone="warning" title="No live warning feed connected">
              {alertsStatus === 'unavailable' && alertsNotice
                ? alertsNotice
                : `No active bulletins were returned for ${LOCATION_LABELS[lang][locationId]}. Missing warnings do not guarantee safety; check official government portals directly.`}
            </NoticeBanner>
          )}

          {alerts.length > 0 && (
            <ul className="space-y-3">
              {alerts.map((al) => (
                <li
                  key={al.id}
                  className="bg-[#FFF8E7] border border-[#E7C983] rounded-2xl p-5 flex gap-3.5"
                >
                  <ShieldAlert size={20} className="shrink-0 mt-0.5 text-[#854A0E]" aria-hidden="true" />
                  <div>
                    <h3 className="font-display font-bold text-[19px] text-[#0C302A]">{al.title}</h3>
                    <p className="text-[15px] text-[#854A0E] mt-1">{al.summary}</p>
                    <p className="text-[13px] text-[#854A0E]/85 mt-1.5">
                      Source: {al.sourceName} · Issued: {al.issuedAt}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Verified Local Helpline Directory */}
        {helplines.length > 0 && (
          <section id="helplines" className="bg-white border border-[#DCE2DC] rounded-2xl p-6 sm:p-7 scroll-mt-24">
            <h2 className="heading-md text-[#0C302A] mb-1">
              Helplines for {LOCATION_LABELS[lang][locationId]}
            </h2>
            <p className="text-[14.5px] text-[#526762] mb-4">
              Verified official emergency and civic support numbers.
            </p>
            <ul className="divide-y divide-[#ECEFE9]">
              {helplines.map((hl) => (
                <li
                  key={hl.id}
                  className="py-3.5 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <p className="font-semibold text-[15.5px] text-[#0C302A]">{hl.name}</p>
                    <p className="text-[13.5px] text-[#526762]">{hl.description}</p>
                  </div>
                  <a
                    href={`tel:${hl.number.replace(/[^0-9+]/g, '')}`}
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#E6F2ED] hover:bg-[#0E4F4A] hover:text-white text-[#0E4F4A] font-bold text-[15px] px-4 py-2 min-h-[40px] tabular-nums transition-colors"
                  >
                    <Phone size={14} aria-hidden="true" />
                    {hl.number}
                  </a>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </PageTransition>
  );
}

export function FirstAidPage() {
  const topics = [
    {
      num: '1',
      title: 'Severe bleeding and wounds',
      body: 'Apply firm, steady direct pressure with a clean cloth and call 108 or 112 right away. Do not remove deeply embedded objects.',
    },
    {
      num: '2',
      title: 'Heat exhaustion and dehydration',
      body: 'Move the person to shade, loosen tight clothing, offer small sips of clean water or ORS if fully awake, and cool skin with a damp cloth.',
    },
    {
      num: '3',
      title: 'Minor burns',
      body: 'Cool under clean running water for 10–20 minutes. Cover loosely with a clean non-stick cloth. Avoid ice, butter, or ointments on fresh burns.',
    },
    {
      num: '4',
      title: 'Suspected electric shock',
      body: 'Do not touch the person while they may still be connected to power. Disconnect the main supply first if safe, then call emergency services.',
    },
  ];
  return (
    <PageTransition>
      <PageHeader
        eyebrow="General awareness — not medical advice"
        title="First-aid awareness"
        subtitle="Simple stabilization steps until trained emergency responders arrive. For life-threatening emergencies, call 108 or 112 immediately."
      />
      <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-4">
        {topics.map((t) => (
          <section
            key={t.num}
            className="bg-white border border-[#DCE2DC] rounded-2xl p-6 flex items-start gap-4"
          >
            <span className="w-9 h-9 rounded-full bg-[#E6F2ED] text-[#0E4F4A] font-display font-bold text-[15px] flex items-center justify-center shrink-0 mt-0.5">
              {t.num}
            </span>
            <div>
              <h2 className="font-display font-bold text-[20px] text-[#0C302A] mb-1.5">
                {t.title}
              </h2>
              <p className="text-[16px] text-[#526762] leading-[1.6]">{t.body}</p>
            </div>
          </section>
        ))}
      </div>
    </PageTransition>
  );
}

export function EvacuationPage() {
  const steps = [
    { num: '1', title: 'Leave early on official orders', body: 'When local authorities advise relocation, leave before roads flood or wind speeds rise.' },
    { num: '2', title: 'Take your emergency bag', body: 'Drinking water, flashlight, medicines, key ID copies in a waterproof pouch, power bank, and small cash.' },
    { num: '3', title: 'Turn off utilities safely', body: 'Switch off main electricity, gas cylinder valves, and water supply before locking up.' },
    { num: '4', title: 'Avoid moving water and fallen lines', body: 'Never walk or drive through floodwater. Follow marked official routes and shelter signs.' },
  ];
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Relocation safety"
        title="Evacuation guidance"
        subtitle="Always prioritize official local evacuation orders and shelter announcements."
      />
      <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-4">
        {steps.map((s) => (
          <section
            key={s.num}
            className="bg-white border border-[#DCE2DC] rounded-2xl p-6 flex items-start gap-4"
          >
            <span className="w-9 h-9 rounded-full bg-[#E6F2ED] text-[#0E4F4A] font-display font-bold text-[15px] flex items-center justify-center shrink-0 mt-0.5">
              {s.num}
            </span>
            <div>
              <h2 className="font-display font-bold text-[20px] text-[#0C302A] mb-1.5">
                {s.title}
              </h2>
              <p className="text-[16px] text-[#526762] leading-[1.6]">{s.body}</p>
            </div>
          </section>
        ))}
      </div>
    </PageTransition>
  );
}

export function HelpSourcesPage() {
  const sources = [
    { name: 'National Disaster Management Authority (NDMA)', url: 'https://www.ndma.gov.in/', desc: 'Public preparedness guidelines and safety do’s and don’ts.' },
    { name: 'India Meteorological Department (IMD)', url: 'https://mausam.imd.gov.in/', desc: 'Cyclone tracking, rainfall advisories, and weather warnings.' },
    { name: 'National Institute of Disaster Management (NIDM)', url: 'https://nidm.gov.in/', desc: 'Disaster preparedness handbooks and recovery frameworks.' },
    { name: 'Indian Red Cross Society (IRCS)', url: 'https://www.indianredcross.org/', desc: 'Community first aid and emergency supply essentials.' },
    { name: 'Emergency Response Support System (112)', url: 'https://112.gov.in/', desc: 'Pan-India emergency dispatch for police, fire, and medical help.' },
    { name: 'AP State Disaster Management Authority (APSDMA)', url: 'https://apsdma.ap.gov.in/', desc: 'State disaster monitoring, cyclone preparedness advisories, and local alerts for Andhra Pradesh.' },
  ];
  return (
    <PageTransition>
      <PageHeader
        eyebrow="About Saathi & sources"
        title="Trusted sources"
        subtitle="Saathi uses publicly published preparedness guidance from established organizations. It is an independent educational tool."
      />
      <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-4">
        {sources.map((s) => (
          <a
            key={s.url}
            href={s.url}
            target="_blank"
            rel="noopener noreferrer"
            className="bg-white border border-[#DCE2DC] hover:border-[#0E4F4A] rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4 transition-colors"
          >
            <div>
              <h2 className="font-display font-bold text-[19px] text-[#0C302A]">{s.name}</h2>
              <p className="text-[15px] text-[#526762] mt-0.5">{s.desc}</p>
            </div>
            <span className="inline-flex items-center gap-1 text-[14px] font-semibold text-[#0E4F4A] shrink-0">
              Visit website <ExternalLink size={14} aria-hidden="true" />
            </span>
          </a>
        ))}
      </div>
    </PageTransition>
  );
}

export function SettingsPage() {
  const { user, lang, setLang, locationId, setLocationId, logout } = useApp();
  const nc = NAV_COPY[lang];
  const [fcmStatus, setFcmStatus] = useState<FcmStatusSummary | null>(null);
  const [pushDevices, setPushDevices] = useState<PushDevice[]>([]);
  const [pushMsg, setPushMsg] = useState<string | null>(null);
  const [pushBusy, setPushBusy] = useState(false);
  const clientFcm = getClientFcmStatus();

  useEffect(() => {
    if (!user) return;
    void adminApi
      .getPushStatus()
      .then((res) => {
        setFcmStatus(res.fcm);
        setPushDevices(res.devices);
      })
      .catch(() => undefined);
  }, [user]);

  const handleEnablePush = async () => {
    setPushBusy(true);
    setPushMsg(null);
    try {
      const res = await enablePushNotifications();
      setPushMsg(res.message);
      if (res.ok) {
        const refreshed = await adminApi.getPushStatus();
        setFcmStatus(refreshed.fcm);
        setPushDevices(refreshed.devices);
      }
    } finally {
      setPushBusy(false);
    }
  };

  const handleDisablePush = async () => {
    setPushBusy(true);
    try {
      await disablePushNotifications();
      setPushDevices([]);
      setPushMsg('Push notifications disabled on this device.');
    } finally {
      setPushBusy(false);
    }
  };

  const handleTestPush = async () => {
    setPushBusy(true);
    setPushMsg(null);
    try {
      const res = await adminApi.sendSelfTestPush(lang);
      setPushMsg(res.message || `Test notification status: ${res.status}`);
    } catch (err) {
      setPushMsg(err instanceof Error ? err.message : 'Test push failed.');
    } finally {
      setPushBusy(false);
    }
  };

  return (
    <PageTransition>
      <PageHeader
        eyebrow="Preferences & privacy"
        title={nc.settingsTitle}
        subtitle="Choose your language, default location, and review how Saathi protects your privacy."
      />
      <div className="max-w-[780px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-6">
        <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-5">
          <div className="field">
            <label htmlFor="set-lang">Language</label>
            <select
              id="set-lang"
              value={lang}
              onChange={(e) => setLang(e.target.value as Lang)}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी (Draft labels)</option>
              <option value="te">తెలుగు (Draft labels)</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="set-loc">Default location</label>
            <select
              id="set-loc"
              value={locationId}
              onChange={(e) => setLocationId(e.target.value as LocationId)}
            >
              {LOCATION_LIST.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name[lang]} ({loc.region[lang]})
                </option>
              ))}
            </select>
          </div>
        </section>

        {user && (
          <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="heading-md text-[#0C302A] flex items-center gap-2">
                  <Bell size={18} className="text-[#0E4F4A]" aria-hidden="true" />
                  Mobile &amp; Browser Push Notifications
                </h2>
                <p className="text-[14px] text-[#526762] mt-1">
                  Uses free Firebase Cloud Messaging (Spark plan) for disaster simulation alerts. Paid SMS remains disabled.
                </p>
              </div>
              <span className="text-[11.5px] font-semibold px-2.5 py-1 rounded-full bg-[#F8F8F6] border border-[#C9D0C8] text-[#526762] whitespace-nowrap">
                {fcmStatus?.configured && clientFcm.configured ? 'Configured' : 'Unconfigured'}
              </span>
            </div>

            {(!fcmStatus?.configured || !clientFcm.configured) && (
              <div className="rounded-xl bg-[#FFF8E7] border border-[#E7C983] p-3.5 text-[13px] text-[#854A0E]">
                Firebase Web Push credentials are not configured in this environment yet. In-app alerts and the Demo SMS Inbox remain active for demonstrations.
              </div>
            )}

            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                disabled={pushBusy}
                onClick={() => void handleEnablePush()}
                className="btn-teal text-[13.5px]"
              >
                Enable Notifications
              </button>
              <button
                type="button"
                disabled={pushBusy}
                onClick={() => void handleTestPush()}
                className="btn-outline text-[13.5px]"
              >
                Send Test Notification
              </button>
              {pushDevices.length > 0 && (
                <button
                  type="button"
                  disabled={pushBusy}
                  onClick={() => void handleDisablePush()}
                  className="btn-outline text-[13.5px] text-[#B42318] border-[#F0B4AE]"
                >
                  Unsubscribe
                </button>
              )}
            </div>

            {pushMsg && <p className="text-[13.5px] font-medium text-[#0E4F4A]">{pushMsg}</p>}
            {pushDevices.length > 0 && (
              <div className="text-[12.5px] text-[#526762]">
                Enrolled devices for your account: {pushDevices.map((d) => d.deviceLabel).join(', ')}
              </div>
            )}
          </section>
        )}

        <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-2.5 text-[15px] text-[#526762]">
          <h2 className="heading-md text-[#0C302A] mb-2">Privacy &amp; accessibility</h2>
          <p>• Your family plans, contacts, and meeting points stay private to your account.</p>
          <p>• Practice drills and memory quiz answers never alter your saved plan or send real alerts.</p>
          <p>• Private records, live warnings, and uploaded documents are never saved to offline cache.</p>
          <p>• Full keyboard navigation, clear focus outlines, reduced-motion support, and Telugu/Hindi script fonts are enabled throughout.</p>
        </section>

        {user && (
          <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-[13.5px] font-semibold text-[#526762]">Signed in as</p>
              <p className="font-semibold text-[16px] text-[#0C302A]">
                {user.name || 'Account'} ({user.email})
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {user.role === 'ADMIN' && (
                <Link to="/admin/dashboard" className="btn-teal text-[14px]">
                  Open Admin Portal
                </Link>
              )}
              <button
                type="button"
                onClick={logout}
                className="btn-outline text-[#B42318] border-[#F0B4AE] hover:bg-[#FFF3F2]"
              >
                Sign out
              </button>
            </div>
          </section>
        )}
      </div>
    </PageTransition>
  );
}

export function ErrorPage() {
  return (
    <div className="max-w-[640px] mx-auto px-4 sm:px-6 py-20 text-center space-y-5">
      <h1 className="heading-xl text-[#0C302A]">Page not found</h1>
      <p className="text-[16.5px] text-[#526762]">
        We could not find the page you opened. Head back home or browse safety guides.
      </p>
      <div className="flex flex-wrap justify-center gap-3 pt-2">
        <Link to="/" className="btn-teal">Go home</Link>
        <Link to="/guides" className="btn-outline">Safety guides</Link>
      </div>
    </div>
  );
}

export function OfflineFallbackPage() {
  return (
    <div className="max-w-[640px] mx-auto px-4 sm:px-6 py-20 text-center space-y-5">
      <span className="w-14 h-14 rounded-2xl bg-[#E6F2ED] text-[#0E4F4A] flex items-center justify-center mx-auto">
        <WifiOff size={28} aria-hidden="true" />
      </span>
      <h1 className="heading-xl text-[#0C302A]">You are offline</h1>
      <p className="text-[16.5px] text-[#526762]">
        Private plans, live warnings, and the assistant need an internet connection. You can
        still read any safety guides you saved offline.
      </p>
      <Link to="/offline" className="btn-teal">
        Open saved offline guides <ArrowRight size={16} aria-hidden="true" />
      </Link>
    </div>
  );
}
