import { useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowRight,
  CalendarClock,
  CheckSquare,
  ClipboardList,
  Download,
  Package,
  Printer,
  ScanLine,
  Trash2,
  Wallet,
} from 'lucide-react';
import { describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { PlanEditor } from '../components/PlanEditor';
import {
  EmptyState,
  NoticeBanner,
  ProgressBar,
  SegmentedTabs,
  StatusPill,
} from '../components/ui/SaathiUI';
import { InventoryBudgetPanel } from '../features/inventory/InventoryBudgetPanel';
import { KitScanner } from '../features/kit/KitScanner';
import { LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import { getHouseholdTotal, type PlanInput } from '../types/api';
import { DISASTER_BY_HAZARD } from '../utils/disasterMeta';
import { buildSelfContainedPlanHtml, triggerHtmlDownload } from '../utils/planExport';

function RequirePlanPrompt() {
  const { user } = useApp();
  return (
    <div className="max-w-[760px] mx-auto px-4 sm:px-6 py-16">
      <EmptyState
        icon={<ClipboardList size={26} />}
        title={user ? 'Create your first family plan' : 'Sign in to open your family plan'}
        description={
          user
            ? 'It takes a few minutes to create a personalized checklist, contact list, and printable copy.'
            : 'Sign in or create an account to save your family plan, checklist, and supplies privately.'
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
    </div>
  );
}

export function PlanDetailsPage() {
  const {
    lang,
    activePlan,
    updatePlan,
    deletePlan,
    toggleChecklistItem,
  } = useApp();
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const [includePrivate, setIncludePrivate] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  if (!activePlan) return <RequirePlanPrompt />;

  const meta = DISASTER_BY_HAZARD[activePlan.input.hazard];
  const totalMembers = getHouseholdTotal(activePlan.input.household);
  const doneCount = activePlan.checklist.filter((c) => c.done).length;
  const totalCount = activePlan.checklist.length;

  async function handleSave(nextInput: PlanInput, confirmReset = false) {
    if (!activePlan) return;
    setSaving(true);
    setError(null);
    setStatus(null);
    try {
      const updated = await updatePlan(activePlan.id, activePlan.version, nextInput, confirmReset);
      setEditing(false);
      setStatus(`Saved changes to your plan.`);
      void updated;
    } catch (err) {
      setError(describeApiError(err));
    } finally {
      setSaving(false);
    }
  }

  function handleDownloadHtml() {
    if (!activePlan) return;
    const html = buildSelfContainedPlanHtml(activePlan, { includePrivateDetails: includePrivate });
    triggerHtmlDownload(`saathi-${activePlan.input.hazard}-plan.html`, html);
  }

  async function handleDelete() {
    if (!activePlan) return;
    if (!window.confirm('Delete this saved family plan? This cannot be undone.')) return;
    try {
      await deletePlan(activePlan.id);
      navigate('/dashboard');
    } catch (err) {
      setError(describeApiError(err));
    }
  }

  return (
    <PageTransition>
      <PageHeader
        eyebrow={`${LOCATION_LABELS[lang][activePlan.input.locationId]} · ${meta.shortTitle[lang]}`}
        title={activePlan.title || activePlan.input.title || `${meta.shortTitle[lang]} family plan`}
        subtitle={`Prepared for ${totalMembers} ${totalMembers === 1 ? 'person' : 'people'}.`}
        actions={
          <div className="flex flex-wrap gap-2 no-print">
            <button type="button" onClick={() => setEditing((e) => !e)} className="btn-outline">
              {editing ? 'Close editor' : 'Edit plan'}
            </button>
            <button type="button" onClick={() => window.print()} className="btn-outline">
              <Printer size={16} aria-hidden="true" /> Print
            </button>
            <Link to="/checklist" className="btn-teal">
              Open checklist
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>
        }
      />

      <div className="max-w-[1120px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-8">
        {status && <NoticeBanner tone="success">{status}</NoticeBanner>}
        {error && <NoticeBanner tone="danger">{error}</NoticeBanner>}

        {editing && (
          <PlanEditor
            input={activePlan.input}
            version={activePlan.version}
            lang={lang}
            saving={saving}
            errorMsg={error}
            statusMsg={status}
            onSave={handleSave}
            onCancel={() => setEditing(false)}
          />
        )}

        {/* Overview summary cards */}
        <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5">
            <p className="text-[13.5px] font-semibold text-[#526762] mb-1">Meeting points</p>
            <p className="font-display font-bold text-[19px] text-[#0C302A]">
              {activePlan.input.meetingPoint || 'Not set yet'}
            </p>
            <p className="text-[14px] text-[#526762] mt-1">
              Backup: {activePlan.input.backupMeetingPoint || 'Not set yet'}
            </p>
          </div>
          <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5">
            <p className="text-[13.5px] font-semibold text-[#526762] mb-1">Check-in plan</p>
            <p className="font-display font-bold text-[19px] text-[#0C302A]">
              {activePlan.input.checkIn || 'Not set yet'}
            </p>
            <p className="text-[14px] text-[#526762] mt-1">
              Preferred: {activePlan.input.channel.toUpperCase()}
            </p>
          </div>
          <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5">
            <p className="text-[13.5px] font-semibold text-[#526762] mb-1">Family contacts</p>
            <p className="font-display font-bold text-[19px] text-[#0C302A] tabular-nums">
              {activePlan.input.contacts.length} saved
            </p>
            <Link to="/contacts" className="text-[14px] font-semibold text-[#0E4F4A] hover:underline mt-1 inline-block">
              Manage contacts
            </Link>
          </div>
        </section>

        {/* Progress & Download */}
        <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="heading-md text-[#0C302A]">Checklist progress</h2>
              <p className="text-[14.5px] text-[#526762] mt-0.5">
                {doneCount} of {totalCount} preparation tasks completed
              </p>
            </div>
            <Link to="/practice" className="btn-outline">
              Practise this plan
            </Link>
          </div>
          <ProgressBar value={doneCount} max={totalCount} />

          <ul className="divide-y divide-[#ECEFE9] pt-2">
            {activePlan.checklist.slice(0, 6).map((item) => (
              <li key={item.id} className="py-3">
                <label className="flex items-start gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={item.done}
                    onChange={(e) => {
                      toggleChecklistItem(activePlan.id, item.id, activePlan.version, e.target.checked).catch(
                        (err) => setError(describeApiError(err))
                      );
                    }}
                    className="w-5 h-5 mt-0.5 accent-[#0E4F4A] shrink-0"
                  />
                  <span className={`text-[15.5px] ${item.done ? 'line-through text-[#526762]' : 'text-[#0C302A]'}`}>
                    {item.label}
                  </span>
                </label>
              </li>
            ))}
          </ul>
          {activePlan.checklist.length > 6 && (
            <Link to="/checklist" className="inline-flex items-center gap-1 text-[14.5px] font-semibold text-[#0E4F4A] hover:underline">
              See all {activePlan.checklist.length} items <ArrowRight size={15} />
            </Link>
          )}
        </section>

        {/* Download & Delete */}
        <section className="no-print bg-[#F8F8F6] border border-[#DCE2DC] rounded-2xl p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <label className="flex items-center gap-2.5 text-[14.5px] text-[#0C302A] cursor-pointer">
            <input
              type="checkbox"
              checked={includePrivate}
              onChange={(e) => setIncludePrivate(e.target.checked)}
              className="w-4 h-4 accent-[#0E4F4A]"
            />
            <span>Include phone numbers and meeting points in download</span>
          </label>
          <div className="flex flex-wrap gap-2.5">
            <button type="button" onClick={handleDownloadHtml} className="btn-outline">
              <Download size={16} aria-hidden="true" /> Download plan
            </button>
            <button
              type="button"
              onClick={handleDelete}
              className="btn-outline text-[#B42318] border-[#F0B4AE] hover:bg-[#FFF3F2]"
            >
              <Trash2 size={16} aria-hidden="true" /> Delete plan
            </button>
          </div>
        </section>
      </div>
    </PageTransition>
  );
}

type SuppliesTab = 'checklist' | 'supplies' | 'budget' | 'expiry' | 'scan';

export function ChecklistPage() {
  const {
    lang,
    activePlan,
    demoMode,
    toggleChecklistItem,
    refreshPlan,
    replacePlanInState,
  } = useApp();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = (searchParams.get('tab') as SuppliesTab | null) ?? 'checklist';
  const [activeTab, setActiveTab] = useState<SuppliesTab>(
    ['checklist', 'supplies', 'budget', 'expiry', 'scan'].includes(initialTab) ? initialTab : 'checklist'
  );
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const versionRef = useRef<number>(activePlan?.version ?? 1);
  const toggleQueueRef = useRef<Promise<void>>(Promise.resolve());
  if (activePlan && activePlan.version > versionRef.current) {
    versionRef.current = activePlan.version;
  }

  function handleChecklistToggle(itemId: string, done: boolean) {
    if (!activePlan) return;
    setErrMsg(null);
    const planId = activePlan.id;
    toggleQueueRef.current = toggleQueueRef.current
      .catch(() => undefined)
      .then(async () => {
        const updated = await toggleChecklistItem(planId, itemId, versionRef.current, done);
        versionRef.current = updated.version;
      })
      .catch((err) => {
        setErrMsg(describeApiError(err));
      });
  }

  if (!activePlan) return <RequirePlanPrompt />;

  const supplies = activePlan.checklist.filter((c) => c.category === 'supply');
  const tasks = activePlan.checklist.filter((c) => c.category !== 'supply');
  const doneCount = activePlan.checklist.filter((c) => c.done).length;
  const totalCount = activePlan.checklist.length;

  function changeTab(tab: SuppliesTab) {
    setActiveTab(tab);
    setSearchParams(tab === 'checklist' ? {} : { tab });
  }

  return (
    <PageTransition>
      <PageHeader
        eyebrow="Emergency supplies"
        title="Your checklist and supplies"
        subtitle="Keep track of what you have ready, what you still need to buy, and upcoming expiry dates."
      />

      <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-7 space-y-6">
        <SegmentedTabs
          ariaLabel="Emergency supplies sections"
          activeId={activeTab}
          onChange={changeTab}
          tabs={[
            { id: 'checklist', label: 'My checklist', count: totalCount, icon: <CheckSquare size={16} /> },
            { id: 'supplies', label: 'My supplies', icon: <Package size={16} /> },
            { id: 'budget', label: 'Shopping budget', icon: <Wallet size={16} /> },
            { id: 'expiry', label: 'Expiry dates', icon: <CalendarClock size={16} /> },
            { id: 'scan', label: 'Scan supplies', icon: <ScanLine size={16} /> },
          ]}
        />

        {errMsg && <NoticeBanner tone="danger">{errMsg}</NoticeBanner>}

        {activeTab === 'checklist' && (
          <div className="space-y-6">
            <div className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="heading-md text-[#0C302A]">
                  {doneCount} of {totalCount} preparation tasks completed
                </h2>
                <StatusPill tone={doneCount === totalCount && totalCount > 0 ? 'success' : 'neutral'}>
                  {totalCount - doneCount} remaining
                </StatusPill>
              </div>
              <ProgressBar value={doneCount} max={totalCount} />
            </div>

            {supplies.length > 0 && (
              <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6">
                <h3 className="font-display font-bold text-[19px] text-[#0C302A] mb-3">
                  Emergency supplies ({supplies.filter((s) => s.done).length} of {supplies.length})
                </h3>
                <ul className="space-y-2.5">
                  {supplies.map((item) => (
                    <li key={item.id}>
                      <label className="flex items-start gap-3.5 p-3.5 rounded-xl border border-[#E5EAE5] bg-[#F8F8F6] hover:border-[#0E4F4A] cursor-pointer transition-colors">
                        <input
                          type="checkbox"
                          checked={item.done}
                          onChange={(e) => handleChecklistToggle(item.id, e.target.checked)}
                          className="w-5 h-5 mt-0.5 accent-[#0E4F4A] shrink-0"
                        />
                        <div className="min-w-0">
                          <span className={`block text-[15.5px] font-medium ${item.done ? 'line-through text-[#526762]' : 'text-[#0C302A]'}`}>
                            {item.label}
                          </span>
                          {item.note && (
                            <span className="block text-[13.5px] text-[#526762] mt-0.5">{item.note}</span>
                          )}
                        </div>
                      </label>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {tasks.length > 0 && (
              <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6">
                <h3 className="font-display font-bold text-[19px] text-[#0C302A] mb-3">
                  Safety tasks ({tasks.filter((t) => t.done).length} of {tasks.length})
                </h3>
                <ul className="space-y-2.5">
                  {tasks.map((item) => (
                    <li key={item.id}>
                      <label className="flex items-start gap-3.5 p-3.5 rounded-xl border border-[#E5EAE5] bg-[#F8F8F6] hover:border-[#0E4F4A] cursor-pointer transition-colors">
                        <input
                          type="checkbox"
                          checked={item.done}
                          onChange={(e) => handleChecklistToggle(item.id, e.target.checked)}
                          className="w-5 h-5 mt-0.5 accent-[#0E4F4A] shrink-0"
                        />
                        <div className="min-w-0">
                          <span className={`block text-[15.5px] font-medium ${item.done ? 'line-through text-[#526762]' : 'text-[#0C302A]'}`}>
                            {item.label}
                          </span>
                          {item.note && (
                            <span className="block text-[13.5px] text-[#526762] mt-0.5">{item.note}</span>
                          )}
                        </div>
                      </label>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>
        )}

        {(activeTab === 'supplies' || activeTab === 'budget' || activeTab === 'expiry') && (
          <InventoryBudgetPanel
            plan={activePlan}
            lang={lang}
            demoMode={demoMode}
            section={activeTab}
          />
        )}

        {activeTab === 'scan' && (
          <div className="bg-white border border-[#DCE2DC] rounded-2xl p-6">
            <h2 className="heading-md text-[#0C302A] mb-1">Scan my supplies</h2>
            <p className="text-[15px] text-[#526762] mb-5">
              Upload a photo of your emergency kit to review possible items. Nothing is
              checked off automatically.
            </p>
            <KitScanner
              plan={activePlan}
              lang={lang}
              onPlanUpdated={replacePlanInState}
              onRefreshPlan={() => refreshPlan(activePlan.id)}
            />
          </div>
        )}
      </div>
    </PageTransition>
  );
}

export function ContactsPage() {
  const { lang, activePlan, updatePlan } = useApp();
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (!activePlan) return <RequirePlanPrompt />;

  return (
    <PageTransition>
      <PageHeader
        eyebrow="Private directory"
        title="Family contacts"
        subtitle="Keep one main trusted contact and at least one backup person with a different phone number."
      />
      <div className="max-w-[920px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        <PlanEditor
          input={activePlan.input}
          version={activePlan.version}
          lang={lang}
          focusTarget="contacts"
          saving={saving}
          errorMsg={error}
          statusMsg={msg}
          onSave={async (next, confirmReset = false) => {
            setSaving(true);
            setError(null);
            setMsg(null);
            try {
              await updatePlan(activePlan.id, activePlan.version, next, confirmReset);
              setMsg('Your contacts have been updated.');
            } catch (err) {
              setError(describeApiError(err));
            } finally {
              setSaving(false);
            }
          }}
          onCancel={() => navigate('/plan')}
        />
      </div>
    </PageTransition>
  );
}

export function HistoryPage() {
  const { lang, plans, setActivePlanId, deletePlan } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Saved plans"
        title="Your family plans"
        subtitle="Switch between, review, or remove your saved household emergency plans."
        actions={
          <Link to="/plan/new" className="btn-teal">
            Create new plan
          </Link>
        }
      />
      <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-10">
        {plans.length === 0 ? (
          <EmptyState
            icon={<ClipboardList size={24} />}
            title="No saved plans yet"
            description="Create your first emergency plan to organize supplies, contacts, and meeting points."
            action={
              <Link to="/plan/new" className="btn-teal">
                Create my family plan
              </Link>
            }
          />
        ) : (
          <ul className="space-y-3">
            {plans.map((p) => (
              <li
                key={p.id}
                className="bg-white border border-[#DCE2DC] rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4"
              >
                <div>
                  <h2 className="font-display font-bold text-[19px] text-[#0C302A]">
                    {p.title || p.input.title || `${DISASTER_BY_HAZARD[p.input.hazard].shortTitle[lang]} family plan`}
                  </h2>
                  <p className="text-[14.5px] text-[#526762] mt-0.5">
                    {LOCATION_LABELS[lang][p.input.locationId]} · {p.doneCount} of {p.totalCount} tasks completed
                  </p>
                </div>
                <div className="flex gap-2.5">
                  <Link
                    to="/plan"
                    onClick={() => setActivePlanId(p.id)}
                    className="btn-outline text-[14.5px]"
                  >
                    Open
                  </Link>
                  <button
                    type="button"
                    onClick={() => deletePlan(p.id)}
                    className="btn-outline text-[14.5px] text-[#B42318] border-[#F0B4AE] hover:bg-[#FFF3F2]"
                  >
                    Delete
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </PageTransition>
  );
}
