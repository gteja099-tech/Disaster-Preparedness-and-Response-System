import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CalendarClock,
  CheckSquare,
  ClipboardList,
  MessageSquare,
  Package,
  Phone,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { PageTransition } from '../components/MotionPrimitives';
import {
  EmptyState,
  LoadingState,
  NoticeBanner,
  ProgressBar,
  StatusPill,
} from '../components/ui/SaathiUI';
import { LOCATION_LABELS, NAV_COPY } from '../i18n/messages';
import { useApp } from '../services/appContext';
import { getHouseholdTotal } from '../types/api';
import { DISASTER_BY_HAZARD } from '../utils/disasterMeta';

export function DashboardPage() {
  const {
    user,
    authChecked,
    plansLoaded,
    lang,
    locationId,
    plans,
    activePlan,
    alerts,
    alertsStatus,
    alertsNotice,
    alertsError,
    setActivePlanId,
  } = useApp();
  const nc = NAV_COPY[lang];

  const firstName = user ? (user.name || user.email || 'there').split(' ')[0] : '';

  if (!authChecked || (user && !plansLoaded)) {
    return (
      <PageTransition>
        <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-10 py-14">
          <LoadingState message="Loading your dashboard…" />
        </div>
      </PageTransition>
    );
  }

  if (!user) {
    return (
      <PageTransition>
        <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-16">
          <EmptyState
            icon={<ClipboardList size={24} />}
            title="Sign in to view your family dashboard"
            description="Your dashboard brings together your emergency plan, checklist progress, contacts, and reminders in one private place."
            action={
              <>
                <Link to="/login" className="btn-teal">
                  Sign in
                </Link>
                <Link to="/register" className="btn-outline">
                  Create an account
                </Link>
              </>
            }
          />
        </div>
      </PageTransition>
    );
  }

  const doneCount = activePlan?.checklist.filter((c) => c.done).length ?? 0;
  const totalCount = activePlan?.checklist.length ?? 0;
  const nextTask = activePlan?.checklist.find((c) => !c.done) ?? null;
  const disasterMeta = activePlan ? DISASTER_BY_HAZARD[activePlan.input.hazard] : null;
  const householdTotal = activePlan ? getHouseholdTotal(activePlan.input.household) : 0;

  // Prioritized "What needs attention" computed strictly from real saved plan state
  const attentionItems: Array<{ title: string; desc: string; to: string; cta: string }> = [];
  if (activePlan) {
    const primaryCount = activePlan.input.contacts.filter((c) => c.isPrimary).length;
    const backupCount = activePlan.input.contacts.filter((c) => !c.isPrimary).length;
    if (primaryCount === 0) {
      attentionItems.push({
        title: 'Add a primary emergency contact',
        desc: 'Keep one main trusted person with a phone number in your plan.',
        to: '/contacts',
        cta: 'Add contact',
      });
    } else if (backupCount === 0) {
      attentionItems.push({
        title: 'Add a backup emergency contact',
        desc: 'If your primary contact cannot be reached, a second person keeps everyone connected.',
        to: '/contacts',
        cta: 'Add backup',
      });
    }
    if (!activePlan.input.meetingPoint?.trim()) {
      attentionItems.push({
        title: 'Choose a family meeting point',
        desc: 'Agree on a safe place to meet if you get separated.',
        to: '/plan',
        cta: 'Set meeting point',
      });
    } else if (
      !activePlan.input.backupMeetingPoint?.trim() ||
      activePlan.input.backupMeetingPoint.trim().toLowerCase() ===
        activePlan.input.meetingPoint.trim().toLowerCase()
    ) {
      attentionItems.push({
        title: 'Set an alternative meeting point',
        desc: 'Pick a second landmark in case the first route is blocked.',
        to: '/plan',
        cta: 'Update plan',
      });
    }
    if (totalCount > doneCount) {
      attentionItems.push({
        title: `Complete your emergency checklist (${totalCount - doneCount} remaining)`,
        desc: nextTask ? `Next: ${nextTask.label}` : 'Review remaining supplies and tasks.',
        to: '/checklist',
        cta: 'Open checklist',
      });
    }
    attentionItems.push({
      title: 'Review supplies approaching expiry',
      desc: 'Track quantities, prices, and earliest expiry dates for items you already own.',
      to: '/tools/expiry',
      cta: 'Check dates',
    });
    attentionItems.push({
      title: 'Practise your family plan',
      desc: 'Run a quick fictional walkthrough to find any gaps before an emergency.',
      to: '/practice',
      cta: 'Start practice',
    });
  }

  return (
    <PageTransition>
      <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8 space-y-7">
        {/* Greeting */}
        <header className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
          <div>
            <h1 className="heading-xl text-[#0C302A]">
              {nc.welcomeBack}, {firstName}
            </h1>
            <p className="text-[16.5px] text-[#526762] mt-1.5">
              {nc.dashboardSubtitle}
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5 shrink-0">
            <Link to="/family/sos" className="btn-emergency">
              <ShieldAlert size={16} aria-hidden="true" />
              SOS
            </Link>
            <Link to="/plan/new" className="btn-outline">
              <ClipboardList size={16} aria-hidden="true" />
              New family plan
            </Link>
          </div>
        </header>

        {/* SECTION 1 & 2 — Primary Next Action + Preparation Progress */}
        {!activePlan ? (
          <section className="bg-[#0E4F4A] text-white on-dark rounded-3xl p-7 sm:p-10 shadow-[0_8px_24px_rgba(12,48,42,0.12)] flex flex-col md:flex-row md:items-center md:justify-between gap-6">
            <div className="max-w-xl space-y-2.5">
              <p className="eyebrow-light">Your next step</p>
              <h2 className="font-display font-extrabold text-[28px] sm:text-[34px] leading-[1.15] text-white">
                {nc.createFirstPlan}
              </h2>
              <p className="text-[#F1EEE8]/85 text-[16px] leading-[1.6]">
                In a few calm steps, we will organize your family checklist, contacts,
                meeting points, and safety steps.
              </p>
            </div>
            <Link to="/plan/new" className="btn-cream shrink-0">
              {nc.getStarted}
              <ArrowRight size={17} aria-hidden="true" />
            </Link>
          </section>
        ) : (
          <section className="bg-white border border-[#DCE2DC] rounded-3xl p-6 sm:p-8 shadow-[0_4px_20px_rgba(12,48,42,0.06)] grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            <div className="lg:col-span-7 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <StatusPill tone="success">Active family plan</StatusPill>
                {disasterMeta && (
                  <StatusPill tone="neutral">{disasterMeta.shortTitle[lang]}</StatusPill>
                )}
              </div>
              <h2 className="font-display font-extrabold text-[26px] sm:text-[30px] leading-[1.18] text-[#0C302A]">
                {nc.continuePreparing}
              </h2>
              <p className="text-[15.5px] text-[#526762]">
                {LOCATION_LABELS[lang][activePlan.input.locationId]} · {householdTotal}{' '}
                {householdTotal === 1 ? 'person' : 'people'} in household
              </p>
              {nextTask && (
                <p className="text-[15px] text-[#0C302A] bg-[#F8F8F6] border border-[#E5EAE5] rounded-xl px-4 py-3 mt-2">
                  <span className="font-semibold text-[#0E4F4A]">Next task: </span>
                  {nextTask.label}
                </p>
              )}
            </div>

            <div className="lg:col-span-5 space-y-5 lg:border-l lg:border-[#ECEFE9] lg:pl-8">
              <div>
                <p className="font-display font-bold text-[19px] text-[#0C302A] mb-2">
                  {doneCount} of {totalCount} preparation tasks completed
                </p>
                <ProgressBar value={doneCount} max={totalCount} />
                <p className="text-[13px] text-[#526762] mt-2">
                  Progress tracks recorded checklist items only — it does not guarantee safety.
                </p>
              </div>
              <div className="flex flex-wrap gap-2.5">
                <Link to="/checklist" className="btn-teal">
                  Continue
                  <ArrowRight size={16} aria-hidden="true" />
                </Link>
                <Link to="/plan" className="btn-outline">
                  View plan
                </Link>
              </div>
            </div>
          </section>
        )}

        {/* SECTION 3 — What needs attention + SECTION 5 — Official alerts */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <section className="lg:col-span-7 bg-white border border-[#DCE2DC] rounded-2xl p-6 shadow-[0_1px_3px_rgba(12,48,42,0.04)]">
            <h2 className="heading-md text-[#0C302A] mb-1">{nc.whatNeedsAttention}</h2>
            <p className="text-[14.5px] text-[#526762] mb-4">
              {activePlan
                ? 'Helpful steps based on your current family plan.'
                : 'Once you create a plan, we will highlight missing steps here.'}
            </p>
            {attentionItems.length === 0 ? (
              <div className="py-4">
                <Link to="/guides" className="text-[15px] font-semibold text-[#0E4F4A] hover:underline inline-flex items-center gap-1">
                  Browse safety guides while you get started <ArrowRight size={15} />
                </Link>
              </div>
            ) : (
              <ul className="divide-y divide-[#ECEFE9]">
                {attentionItems.slice(0, 4).map((item) => (
                  <li key={item.title} className="py-3.5 flex items-center justify-between gap-4">
                    <div className="flex items-start gap-3 min-w-0">
                      <AlertCircle size={18} className="text-[#854A0E] shrink-0 mt-1" aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="font-semibold text-[15.5px] text-[#0C302A]">{item.title}</p>
                        <p className="text-[14px] text-[#526762] truncate sm:whitespace-normal">{item.desc}</p>
                      </div>
                    </div>
                    <Link
                      to={item.to}
                      className="text-[14px] font-semibold text-[#0E4F4A] hover:underline shrink-0 whitespace-nowrap"
                    >
                      {item.cta}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="lg:col-span-5 bg-white border border-[#DCE2DC] rounded-2xl p-6 shadow-[0_1px_3px_rgba(12,48,42,0.04)] space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="heading-md text-[#0C302A]">{nc.officialAlerts}</h2>
              <Link to="/alerts" className="text-[14px] font-semibold text-[#0E4F4A] hover:underline">
                Emergency help
              </Link>
            </div>
            {alertsError ? (
              <NoticeBanner tone="warning" title="Live alerts could not be loaded">
                {alertsError} Never assume it is safe because alerts are unavailable.
              </NoticeBanner>
            ) : alerts.length > 0 ? (
              <ul className="space-y-3">
                {alerts.slice(0, 2).map((al) => (
                  <li key={al.id} className="p-3.5 rounded-xl bg-[#FFF8E7] border border-[#E7C983] flex gap-3">
                    <ShieldAlert size={18} className="text-[#854A0E] shrink-0 mt-0.5" aria-hidden="true" />
                    <div>
                      <p className="font-semibold text-[15px] text-[#0C302A]">{al.title}</p>
                      <p className="text-[13.5px] text-[#854A0E] mt-0.5">{al.summary}</p>
                      <p className="text-[12.5px] text-[#854A0E]/85 mt-1">
                        {al.sourceName} · {al.issuedAt}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <NoticeBanner tone="warning" title="Live alert feed unavailable">
                {alertsStatus === 'unavailable' && alertsNotice
                  ? alertsNotice
                  : `No live bulletins returned for ${LOCATION_LABELS[lang][activePlan?.input.locationId ?? locationId]}. Missing alerts never mean there is no danger.`}
              </NoticeBanner>
            )}
            <a
              href="tel:112"
              className="w-full inline-flex items-center justify-center gap-2 rounded-full bg-[#FFF3F2] hover:bg-[#FFE3E1] border border-[#F0B4AE] text-[#B42318] font-semibold text-[14.5px] py-2.5 transition-colors"
            >
              <Phone size={15} aria-hidden="true" /> Emergency? Call 112
            </a>
          </section>
        </div>

        {/* SECTION 4 — Quick access (4 primary shortcuts) */}
        <section>
          <div className="flex flex-wrap items-baseline justify-between gap-2 mb-4">
            <h2 className="heading-md text-[#0C302A]">{nc.quickAccess}</h2>
            <Link to="/tools" className="text-[14.5px] font-semibold text-[#0E4F4A] hover:underline">
              Explore all tools
            </Link>
          </div>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { label: 'My checklist', desc: 'Track tasks & items', to: '/checklist', icon: CheckSquare },
              { label: 'Family contacts', desc: 'Primary & backup', to: '/contacts', icon: Users },
              { label: 'Emergency supplies', desc: 'Stock, budget & dates', to: '/tools/budget', icon: Package },
              { label: 'Ask Saathi', desc: 'Get safety answers', to: '/assistant', icon: MessageSquare },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className="bg-white border border-[#DCE2DC] hover:border-[#0E4F4A] rounded-2xl p-5 transition-all group"
                >
                  <span className="w-10 h-10 rounded-xl bg-[#E6F2ED] text-[#0E4F4A] flex items-center justify-center mb-3">
                    <Icon size={19} aria-hidden="true" />
                  </span>
                  <p className="font-semibold text-[15.5px] text-[#0C302A] group-hover:text-[#0E4F4A]">
                    {item.label}
                  </p>
                  <p className="text-[13.5px] text-[#526762] mt-0.5">{item.desc}</p>
                </Link>
              );
            })}
          </div>
        </section>

        {/* Saved plans switcher (only shown if user has >1 plan) */}
        {plans.length > 1 && (
          <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="heading-md text-[#0C302A]">Your saved plans</h2>
              <Link to="/history" className="text-[14px] font-semibold text-[#0E4F4A] hover:underline">
                View all history
              </Link>
            </div>
            <ul className="divide-y divide-[#ECEFE9]">
              {plans.map((p) => (
                <li key={p.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-[15.5px] text-[#0C302A]">
                      {p.title || p.input.title || `${DISASTER_BY_HAZARD[p.input.hazard].shortTitle[lang]} plan`}
                    </p>
                    <p className="text-[13.5px] text-[#526762] inline-flex items-center gap-1.5">
                      <CalendarClock size={13} aria-hidden="true" />
                      {LOCATION_LABELS[lang][p.input.locationId]} · {p.doneCount} of {p.totalCount} completed
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setActivePlanId(p.id)}
                    className={p.id === activePlan?.id ? 'btn-teal text-[14px] py-1.5 px-4 min-h-[38px]' : 'btn-outline text-[14px] py-1.5 px-4 min-h-[38px]'}
                  >
                    {p.id === activePlan?.id ? 'Active' : 'Open'}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </PageTransition>
  );
}
