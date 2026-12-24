import { Link } from 'react-router-dom';
import { motion, useReducedMotion } from 'motion/react';
import { ArrowRight, ArrowUpRight, MapPin, ShieldAlert } from 'lucide-react';
import { PageTransition } from '../components/MotionPrimitives';
import { HAZARD_LABELS, LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';

export function DashboardPage() {
  const { user, lang, locationId, plans, activePlan, alerts, setActivePlanId } = useApp();
  const reduced = useReducedMotion();

  const doneCount = activePlan?.checklist.filter((c) => c.done).length ?? 0;
  const totalCount = activePlan?.checklist.length ?? 0;
  const unfinished = activePlan?.checklist.filter((c) => !c.done).slice(0, 5) ?? [];
  const ratio = totalCount > 0 ? Math.min(100, (doneCount / totalCount) * 100) : 0;

  const pad = (n: number) => String(n).padStart(2, '0');

  return (
    <PageTransition>
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-12 lg:py-16">
        {/* Greeting Header */}
        <header className="pb-10 border-b border-[#C9D0C8] flex flex-col lg:flex-row lg:items-end lg:justify-between gap-6">
          <div>
            <p className="eyebrow mb-3 inline-flex items-center gap-1.5">
              <MapPin size={13} className="text-[#0E4F4A]" />
              {LOCATION_LABELS[lang][activePlan?.input.locationId ?? locationId]}
            </p>
            <h1 className="heading-xl text-[#0C302A]">
              {user ? (
                <>
                  Good day, <span className="text-[#0E4F4A]">{user.name.split(' ')[0]}.</span>
                </>
              ) : (
                <>
                  Your preparedness <span className="text-[#0E4F4A]">journal.</span>
                </>
              )}
            </h1>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link to="/plan/new" className="btn-teal">
              New family plan
              <ArrowUpRight size={16} />
            </Link>
            <Link to="/practice" className="btn-outline">
              Start practice drill
            </Link>
          </div>
        </header>

        {!user ? (
          <div className="py-16 max-w-xl">
            <p className="text-[#526762] text-[1.05rem] mb-6">
              Sign in or load a development preview household to view your personal
              preparedness journal, checklist progress, and saved family plans.
            </p>
            <Link to="/login" className="btn-teal">
              Sign in or load preview
              <ArrowRight size={16} />
            </Link>
          </div>
        ) : (
          <div className="mt-10 space-y-12">
            {/* ONE prominent dark teal progress panel */}
            <section className="bg-[#082F29] text-[#F1EEE8] on-dark px-7 sm:px-10 py-10 lg:py-12 rounded-2xl grid grid-cols-1 lg:grid-cols-12 gap-8 items-end">
              <div className="lg:col-span-5">
                <p className="eyebrow-light mb-3">Latest family plan progress</p>
                <div className="font-display font-extrabold text-[clamp(40px,5.2vw,56px)] leading-[1.05] tracking-[-0.03em] tabular-nums">
                  {pad(doneCount)} <span className="text-[#F1EEE8]/35">/</span> {pad(totalCount)}
                </div>
                <p className="text-[0.86rem] text-[#F1EEE8]/70 mt-4 max-w-sm">
                  Recorded checklist items completed for{' '}
                  {activePlan
                    ? `${HAZARD_LABELS[lang][activePlan.input.hazard]} (v${activePlan.version})`
                    : 'no plan yet'}
                  . Checklist counts never guarantee safety.
                </p>
              </div>
              <div className="lg:col-span-7 space-y-6">
                <div>
                  <div className="h-[3px] w-full bg-[#F1EEE8]/20 overflow-hidden rounded-full">
                    <motion.div
                      initial={reduced ? false : { width: 0 }}
                      animate={{ width: `${ratio}%` }}
                      transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
                      className="h-full bg-[#F1EEE8]"
                    />
                  </div>
                  <div className="flex justify-between text-[0.78rem] text-[#F1EEE8]/65 mt-2">
                    <span>Supplies &amp; preparation tasks</span>
                    <span className="tabular-nums">{totalCount - doneCount} remaining</span>
                  </div>
                </div>
                <div className="flex flex-wrap gap-3">
                  <Link to="/plan" className="btn-cream">
                    Open family plan
                    <ArrowUpRight size={15} />
                  </Link>
                  <Link to="/checklist" className="btn-outline-light">
                    Review checklist
                  </Link>
                  <Link to="/tools/expiry" className="btn-outline-light">
                    Check expiry dates
                  </Link>
                </div>
              </div>
            </section>

            {/* Journal divided rows */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-12">
              <div className="lg:col-span-7">
                <div className="flex items-baseline justify-between pb-3 border-b border-[#0C302A]">
                  <h2 className="heading-md text-[#0C302A]">Unfinished tasks</h2>
                  <Link to="/checklist" className="text-[0.85rem] text-[#0E4F4A] hover:underline">
                    View all
                  </Link>
                </div>
                {unfinished.length === 0 ? (
                  <p className="py-6 text-[#526762] border-b border-[#C9D0C8]">
                    All recorded checklist items are marked done. Run a practice drill to
                    check communication and meeting-point backups.
                  </p>
                ) : (
                  <ul className="divide-y divide-[#C9D0C8] border-b border-[#C9D0C8]">
                    {unfinished.map((item) => (
                      <li key={item.id} className="py-4 flex items-center justify-between gap-4">
                        <span className="text-[#0C302A]">{item.label}</span>
                        <span className="eyebrow">{item.category}</span>
                      </li>
                    ))}
                  </ul>
                )}

                <div className="mt-10 flex items-baseline justify-between pb-3 border-b border-[#0C302A]">
                  <h2 className="heading-md text-[#0C302A]">Saved family plans</h2>
                  <Link to="/history" className="text-[0.85rem] text-[#0E4F4A] hover:underline">
                    History
                  </Link>
                </div>
                {plans.length === 0 ? (
                  <p className="py-6 text-[#526762]">
                    No saved plans yet.{' '}
                    <Link to="/plan/new" className="text-[#0E4F4A] underline">
                      Create your first plan
                    </Link>
                  </p>
                ) : (
                  <ul className="divide-y divide-[#C9D0C8] border-b border-[#C9D0C8]">
                    {plans.map((p) => (
                      <li key={p.id} className="py-4 flex flex-wrap items-center justify-between gap-4">
                        <div>
                          <p className="font-display font-bold text-[19px] tracking-[-0.015em] text-[#0C302A]">
                            {p.title || p.input.title || `${HAZARD_LABELS[lang][p.input.hazard]} Plan`}
                          </p>
                          <p className="text-[0.84rem] text-[#526762]">
                            {LOCATION_LABELS[lang][p.input.locationId]} • v{p.version} • {p.doneCount}/{p.totalCount} items
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => setActivePlanId(p.id)}
                          className="btn-outline text-[0.83rem] py-1.5 px-4"
                        >
                          {p.id === activePlan?.id ? 'Active' : 'Select'}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="lg:col-span-5 space-y-8">
                <section>
                  <div className="flex items-baseline justify-between pb-3 border-b border-[#0C302A]">
                    <h2 className="heading-md text-[#0C302A]">Official alerts</h2>
                    <Link to="/alerts" className="text-[0.85rem] text-[#0E4F4A] hover:underline">
                      Portal
                    </Link>
                  </div>
                  <div className="py-5 border-b border-[#C9D0C8]">
                    {alerts.length === 0 ? (
                      <p className="text-[#526762] text-[0.92rem]">
                        No cached live alerts shown here. Check the{' '}
                        <Link to="/alerts" className="text-[#0E4F4A] underline">
                          Official Alerts
                        </Link>{' '}
                        page or IMD/NDMA portals directly for current warnings.
                      </p>
                    ) : (
                      <ul className="space-y-4">
                        {alerts.slice(0, 2).map((al) => (
                          <li key={al.id} className="flex gap-3">
                            <ShieldAlert size={18} className="shrink-0 mt-0.5 text-[#824E00]" />
                            <div>
                              <p className="font-medium text-[0.95rem]">{al.title}</p>
                              <p className="text-[0.84rem] text-[#526762]">{al.summary}</p>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </section>

                <section>
                  <div className="pb-3 border-b border-[#0C302A]">
                    <h2 className="heading-md text-[#0C302A]">Quick maintenance</h2>
                  </div>
                  <ul className="divide-y divide-[#C9D0C8] border-b border-[#C9D0C8]">
                    {[
                      { label: 'Review upcoming expiry dates', to: '/tools/expiry' },
                      { label: 'Plan supply budget in INR', to: '/tools/budget' },
                      { label: 'Scan emergency kit photo', to: '/tools/kit-scanner' },
                      { label: 'Generate local QR card', to: '/tools/qr-card' },
                      { label: 'Save offline guides', to: '/offline' },
                    ].map((row) => (
                      <li key={row.to}>
                        <Link
                          to={row.to}
                          className="py-3.5 flex items-center justify-between text-[0.95rem] text-[#0C302A] hover:text-[#0E4F4A]"
                        >
                          <span>{row.label}</span>
                          <ArrowUpRight size={15} />
                        </Link>
                      </li>
                    ))}
                  </ul>
                </section>
              </div>
            </div>
          </div>
        )}
      </div>
    </PageTransition>
  );
}
