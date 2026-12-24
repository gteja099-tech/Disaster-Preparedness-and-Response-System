import { Link, useNavigate } from 'react-router-dom';
import { ArrowUpRight } from 'lucide-react';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { FamilyPractice } from '../features/drill/FamilyPractice';
import { InventoryBudgetPanel } from '../features/inventory/InventoryBudgetPanel';
import { KitScanner } from '../features/kit/KitScanner';
import { GuideOfflinePanel } from '../features/offline/GuideOfflinePanel';
import { QrCardPanel } from '../features/qr/QrCardPanel';
import { ClaimChecker } from '../features/verify/ClaimChecker';
import { PdfSimplifier } from '../features/verify/PdfSimplifier';
import { useApp } from '../services/appContext';

function NoPlanNotice() {
  const { user } = useApp();
  return (
    <div className="py-12 border-b border-[#C9D0C8]">
      <p className="text-[#526762] mb-5 max-w-xl">
        {user
          ? 'Create a family plan first to run drills against your real contacts, meeting points, and supplies.'
          : 'Sign in or load a sample development preview household to explore this interactive module.'}
      </p>
      <Link to={user ? '/plan/new' : '/login'} className="btn-teal">
        {user ? 'Build my plan' : 'Sign in or load preview'}
        <ArrowUpRight size={15} />
      </Link>
    </div>
  );
}

export function PracticePage({ mode = 'hub' }: { mode?: 'hub' | 'simulation' | 'stress-test' | 'memory' }) {
  const { lang, user, activePlan } = useApp();
  const navigate = useNavigate();

  const titles = {
    hub: { eyebrow: 'Rehearsal · Practice only', title: 'Family practice' },
    simulation: { eyebrow: 'Feature 01 · Practice only', title: 'Disaster simulation' },
    'stress-test': { eyebrow: 'Feature 02 · Practice only', title: 'Stress test' },
    memory: { eyebrow: 'Feature 03 · Session only', title: 'Memory challenge' },
  }[mode];

  return (
    <PageTransition>
      <PageHeader
        eyebrow={titles.eyebrow}
        title={titles.title}
        subtitle="Fictional table-top rehearsals over your household plan. Practice choices never overwrite saved facts, never use survival scores, and stay strictly off live alerts."
      />
      <div className="max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        <div className="flex flex-wrap gap-3 mb-10 pb-6 border-b border-[#C9D0C8]">
          <Link
            to="/practice/simulation"
            className={`${mode === 'simulation' ? 'btn-teal' : 'btn-outline'} text-[14px]`}
          >
            Disaster simulation
          </Link>
          <Link
            to="/practice/stress-test"
            className={`${mode === 'stress-test' ? 'btn-teal' : 'btn-outline'} text-[14px]`}
          >
            Stress test
          </Link>
          <Link
            to="/practice/memory"
            className={`${mode === 'memory' ? 'btn-teal' : 'btn-outline'} text-[14px]`}
          >
            Memory challenge
          </Link>
        </div>
        {!user || !activePlan ? (
          <NoPlanNotice />
        ) : (
          <FamilyPractice
            key={`${user.id}:${activePlan.id}`}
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
        eyebrow="Feature 05 · Vision assistance"
        title="Emergency kit scanner"
        subtitle="Upload a supplies-only photo to suggest visible checklist items. Confirm every change manually — inventory counts and expiry dates are never auto-edited."
      />
      <div className="max-w-[1040px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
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
        eyebrow="Feature 06 · Evidence verification"
        title="Misinformation checker"
        subtitle="Paste forwarded messages to compare against reviewed guidance. Links are never auto-opened and failed lookups never fabricate verdicts."
      />
      <div className="max-w-[1040px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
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
        eyebrow="Feature 07 · Upload processing"
        title="Document simplifier"
        subtitle="Upload an advisory PDF (max 8 MiB, 12 pages) for page-numbered points alongside your local original. Uploaded documents are always marked unverified."
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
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
        eyebrow="Feature 10 · Local browser generator"
        title="Emergency QR card"
        subtitle="Create a minimal, printable card locally without contacting any third-party QR service. Fields start empty so nothing private is included by default."
      />
      <div className="max-w-[920px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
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
        eyebrow={focus === 'budget' ? 'Feature 11 · Exact INR math' : 'Feature 12 · Asia/Kolkata dates'}
        title={focus === 'budget' ? 'Budget planner' : 'Expiry tracker'}
        subtitle={
          focus === 'budget'
            ? 'Prioritize supply purchases using actual entered prices. Blank price stays distinct from ₹0.'
            : 'Track earliest user-entered supply expiry dates grouped by past, today, next 30 days, later, and missing.'
        }
      />
      <div className="max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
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
        eyebrow="Feature 08 · Low connectivity"
        title="Offline resources"
        subtitle="Deliberately save reviewed public disaster guides and helplines for offline reading. Private family data and live warnings are never cached."
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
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
