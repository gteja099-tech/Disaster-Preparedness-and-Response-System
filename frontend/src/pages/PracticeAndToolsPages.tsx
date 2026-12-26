import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Brain,
  CalendarClock,
  ClipboardList,
  FileText,
  QrCode,
  ScanLine,
  SearchCheck,
  ShieldAlert,
  Users,
  Wallet,
} from 'lucide-react';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { EmptyState, LoadingState, NoticeBanner } from '../components/ui/SaathiUI';
import { FamilyPractice } from '../features/drill/FamilyPractice';
import { InventoryBudgetPanel } from '../features/inventory/InventoryBudgetPanel';
import { KitScanner } from '../features/kit/KitScanner';
import { GuideOfflinePanel } from '../features/offline/GuideOfflinePanel';
import { QrCardPanel } from '../features/qr/QrCardPanel';
import { ClaimChecker } from '../features/verify/ClaimChecker';
import { PdfSimplifier } from '../features/verify/PdfSimplifier';
import { useApp } from '../services/appContext';

function NoPlanNotice() {
  const { user, authChecked, plansLoaded } = useApp();
  if (!authChecked || (user && !plansLoaded)) {
    return <LoadingState message="Loading your family plan…" />;
  }
  return (
    <EmptyState
      icon={<ClipboardList size={26} />}
      title={user ? 'Create a family plan first' : 'Sign in to use your family plan here'}
      description={
        user
          ? 'This activity works using your real saved contacts, meeting points, and supplies.'
          : 'Sign in or create an account to save your household details and try this activity.'
      }
      action={
        user ? (
          <Link to="/plan/new" className="btn-teal">
            Create my family plan
            <ArrowRight size={16} aria-hidden="true" />
          </Link>
        ) : (
          <>
            <Link to="/login" className="btn-teal">
              Sign in
            </Link>
            <Link to="/register" className="btn-outline">
              Create an account
            </Link>
          </>
        )
      }
    />
  );
}

const PRACTICE_ACTIVITIES = [
  {
    mode: 'simulation' as const,
    to: '/practice/simulation',
    title: 'Practise an emergency',
    desc: 'Walk through one fictional situation at a time and talk about your choices together.',
    icon: Users,
  },
  {
    mode: 'stress-test' as const,
    to: '/practice/stress-test',
    title: 'Find gaps in your plan',
    desc: 'Choose possible problems like lost signal or a blocked road to spot missing details.',
    icon: SearchCheck,
  },
  {
    mode: 'memory' as const,
    to: '/practice/memory',
    title: 'Test what you remember',
    desc: 'A quiet, private quiz to see if you recall key contacts and meeting points.',
    icon: Brain,
  },
];

export function PracticePage({ mode = 'hub' }: { mode?: 'hub' | 'simulation' | 'stress-test' | 'memory' }) {
  const { lang, user, activePlan } = useApp();
  const navigate = useNavigate();

  const headerCopy = {
    hub: {
      eyebrow: 'Practice only — fictional scenarios',
      title: 'Practise with your family',
      subtitle: 'Rehearse calm steps together before an emergency. Practice never changes your saved plan or sends real alerts.',
    },
    simulation: {
      eyebrow: 'Practice only — fictional scenario',
      title: 'Practise an emergency',
      subtitle: 'Talk through one realistic disruption at a time so everyone knows what to do.',
    },
    'stress-test': {
      eyebrow: 'Practice only — plan check',
      title: 'Find gaps in your plan',
      subtitle: 'Select potential problems to see what is missing from your contacts or meeting plan.',
    },
    memory: {
      eyebrow: 'Practice only — stays private',
      title: 'Test what you remember',
      subtitle: 'One quick question at a time to help your family recall key contacts and meeting places.',
    },
  }[mode];

  return (
    <PageTransition>
      <PageHeader
        eyebrow={headerCopy.eyebrow}
        title={headerCopy.title}
        subtitle={headerCopy.subtitle}
      />

      <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-7 space-y-7">
        {/* Three clearly differentiated activities */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {PRACTICE_ACTIVITIES.map((act) => {
            const Icon = act.icon;
            const active = mode === act.mode;
            return (
              <Link
                key={act.mode}
                to={act.to}
                className={`rounded-2xl p-5 border-2 transition-all flex flex-col justify-between gap-3 ${
                  active
                    ? 'border-[#0E4F4A] bg-[#E6F2ED]'
                    : 'border-[#DCE2DC] bg-white hover:border-[#0E4F4A]/50'
                }`}
              >
                <div>
                  <span
                    className={`w-10 h-10 rounded-xl flex items-center justify-center mb-3 ${
                      active ? 'bg-[#0E4F4A] text-white' : 'bg-[#F1EEE8] text-[#0E4F4A]'
                    }`}
                  >
                    <Icon size={20} aria-hidden="true" />
                  </span>
                  <h2 className="font-display font-bold text-[18px] text-[#0C302A]">
                    {act.title}
                  </h2>
                  <p className="text-[14px] text-[#526762] mt-1 leading-[1.5]">
                    {act.desc}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 text-[13.5px] font-semibold text-[#0E4F4A]">
                  {active ? 'Currently open' : 'Start'} <ArrowRight size={14} aria-hidden="true" />
                </span>
              </Link>
            );
          })}
        </div>

        <NoticeBanner tone="info">
          <span className="inline-flex items-center gap-1.5">
            <ShieldAlert size={16} className="text-[#0E4F4A] shrink-0" aria-hidden="true" />
            All practice scenarios are fictional exercises — never real warnings or emergency instructions.
          </span>
        </NoticeBanner>

        {!user || !activePlan ? (
          <NoPlanNotice />
        ) : (
          <FamilyPractice
            key={`${user.id}:${activePlan.id}:${mode}`}
            plan={activePlan}
            accountId={user.id}
            lang={lang}
            initialRecall={mode === 'memory'}
            onExit={() => navigate('/plan')}
            onOpenContactEditor={() => navigate('/contacts')}
            onOpenPlaceEditor={() => navigate('/plan')}
          />
        )}
      </div>
    </PageTransition>
  );
}

export function KitScannerPage() {
  const { lang, activePlan, refreshPlan, replacePlanInState } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Supply helper"
        title="Scan my supplies"
        subtitle="Take or upload a photo of your emergency kit to spot possible items. You always confirm every checklist update yourself."
      />
      <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        {!activePlan ? (
          <NoPlanNotice />
        ) : (
          <KitScanner
            plan={activePlan}
            lang={lang}
            onPlanUpdated={replacePlanInState}
            onRefreshPlan={() => refreshPlan(activePlan.id)}
          />
        )}
      </div>
    </PageTransition>
  );
}

export function MisinformationPage() {
  const { lang, locationId, selectedHazard } = useApp();
  const navigate = useNavigate();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Fact check"
        title="Check a forwarded message"
        subtitle="Paste a message you received to compare it against reviewed safety guidance. Links are never opened automatically."
      />
      <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        <ClaimChecker
          defaultHazard={selectedHazard}
          defaultLocationId={locationId}
          lang={lang}
          onOpenAlerts={() => navigate('/alerts')}
        />
      </div>
    </PageTransition>
  );
}

export function DocumentSimplifierPage() {
  const { lang, user } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Document helper"
        title="Understand a document"
        subtitle="Upload an emergency PDF (up to 8 MB, 12 pages) to pull out clear page-by-page points next to the original."
      />
      <div className="max-w-[1080px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        <PdfSimplifier lang={lang} accountId={user?.id ?? null} />
      </div>
    </PageTransition>
  );
}

export function QrCardPage() {
  const { lang } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Offline card"
        title="Create an emergency card"
        subtitle="Make a simple printable QR card right in your browser. Nothing is uploaded or shared."
      />
      <div className="max-w-[880px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        <QrCardPanel lang={lang} />
      </div>
    </PageTransition>
  );
}

export function BudgetExpiryPage({ focus }: { focus: 'budget' | 'expiry' }) {
  const { lang, activePlan, demoMode } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Emergency supplies"
        title={focus === 'budget' ? 'Plan my shopping budget' : 'Check expiry dates'}
        subtitle={
          focus === 'budget'
            ? 'See what you can buy first with your budget in rupees. Unknown prices stay clearly marked.'
            : 'Keep track of which items have expired, are expiring soon, or need a date added.'
        }
        actions={
          <Link to="/checklist" className="btn-outline">
            Open my checklist
          </Link>
        }
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        {!activePlan ? (
          <NoPlanNotice />
        ) : (
          <InventoryBudgetPanel plan={activePlan} lang={lang} demoMode={demoMode} />
        )}
      </div>
    </PageTransition>
  );
}

export function OfflineResourcesPage() {
  const { lang, locationId, selectedHazard, demoMode } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Offline reading"
        title="Offline resources"
        subtitle="Save public safety guides and emergency numbers to read without internet. Private family plans are never stored offline automatically."
      />
      <div className="max-w-[1080px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        <GuideOfflinePanel
          lang={lang}
          defaultHazard={selectedHazard}
          defaultLocationId={locationId}
          demoMode={demoMode}
        />
      </div>
    </PageTransition>
  );
}

const ALL_TOOLS = [
  { to: '/tools/misinformation', title: 'Check a forwarded message', desc: 'Compare a message against reviewed safety guidance.', icon: SearchCheck },
  { to: '/tools/document-simplifier', title: 'Understand a document', desc: 'Pull clear page-by-page points out of an emergency PDF.', icon: FileText },
  { to: '/tools/kit-scanner', title: 'Scan my supplies', desc: 'Upload a kit photo to review suggested supply items.', icon: ScanLine },
  { to: '/tools/budget', title: 'Plan my shopping budget', desc: 'Prioritize missing emergency items within your INR budget.', icon: Wallet },
  { to: '/tools/expiry', title: 'Check expiry dates', desc: 'Track expired, expiring soon, and undated supplies.', icon: CalendarClock },
  { to: '/tools/qr-card', title: 'Create an emergency card', desc: 'Build a printable offline QR card right in your browser.', icon: QrCode },
];

export function ToolsHubPage() {
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Preparedness tools"
        title="Helpful tools for your family"
        subtitle="Simple helpers for checking messages, reading notices, planning supplies, and printing emergency cards."
      />
      <div className="max-w-[1120px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {ALL_TOOLS.map((tool) => {
            const Icon = tool.icon;
            return (
              <Link
                key={tool.to}
                to={tool.to}
                className="bg-white border border-[#DCE2DC] hover:border-[#0E4F4A] rounded-2xl p-6 transition-all flex flex-col justify-between gap-4 group"
              >
                <div>
                  <span className="w-11 h-11 rounded-xl bg-[#E6F2ED] text-[#0E4F4A] flex items-center justify-center mb-3.5">
                    <Icon size={20} aria-hidden="true" />
                  </span>
                  <h2 className="font-display font-bold text-[19px] text-[#0C302A] group-hover:text-[#0E4F4A]">
                    {tool.title}
                  </h2>
                  <p className="text-[14.5px] text-[#526762] mt-1 leading-[1.55]">
                    {tool.desc}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 text-[14px] font-semibold text-[#0E4F4A]">
                  Open tool <ArrowRight size={15} aria-hidden="true" />
                </span>
              </Link>
            );
          })}
        </div>
      </div>
    </PageTransition>
  );
}
