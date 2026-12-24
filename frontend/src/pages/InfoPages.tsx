import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowUpRight, Phone, ShieldAlert, WifiOff } from 'lucide-react';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { Lang } from '../types/api';

export function AlertsPage() {
  const { lang, locationId, alerts, alertsError, refreshAlerts } = useApp();

  useEffect(() => {
    void refreshAlerts(locationId);
  }, [locationId, refreshAlerts]);

  return (
    <PageTransition>
      <PageHeader
        eyebrow="Current official information"
        title="Official alerts"
        subtitle={`Live warning access and emergency helplines for ${LOCATION_LABELS[lang][locationId]}. Live alerts are never cached offline.`}
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-12">
        <section
          id="emergency"
          className="bg-[#FDF2F2] border border-[#C84040]/50 text-[#9B1C1C] p-7 sm:p-9 rounded-2xl"
        >
          <p className="text-[14px] font-semibold tracking-normal mb-2.5 inline-flex items-center gap-2">
            <Phone size={16} strokeWidth={2} /> Immediate emergency access
          </p>
          <h2 className="heading-lg text-[#9B1C1C] mb-3.5">
            In immediate danger, dial <span className="font-sans font-extrabold tabular-nums">112</span>
          </h2>
          <p className="text-[16px] leading-[1.65] prose-measure mb-5">
            Never wait for an app check or AI reply before seeking help. Keep these
            verified emergency numbers ready:
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
            {[
              { num: '112', label: 'National emergency' },
              { num: '1077', label: 'District control room' },
              { num: '108', label: 'Ambulance' },
              { num: '101', label: 'Fire service' },
            ].map((item) => (
              <div
                key={item.num}
                className="bg-white/80 border border-[#C84040]/30 rounded-xl px-4 py-3"
              >
                <div className="font-sans font-extrabold text-[28px] leading-tight tracking-[-0.02em] text-[#9B1C1C] tabular-nums">
                  {item.num}
                </div>
                <div className="text-[13px] font-medium text-[#7A1C1C] mt-0.5">
                  {item.label}
                </div>
              </div>
            ))}
          </div>
          <div className="flex flex-wrap gap-3">
            <a
              href="https://ndma.gov.in/"
              target="_blank"
              rel="noopener noreferrer"
              className="btn-outline border-[#C84040] text-[#9B1C1C]"
            >
              NDMA Portal <ArrowUpRight size={14} />
            </a>
            <a
              href="https://mausam.imd.gov.in/"
              target="_blank"
              rel="noopener noreferrer"
              className="btn-outline border-[#C84040] text-[#9B1C1C]"
            >
              IMD Weather <ArrowUpRight size={14} />
            </a>
          </div>
        </section>

        <section>
          <div className="pb-3 border-b border-[#0C302A] mb-6 flex justify-between items-baseline">
            <h2 className="heading-md text-[#0C302A]">Active bulletins</h2>
            <button type="button" onClick={() => refreshAlerts(locationId)} className="text-[0.86rem] text-[#0E4F4A] underline cursor-pointer">
              Refresh
            </button>
          </div>

          {alertsError && (
            <div className="flex items-start gap-2.5 bg-[#FCF4E3] border border-[#D69B2B]/50 text-[#824E00] px-5 py-4 rounded-xl text-[0.92rem]">
              <AlertTriangle size={18} className="shrink-0 mt-0.5" />
              <div>
                <p className="font-medium">Live alert feed unavailable.</p>
                <p>{alertsError}</p>
              </div>
            </div>
          )}

          {!alertsError && alerts.length === 0 && (
            <p className="text-[#526762]">
              No active bulletins were returned for {LOCATION_LABELS[lang][locationId]}.
              Absence of a bulletin here is not an official all-clear; verify with IMD or
              local authorities.
            </p>
          )}

          {alerts.length > 0 && (
            <ul className="divide-y divide-[#C9D0C8]">
              {alerts.map((al) => (
                <li key={al.id} className="py-6 flex gap-4">
                  <ShieldAlert size={20} className="shrink-0 mt-1 text-[#824E00]" />
                  <div>
                    <h3 className="font-display font-bold text-[22px] tracking-[-0.015em] text-[#0C302A]">{al.title}</h3>
                    <p className="text-[#526762] my-1.5">{al.summary}</p>
                    <p className="text-[0.82rem] text-[#526762]">
                      Source: {al.sourceName} • Issued: {al.issuedAt}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </PageTransition>
  );
}

export function FirstAidPage() {
  const topics = [
    {
      num: '01',
      title: 'Severe bleeding & wounds',
      body: 'Apply firm, steady direct pressure with a clean cloth and seek emergency medical help (108 / 112). Do not remove deeply embedded objects.',
    },
    {
      num: '02',
      title: 'Heat exhaustion & dehydration',
      body: 'Move the person to shade, loosen tight clothing, offer small sips of clean water or ORS if fully conscious, and cool skin with damp cloth.',
    },
    {
      num: '03',
      title: 'Minor burns',
      body: 'Cool under clean running water for 10–20 minutes. Cover loosely with a clean non-adhesive cloth. Avoid ice, butter, or ointments on fresh burns.',
    },
    {
      num: '04',
      title: 'Suspected electric shock (floods)',
      body: 'Do not touch the person while still connected to power. Disconnect main power first if safe to do so, then call emergency services.',
    },
  ];
  return (
    <PageTransition>
      <PageHeader
        eyebrow="General awareness — not medical advice"
        title="First-aid awareness"
        subtitle="Basic stabilization steps until trained emergency responders arrive. In any life-threatening situation, dial 108 or 112 immediately."
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-12 divide-y divide-[#C9D0C8]">
        {topics.map((t) => (
          <section key={t.num} className="py-8 grid grid-cols-1 md:grid-cols-12 gap-5">
            <span className="md:col-span-1 font-display font-semibold text-[#526762] tabular-nums">{t.num}</span>
            <h2 className="md:col-span-4 heading-md text-[#0C302A]">{t.title}</h2>
            <p className="md:col-span-7 text-[#526762] leading-[1.65] prose-measure">{t.body}</p>
          </section>
        ))}
      </div>
    </PageTransition>
  );
}

export function EvacuationPage() {
  const steps = [
    { num: '01', title: 'Leave early on official orders', body: 'When district authorities advise relocation, depart before roads flood or wind speeds escalate.' },
    { num: '02', title: 'Take the essential go-bag', body: 'Drinking water, torch, medicines, key ID copies in waterproof pouch, power bank, and small cash.' },
    { num: '03', title: 'Shut off utilities safely', body: 'Turn off main electricity, LPG cylinder valves, and water supply before locking up.' },
    { num: '04', title: 'Avoid moving water & fallen lines', body: 'Saathi never guarantees route safety. Follow marked official diversion routes and shelter signage.' },
  ];
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Relocation readiness"
        title="Evacuation guidance"
        subtitle="Always prioritize local authority orders and official shelter announcements. Never enter floodwater or unstable structures."
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-12 divide-y divide-[#C9D0C8]">
        {steps.map((s) => (
          <section key={s.num} className="py-8 grid grid-cols-1 md:grid-cols-12 gap-5">
            <span className="md:col-span-1 font-display font-semibold text-[#526762] tabular-nums">{s.num}</span>
            <h2 className="md:col-span-4 heading-md text-[#0C302A]">{s.title}</h2>
            <p className="md:col-span-7 text-[#526762] leading-[1.65] prose-measure">{s.body}</p>
          </section>
        ))}
      </div>
    </PageTransition>
  );
}

export function HelpSourcesPage() {
  const sources = [
    { name: 'National Disaster Management Authority (NDMA)', url: 'https://ndma.gov.in/', desc: 'Official national guidelines, hazard checklists, and community readiness publications.' },
    { name: 'India Meteorological Department (IMD)', url: 'https://mausam.imd.gov.in/', desc: 'Live cyclone tracks, rainfall warnings, and district weather bulletins.' },
    { name: 'National Emergency Response (112)', url: 'https://112.gov.in/', desc: 'Unified pan-India emergency dispatch for police, fire, and medical assistance.' },
  ];
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Trust & transparency"
        title="Help & verified sources"
        subtitle="Saathi relies exclusively on vetted institutional sources for official preparedness guidance."
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        <ul className="divide-y divide-[#C9D0C8] border-b border-[#C9D0C8]">
          {sources.map((s) => (
            <li key={s.url} className="py-6 flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="font-display font-bold text-[22px] tracking-[-0.015em] text-[#0C302A]">{s.name}</h2>
                <p className="text-[#526762] text-[15px] mt-1">{s.desc}</p>
              </div>
              <a
                href={s.url}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-outline text-[14px]"
              >
                Visit portal <ArrowUpRight size={14} />
              </a>
            </li>
          ))}
        </ul>
      </div>
    </PageTransition>
  );
}

export function SettingsPage() {
  const { user, lang, setLang, locationId, setLocationId, logout } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Preferences & privacy"
        title="Profile & settings"
        subtitle="Control language, default coverage area, privacy disclosures, and session data."
      />
      <div className="max-w-[820px] mx-auto px-4 sm:px-6 lg:px-10 py-12 space-y-10">
        <section className="space-y-5 pb-10 border-b border-[#C9D0C8]">
          <div>
            <label htmlFor="set-lang" className="eyebrow block mb-2">Interface language</label>
            <select
              id="set-lang"
              className="input-box max-w-xs"
              value={lang}
              onChange={(e) => setLang(e.target.value as Lang)}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी (Draft labels)</option>
              <option value="te">తెలుగు (Draft labels)</option>
            </select>
          </div>
          <div>
            <label htmlFor="set-loc" className="eyebrow block mb-2">Default coverage location</label>
            <select
              id="set-loc"
              className="input-box max-w-xs"
              value={locationId}
              onChange={(e) => setLocationId(e.target.value as typeof locationId)}
            >
              {(Object.keys(LOCATION_LABELS[lang]) as Array<keyof typeof LOCATION_LABELS['en']>).map((id) => (
                <option key={id} value={id}>{LOCATION_LABELS[lang][id]}</option>
              ))}
            </select>
          </div>
        </section>

        <section className="space-y-3 pb-10 border-b border-[#C9D0C8] text-[0.94rem] text-[#526762]">
          <h2 className="heading-md text-[#0C302A]">Privacy &amp; accessibility commitments</h2>
          <p>• Practice drills, recall answers, and badges stay strictly session-only and never carry over between accounts.</p>
          <p>• Private plans, contacts, live alerts, chat, and uploaded PDFs are never cached by the service worker.</p>
          <p>• Reduced-motion preferences, keyboard focus rings, and Noto Sans Devanagari / Telugu scripts are supported throughout.</p>
        </section>

        {user && (
          <section className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="eyebrow">Signed in as</p>
              <p className="font-medium text-[#0C302A]">{user.name} ({user.email})</p>
            </div>
            <button type="button" onClick={logout} className="btn-outline">
              Sign out &amp; clear session
            </button>
          </section>
        )}
      </div>
    </PageTransition>
  );
}

export function ErrorPage() {
  return (
    <div className="max-w-[760px] mx-auto px-4 sm:px-6 py-24 text-center">
      <p className="eyebrow mb-3">Page not found</p>
      <h1 className="heading-xl text-[#0C302A] mb-5">
        Quietly off <span className="text-[#0E4F4A]">course.</span>
      </h1>
      <p className="text-[#526762] mb-8">
        The page you requested could not be found. Return home or browse verified disaster guides.
      </p>
      <div className="flex flex-wrap justify-center gap-3">
        <Link to="/" className="btn-teal">Return home</Link>
        <Link to="/guides" className="btn-outline">Disaster guides</Link>
      </div>
    </div>
  );
}

export function OfflineFallbackPage() {
  return (
    <div className="max-w-[760px] mx-auto px-4 sm:px-6 py-24 text-center">
      <WifiOff size={32} className="mx-auto text-[#0E4F4A] mb-4" />
      <p className="eyebrow mb-3">No network connection</p>
      <h1 className="heading-xl text-[#0C302A] mb-5">
        You are <span className="text-[#0E4F4A]">offline.</span>
      </h1>
      <p className="text-[#526762] mb-8">
        Private plans, live alerts, and AI endpoints remain network-only. You can still read
        public disaster guides you deliberately saved offline.
      </p>
      <Link to="/offline" className="btn-teal">Open saved offline guides</Link>
    </div>
  );
}
