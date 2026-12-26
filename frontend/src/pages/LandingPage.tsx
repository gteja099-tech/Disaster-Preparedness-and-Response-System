import {
  ArrowRight,
  ClipboardList,
  ExternalLink,
  MessageSquare,
  Package,
  Phone,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { DisasterCard } from '../components/home/DisasterCard';
import { ProgressCard } from '../components/home/ProgressCard';
import { QuickActionCard } from '../components/home/QuickActionCard';
import { WelcomeBanner } from '../components/home/WelcomeBanner';
import { PageContainer } from '../components/layout/PageContainer';
import { NoticeBanner } from '../components/ui/SaathiUI';
import { LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import { DISASTER_BY_HAZARD, DISASTER_LIST, EMERGENCY_NUMBERS } from '../utils/disasterMeta';

const OFFICIAL_SOURCES = [
  { name: 'NDMA India', url: 'https://www.ndma.gov.in' },
  { name: 'IMD Weather', url: 'https://mausam.imd.gov.in' },
  { name: 'NIDM', url: 'https://nidm.gov.in' },
  { name: 'Indian Red Cross', url: 'https://www.indianredcross.org' },
  { name: 'APSDMA', url: 'https://apsdma.ap.gov.in' },
  { name: 'ERSS — 112', url: 'https://112.gov.in' },
];

export function LandingPage() {
  const {
    lang,
    locationId,
    user,
    plans,
    activePlan,
    alerts,
    alertsStatus,
    alertsNotice,
    alertsError,
  } = useApp();

  const doneCount = activePlan?.checklist.filter((c) => c.done).length ?? 0;
  const totalCount = activePlan?.checklist.length ?? 0;
  const nextTask = activePlan?.checklist.find((c) => !c.done) ?? null;

  return (
    <PageContainer size="xl" className="space-y-8 lg:space-y-10">
      {/* 1. Deep Teal Welcome Banner (custom vector artwork, zero portraits) */}
      <WelcomeBanner lang={lang} hasPlan={Boolean(activePlan)} />

      {/* 2. Quick Actions */}
      <section aria-labelledby="quick-actions-heading">
        <div className="mb-4">
          <h2
            id="quick-actions-heading"
            className="font-display font-bold text-[21px] sm:text-[24px] tracking-[-0.015em] text-[#0C302A]"
          >
            What would you like to do?
          </h2>
          <p className="text-[14.5px] text-[#526762] mt-0.5">
            Jump straight into a common task from here or browse the sidebar anytime.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <QuickActionCard
            to={activePlan ? '/plan' : '/plan/new'}
            title="Create my plan"
            description="Build a personalized emergency plan."
            icon={ClipboardList}
            iconBg="#E6F2ED"
            iconColor="#0E4F4A"
          />
          <QuickActionCard
            to="/assistant"
            title="Ask Saathi"
            description="Get answers to your preparedness questions."
            icon={MessageSquare}
            iconBg="#EEF2E9"
            iconColor="#2C5234"
          />
          <QuickActionCard
            to="/checklist"
            title="Check my supplies"
            description="Review your emergency essentials."
            icon={Package}
            iconBg="#F4EFE6"
            iconColor="#6B532B"
          />
          <QuickActionCard
            to="/practice/simulation"
            title="Practise an emergency"
            description="Test your family’s preparation."
            icon={Users}
            iconBg="#E8F0F2"
            iconColor="#264C59"
          />
        </div>
      </section>

      {/* 3. Disaster Selection (6 custom SVG illustrations) */}
      <section aria-labelledby="disaster-heading">
        <div className="flex flex-wrap items-end justify-between gap-2 mb-4">
          <div>
            <h2
              id="disaster-heading"
              className="font-display font-bold text-[21px] sm:text-[24px] tracking-[-0.015em] text-[#0C302A]"
            >
              Prepare for a disaster
            </h2>
            <p className="text-[14.5px] text-[#526762] mt-0.5">
              Choose a scenario to read reviewed before, during, and after safety steps.
            </p>
          </div>
          <Link
            to="/guides"
            className="text-[14px] font-semibold text-[#0E4F4A] hover:underline inline-flex items-center gap-1"
          >
            All guides <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {DISASTER_LIST.map((item) => (
            <DisasterCard
              key={item.hazard}
              hazard={item.hazard}
              title={item.shortTitle[lang]}
              summary={item.summary[lang]}
              tintBg={item.tintBg}
              tintBorder={item.tintBorder}
            />
          ))}
        </div>
      </section>

      {/* 4. Personalized Overview & 5. Official Information */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <section aria-labelledby="overview-heading" className="lg:col-span-7 space-y-3">
          <h2
            id="overview-heading"
            className="font-display font-bold text-[21px] sm:text-[23px] tracking-[-0.015em] text-[#0C302A]"
          >
            {user && activePlan ? 'Your preparedness overview' : 'Get started with your family'}
          </h2>

          {user && activePlan ? (
            <ProgressCard
              planTitle={
                activePlan.title ||
                activePlan.input.title ||
                `${DISASTER_BY_HAZARD[activePlan.input.hazard].shortTitle[lang]} Family Plan`
              }
              locationLabel={LOCATION_LABELS[lang][activePlan.input.locationId]}
              doneCount={doneCount}
              totalCount={totalCount}
              savedPlanCount={plans.length}
              nextTaskLabel={nextTask?.label ?? null}
            />
          ) : (
            <div className="bg-white border border-[#DCE2DC] rounded-[16px] p-6 shadow-[0_1px_3px_rgba(12,48,42,0.04)] space-y-4">
              <p className="text-[15.5px] text-[#526762] leading-[1.6]">
                {user
                  ? 'You have not created a family emergency plan yet. Start a short guided setup to build your checklist, save emergency contacts, and set meeting points.'
                  : 'Browse every safety guide without an account. When you are ready to save a private family checklist and emergency contacts, create a free account.'}
              </p>
              <div className="flex flex-wrap gap-2.5">
                <Link to="/plan/new" className="btn-teal">
                  Create my family plan
                  <ArrowRight size={16} aria-hidden="true" />
                </Link>
                {!user && (
                  <Link to="/login" className="btn-outline">
                    Sign in
                  </Link>
                )}
              </div>
            </div>
          )}
        </section>

        <section aria-labelledby="official-heading" className="lg:col-span-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2
              id="official-heading"
              className="font-display font-bold text-[21px] sm:text-[23px] tracking-[-0.015em] text-[#0C302A]"
            >
              Official information
            </h2>
            <Link to="/alerts" className="text-[13.5px] font-semibold text-[#0E4F4A] hover:underline">
              Alerts &amp; helplines
            </Link>
          </div>

          <div className="bg-white border border-[#DCE2DC] rounded-[16px] p-5 shadow-[0_1px_3px_rgba(12,48,42,0.04)] space-y-4">
            {alertsError ? (
              <NoticeBanner tone="warning" title="Live alerts unavailable">
                {alertsError} Never assume safety from missing warnings.
              </NoticeBanner>
            ) : alerts.length > 0 ? (
              <ul className="space-y-2.5">
                {alerts.slice(0, 2).map((al) => (
                  <li key={al.id} className="p-3 rounded-xl bg-[#FFF8E7] border border-[#E7C983] flex gap-2.5">
                    <ShieldAlert size={17} className="text-[#854A0E] shrink-0 mt-0.5" aria-hidden="true" />
                    <div className="min-w-0">
                      <p className="font-semibold text-[14.5px] text-[#0C302A]">{al.title}</p>
                      <p className="text-[13px] text-[#854A0E] mt-0.5">{al.sourceName} · {al.issuedAt}</p>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <NoticeBanner tone="warning" title="Live alert feed disconnected">
                {alertsStatus === 'unavailable' && alertsNotice
                  ? alertsNotice
                  : `No authorized live bulletins connected for ${LOCATION_LABELS[lang][locationId]}. Check official portals directly.`}
              </NoticeBanner>
            )}

            {/* Quick dial emergency numbers */}
            <div className="grid grid-cols-2 gap-2">
              {EMERGENCY_NUMBERS.map((num) => (
                <a
                  key={num.number}
                  href={`tel:${num.number}`}
                  className="flex items-center justify-between gap-2 rounded-xl border border-[#F0B4AE] bg-[#FFF3F2] hover:bg-[#FFE4E2] px-3 py-2.5 transition-colors"
                >
                  <div className="min-w-0">
                    <p className="font-display font-bold text-[17px] text-[#B42318] leading-none tabular-nums">
                      {num.number}
                    </p>
                    <p className="text-[11.5px] text-[#8E2A22] mt-1 truncate">{num.label}</p>
                  </div>
                  <Phone size={14} className="text-[#B42318] shrink-0" aria-hidden="true" />
                </a>
              ))}
            </div>

            {/* Official source links */}
            <div className="pt-2 border-t border-[#ECEFE9]">
              <p className="text-[12px] font-semibold text-[#526762] mb-2">
                Official public sources
              </p>
              <div className="flex flex-wrap gap-x-3 gap-y-1.5">
                {OFFICIAL_SOURCES.map((src) => (
                  <a
                    key={src.url}
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-[13px] font-medium text-[#0E4F4A] hover:underline"
                  >
                    {src.name}
                    <ExternalLink size={11} aria-hidden="true" />
                  </a>
                ))}
              </div>
            </div>
          </div>
        </section>
      </div>
    </PageContainer>
  );
}
