import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowUpRight, Download, Printer, Trash2 } from 'lucide-react';
import { describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { PlanEditor } from '../components/PlanEditor';
import { KitScanner } from '../features/kit/KitScanner';
import { HAZARD_LABELS, LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import { getHouseholdTotal, type PlanInput } from '../types/api';
import { buildSelfContainedPlanHtml, triggerHtmlDownload } from '../utils/planExport';

function RequirePlanPrompt() {
  const { user } = useApp();
  return (
    <div className="max-w-[720px] mx-auto px-4 sm:px-6 py-20 text-center">
      <p className="eyebrow mb-3">Private Household Record</p>
      <h1 className="heading-lg text-[#0C302A] mb-4">
        {user ? 'Create your first family plan.' : 'Sign in to view your plan.'}
      </h1>
      <p className="text-[#526762] mb-8">
        {user
          ? 'Use the five-step wizard to generate a personalized checklist, contact directory, and printable emergency sheet.'
          : 'Sign in or load a development preview household to explore saved plans.'}
      </p>
      <Link to={user ? '/plan/new' : '/login'} className="btn-teal">
        {user ? 'Build my plan' : 'Sign in or preview'}
        <ArrowUpRight size={15} />
      </Link>
    </div>
  );
}

export function PlanDetailsPage() {
  const { lang, activePlan, updatePlan, deletePlan, toggleChecklistItem, refreshPlan, replacePlanInState } = useApp();
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const [includePrivate, setIncludePrivate] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  if (!activePlan) return <RequirePlanPrompt />;

  async function handleSave(nextInput: PlanInput) {
    if (!activePlan) return;
    setSaving(true);
    setError(null);
    setStatus(null);
    try {
      const updated = await updatePlan(activePlan.id, activePlan.version, nextInput);
      setEditing(false);
      setStatus(`Saved plan v${updated.version}.`);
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

  const totalMembers = getHouseholdTotal(activePlan.input.household);
  const supplies = activePlan.checklist.filter((c) => c.category === 'supply');

  return (
    <PageTransition>
      <PageHeader
        eyebrow={`Family plan v${activePlan.version} · ${LOCATION_LABELS[lang][activePlan.input.locationId]}`}
        title={`${HAZARD_LABELS[lang][activePlan.input.hazard]} plan`}
        subtitle={`Prepared for ${totalMembers} household member(s). ${activePlan.guide.summary}`}
        actions={
          <div className="flex flex-wrap gap-2.5 no-print">
            <button type="button" onClick={() => setEditing((e) => !e)} className="btn-outline">
              {editing ? 'Close editor' : 'Edit plan'}
            </button>
            <button type="button" onClick={() => window.print()} className="btn-outline">
              <Printer size={15} /> Print / PDF
            </button>
            <Link to="/practice" className="btn-teal">
              Practice drill
              <ArrowUpRight size={15} />
            </Link>
          </div>
        }
      />

      <div className="max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-10 py-12 space-y-12">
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

        {/* Export Privacy Controls */}
        <section className="no-print border-b border-[#C9D0C8] pb-8 flex flex-wrap items-center justify-between gap-4">
          <label className="flex items-center gap-3 text-[0.9rem] text-[#0C302A] cursor-pointer">
            <input
              type="checkbox"
              checked={includePrivate}
              onChange={(e) => setIncludePrivate(e.target.checked)}
              className="w-4 h-4 accent-[#0E4F4A]"
            />
            <span>Include private phone numbers and meeting points in HTML download</span>
          </label>
          <div className="flex flex-wrap gap-3">
            <button type="button" onClick={handleDownloadHtml} className="btn-outline text-[0.88rem]">
              <Download size={15} /> Download HTML
            </button>
            <button
              type="button"
              onClick={handleDelete}
              className="btn-outline text-[0.88rem] text-[#9B1C1C] border-[#C84040]/40 hover:border-[#9B1C1C]"
            >
              <Trash2 size={15} /> Delete plan
            </button>
          </div>
        </section>

        {/* Summary Grid */}
        <section className="grid grid-cols-1 md:grid-cols-3 gap-8 border-b border-[#C9D0C8] pb-10">
          <div>
            <p className="eyebrow mb-2">Meeting point</p>
            <p className="font-display font-bold text-[22px] tracking-[-0.015em] text-[#0C302A]">
              {activePlan.input.meetingPoint || 'Not recorded yet'}
            </p>
            <p className="text-[14px] text-[#526762] mt-1">
              Backup: {activePlan.input.backupMeetingPoint || 'Not recorded'}
            </p>
          </div>
          <div>
            <p className="eyebrow mb-2">Check-in schedule</p>
            <p className="font-display font-bold text-[22px] tracking-[-0.015em] text-[#0C302A]">
              {activePlan.input.checkIn || 'Not recorded'}
            </p>
            <p className="text-[14px] text-[#526762] mt-1">
              Channel: {activePlan.input.channel}
            </p>
          </div>
          <div>
            <p className="eyebrow mb-2">Contacts</p>
            <p className="font-display font-bold text-[22px] tracking-[-0.015em] text-[#0C302A] tabular-nums">
              {activePlan.input.contacts.length} recorded
            </p>
            <Link to="/contacts" className="text-[0.86rem] text-[#0E4F4A] underline underline-offset-4">
              Manage contacts
            </Link>
          </div>
        </section>

        {/* Checklist & Kit Scanner */}
        <section>
          <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-[#0C302A]">
            <h2 className="heading-md text-[#0C302A]">
              Supply checklist ({supplies.filter((s) => s.done).length}/{supplies.length})
            </h2>
            <KitScanner
              plan={activePlan}
              lang={lang}
              onPlanUpdated={replacePlanInState}
              onRefreshPlan={() => refreshPlan(activePlan.id)}
            />
          </div>
          <ul className="divide-y divide-[#C9D0C8]">
            {supplies.map((item) => (
              <li key={item.id} className="py-4">
                <label className="flex items-center gap-3.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={item.done}
                    onChange={(e) =>
                      toggleChecklistItem(activePlan.id, item.id, activePlan.version, e.target.checked)
                    }
                    className="w-4 h-4 accent-[#0E4F4A]"
                  />
                  <span className={item.done ? 'line-through text-[#526762]' : 'text-[#0C302A]'}>
                    {item.label}
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </section>

        {/* Guidance Phases */}
        <section className="divide-y divide-[#C9D0C8] border-t border-[#0C302A]">
          {activePlan.guide.sections.map((sec) => (
            <div key={sec.id} className="py-7 grid grid-cols-1 md:grid-cols-12 gap-4">
              <h3 className="md:col-span-4 heading-md text-[#0C302A]">{sec.title}</h3>
              <p className="md:col-span-8 text-[#526762] leading-relaxed">{sec.body}</p>
            </div>
          ))}
        </section>
      </div>
    </PageTransition>
  );
}

export function ChecklistPage() {
  const { lang, activePlan, toggleChecklistItem, refreshPlan, replacePlanInState } = useApp();
  if (!activePlan) return <RequirePlanPrompt />;

  const doneCount = activePlan.checklist.filter((c) => c.done).length;
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Emergency supplies & tasks"
        title="Supply checklist"
        subtitle="Track actual items gathered for your household. Checklist progress never guarantees actual safety."
        actions={
          <KitScanner
            plan={activePlan}
            lang={lang}
            onPlanUpdated={replacePlanInState}
            onRefreshPlan={() => refreshPlan(activePlan.id)}
          />
        }
      />
      <div className="max-w-[1040px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        <div className="pb-6 mb-4 border-b border-[#0C302A] flex items-baseline justify-between">
          <span className="font-display font-extrabold text-[clamp(32px,3.6vw,44px)] tracking-[-0.03em] text-[#0E4F4A] tabular-nums">
            {String(doneCount).padStart(2, '0')} / {String(activePlan.checklist.length).padStart(2, '0')}
          </span>
          <Link to="/tools/budget" className="text-[14px] text-[#0E4F4A] underline underline-offset-4">
            Plan purchase budget
          </Link>
        </div>
        <ul className="divide-y divide-[#C9D0C8] border-b border-[#C9D0C8]">
          {activePlan.checklist.map((item) => (
            <li key={item.id} className="py-4 flex items-center justify-between gap-4">
              <label className="flex items-center gap-3.5 cursor-pointer flex-1">
                <input
                  type="checkbox"
                  checked={item.done}
                  onChange={(e) => {
                    toggleChecklistItem(activePlan.id, item.id, activePlan.version, e.target.checked).catch(
                      (err) => window.alert(describeApiError(err))
                    );
                  }}
                  className="w-4 h-4 accent-[#0E4F4A]"
                />
                <span className={item.done ? 'line-through text-[#526762]' : 'text-[#0C302A]'}>
                  {item.label}
                </span>
              </label>
              <span className="eyebrow">{item.category}</span>
            </li>
          ))}
        </ul>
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
        title="Emergency contacts"
        subtitle="Keep one single named primary contact and at least one distinct backup contact with a separate phone number."
      />
      <div className="max-w-[1040px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        <PlanEditor
          input={activePlan.input}
          version={activePlan.version}
          lang={lang}
          focusTarget="contacts"
          saving={saving}
          errorMsg={error}
          statusMsg={msg}
          onSave={async (next) => {
            setSaving(true);
            setError(null);
            setMsg(null);
            try {
              const updated = await updatePlan(activePlan.id, activePlan.version, next);
              setMsg(`Contacts updated (plan v${updated.version}).`);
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
        eyebrow="Saved records"
        title="Plan history"
        subtitle="Review, switch between, or remove your saved family emergency plans."
        actions={
          <Link to="/plan/new" className="btn-teal">
            Create new plan
          </Link>
        }
      />
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        {plans.length === 0 ? (
          <p className="text-[#526762]">No saved plans found yet.</p>
        ) : (
          <ul className="divide-y divide-[#C9D0C8] border-y border-[#C9D0C8]">
            {plans.map((p) => (
              <li key={p.id} className="py-6 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h2 className="font-display font-bold text-[22px] tracking-[-0.015em] text-[#0C302A]">
                    {p.title || `${HAZARD_LABELS[lang][p.input.hazard]} Plan`}
                  </h2>
                  <p className="text-[0.88rem] text-[#526762]">
                    {LOCATION_LABELS[lang][p.input.locationId]} • Version {p.version} • {p.doneCount}/{p.totalCount} items
                  </p>
                </div>
                <div className="flex gap-3">
                  <Link
                    to="/plan"
                    onClick={() => setActivePlanId(p.id)}
                    className="btn-outline text-[0.86rem]"
                  >
                    Open
                  </Link>
                  <button
                    type="button"
                    onClick={() => deletePlan(p.id)}
                    className="btn-outline text-[0.86rem] text-[#9B1C1C]"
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
