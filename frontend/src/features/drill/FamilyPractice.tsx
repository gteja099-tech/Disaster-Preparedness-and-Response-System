import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  Brain,
  CheckCircle2,
  Eye,
  EyeOff,
  History,
  LogOut,
  Play,
  RotateCcw,
  ShieldAlert,
  SkipForward,
  Undo2,
  Users,
} from 'lucide-react';
import { api, describeApiError } from '../../api/client';
import {
  HAZARD_LABELS,
  SCENARIO_LABELS,
  TRANSLATION_STATUS,
  UI_STRINGS,
} from '../../i18n/messages';
import type {
  DrillCheckCode,
  DrillCoachResponse,
  DrillResult,
  DrillRunResponse,
  Lang,
  Plan,
  ScenarioKey,
} from '../../types/api';
import {
  buildRecallPrompts,
  CANONICAL_SCENARIOS,
  canCompareRuns,
  checkRecallAnswer,
  compareDrillResults,
  normalizeHouseholdCount,
  runDrill,
  type PracticeContextKey,
} from './engine';

const FLAG_DRILL_HISTORY = import.meta.env.VITE_DRILL_HISTORY === 'true';
const FLAG_DRILL_COACH = import.meta.env.VITE_DRILL_COACH === 'true';

type SceneChoice = 'review' | 'not_agreed' | 'skip';

const CODE_TEXT: Record<Lang, Record<DrillCheckCode, string>> = {
  en: {
    offline_unconfirmed: 'Offline check-in not confirmed in this session',
    offline_confirmed: 'Offline check-in confirmed (self-reported)',
    primary_missing: 'Single named primary contact with phone missing',
    backup_missing: 'Distinct named backup contact with different phone missing',
    backup_recorded: 'Distinct backup contact recorded',
    place_missing: 'Primary meeting point missing',
    alternate_missing: 'Alternate meeting point missing',
    alternate_repeated: 'Alternate meeting point matches primary meeting point',
    alternate_recorded: 'Distinct alternate meeting point recorded',
  },
  hi: {
    offline_unconfirmed: 'इस सत्र में ऑफ़लाइन चेक-इन की पुष्टि नहीं हुई',
    offline_confirmed: 'ऑफ़लाइन चेक-इन पुष्ट (स्वयं-रिपोर्ट किया गया)',
    primary_missing: 'फ़ोन नंबर वाला एकल प्राथमिक संपर्क दर्ज नहीं है',
    backup_missing: 'अलग फ़ोन नंबर वाला वैकल्पिक संपर्क दर्ज नहीं है',
    backup_recorded: 'अलग वैकल्पिक संपर्क दर्ज है',
    place_missing: 'प्राथमिक मिलने का स्थान दर्ज नहीं है',
    alternate_missing: 'वैकल्पिक मिलने का स्थान दर्ज नहीं है',
    alternate_repeated: 'वैकल्पिक स्थान प्राथमिक स्थान के समान है',
    alternate_recorded: 'अलग वैकल्पिक स्थान दर्ज है',
  },
  te: {
    offline_unconfirmed: 'ఈ సెషన్‌లో ఆఫ్‌లైన్ చెక్-ఇన్ నిర్ధారించబడలేదు',
    offline_confirmed: 'ఆఫ్‌లైన్ చెక్-ఇన్ నిర్ధారించబడింది (స్వయంగా నివేదించబడింది)',
    primary_missing: 'ఫోన్ నంబర్‌తో ఒకే ప్రాథమిక సంప్రదింపు వ్యక్తి లేరు',
    backup_missing: 'వేరే ఫోన్ నంబర్‌తో ప్రత్యామ్నాయ సంప్రదింపు వ్యక్తి లేరు',
    backup_recorded: 'వేరే ప్రత్యామ్నాయ సంప్రదింపు వ్యక్తి నమోదైంది',
    place_missing: 'ప్రాథమిక కలిసే ప్రదేశం లేదు',
    alternate_missing: 'ప్రత్యామ్నాయ కలిసే ప్రదేశం లేదు',
    alternate_repeated: 'ప్రత్యామ్నాయ ప్రదేశం ప్రాథమిక ప్రదేశానికి సమానం',
    alternate_recorded: 'వేరే ప్రత్యామ్నాయ ప్రదేశం నమోదైంది',
  },
};

const ORDER_PRESETS: Array<{ id: string; label: string; order: ScenarioKey[] }> = [
  { id: 'standard', label: 'Standard (Network → Contact → Place)', order: ['network', 'contact', 'place'] },
  { id: 'shelter-first', label: 'Blocked route first (Place → Contact → Network)', order: ['place', 'contact', 'network'] },
  { id: 'contact-first', label: 'Unreachable phone first (Contact → Network → Place)', order: ['contact', 'network', 'place'] },
];

interface FamilyPracticeProps {
  plan: Plan;
  accountId: string;
  lang: Lang;
  initialRecall?: boolean;
  onExit: () => void;
  onOpenContactEditor: () => void;
  onOpenPlaceEditor: () => void;
}

export function FamilyPractice({
  plan,
  accountId,
  lang,
  initialRecall = false,
  onExit,
  onOpenContactEditor,
  onOpenPlaceEditor,
}: FamilyPracticeProps) {
  const ui = UI_STRINGS[lang];
  const scenarioLabels = SCENARIO_LABELS[lang];
  const codeText = CODE_TEXT[lang];

  const [selected, setSelected] = useState<Record<ScenarioKey, boolean>>({
    network: true,
    contact: true,
    place: true,
  });
  const [presetId, setPresetId] = useState<string>('standard');
  const [offlineAgreed, setOfflineAgreed] = useState<boolean>(false);
  const [undoStack, setUndoStack] = useState<boolean[]>([]);
  const [explicitChangeMade, setExplicitChangeMade] = useState<boolean>(false);

  const [baseline, setBaseline] = useState<{
    result: DrillResult;
    context: PracticeContextKey;
  } | null>(null);
  const [latest, setLatest] = useState<{
    result: DrillResult;
    context: PracticeContextKey;
  } | null>(null);

  // Branching scene state
  const [sceneIndex, setSceneIndex] = useState<number>(0);
  const [sceneChoices, setSceneChoices] = useState<Partial<Record<ScenarioKey, SceneChoice>>>({});

  // Session-only achievement badges (no carry-over to next login)
  const [badgeFirstRehearsal, setBadgeFirstRehearsal] = useState(false);
  const [badgeReviewedGap, setBadgeReviewedGap] = useState(false);
  const [badgePractisedRecall, setBadgePractisedRecall] = useState(false);

  // Recall mode state (strictly in-memory, never logged or sent to AI)
  const [recallActive, setRecallActive] = useState(initialRecall);
  const [recallIdx, setRecallIdx] = useState(0);
  const [recallTyped, setRecallTyped] = useState('');
  const [recallRevealed, setRecallRevealed] = useState(false);
  const [recallMatches, setRecallMatches] = useState<Record<string, boolean>>({});
  const [recallCompleted, setRecallCompleted] = useState(false);

  useEffect(() => {
    setRecallActive(initialRecall);
  }, [initialRecall]);

  // Optional server history / coach behind flags
  const [historyItems, setHistoryItems] = useState<DrillRunResponse[]>([]);
  const [historyStatus, setHistoryStatus] = useState<string | null>(null);
  const [coachResult, setCoachResult] = useState<DrillCoachResponse | null>(null);
  const [historyBusy, setHistoryBusy] = useState(false);

  // Reset all in-memory practice state on account/plan/hazard/household change
  useEffect(() => {
    setBaseline(null);
    setLatest(null);
    setSceneChoices({});
    setSceneIndex(0);
    setOfflineAgreed(false);
    setUndoStack([]);
    setExplicitChangeMade(false);
    setRecallActive(false);
    setRecallIdx(0);
    setRecallTyped('');
    setRecallRevealed(false);
    setRecallMatches({});
    setRecallCompleted(false);
    setBadgeFirstRehearsal(false);
    setBadgeReviewedGap(false);
    setBadgePractisedRecall(false);
    setHistoryItems([]);
    setCoachResult(null);
  }, [accountId, plan.id]);

  // If hazard or household changes, reset run comparisons so stale runs are never compared
  useEffect(() => {
    setBaseline(null);
    setLatest(null);
    setSceneChoices({});
    setSceneIndex(0);
  }, [plan.input.hazard, plan.input.household]);

  // Detect plan version increment after user deliberately edits contact/place
  const [initialPlanVersion] = useState(plan.version);
  useEffect(() => {
    if (plan.version !== initialPlanVersion) {
      setExplicitChangeMade(true);
    }
  }, [plan.version, initialPlanVersion]);

  const supplyStats = useMemo(() => {
    const supplies = plan.checklist.filter((item) => item.category === 'supply');
    const done = supplies.filter((item) => item.done).length;
    return { done, total: supplies.length };
  }, [plan.checklist]);

  const orderedSelected = useMemo(() => {
    const preset = ORDER_PRESETS.find((p) => p.id === presetId) ?? ORDER_PRESETS[0];
    return preset.order.filter((key) => selected[key]);
  }, [presetId, selected]);

  const canonicalSelected = useMemo(
    () => CANONICAL_SCENARIOS.filter((k) => selected[k]),
    [selected]
  );

  const recallPrompts = useMemo(() => buildRecallPrompts(plan.input), [plan.input]);

  function currentContext(): PracticeContextKey {
    return {
      accountId,
      planId: plan.id,
      hazard: plan.input.hazard,
      household: normalizeHouseholdCount(plan.input.household),
      scenarios: [...canonicalSelected],
    };
  }

  function handleRunDrill() {
    if (canonicalSelected.length === 0) return;
    const result = runDrill(plan.input, canonicalSelected, offlineAgreed);
    const context = currentContext();

    if (!baseline || !canCompareRuns(baseline.context, context)) {
      setBaseline({ result, context });
      setLatest(null);
      setSceneIndex(0);
      setSceneChoices({});
    } else {
      setLatest({ result, context });
      if (explicitChangeMade) {
        setBadgeReviewedGap(true);
      }
    }
    setBadgeFirstRehearsal(true);
  }

  function handleToggleOfflineAgreed(next: boolean) {
    setUndoStack((prev) => [...prev, offlineAgreed]);
    setOfflineAgreed(next);
    setExplicitChangeMade(true);
  }

  function handleUndoOffline() {
    setUndoStack((prev) => {
      if (prev.length === 0) return prev;
      const last = prev[prev.length - 1];
      setOfflineAgreed(last);
      return prev.slice(0, -1);
    });
  }

  function handleSceneChoice(key: ScenarioKey, choice: SceneChoice) {
    setSceneChoices((prev) => ({ ...prev, [key]: choice }));
  }

  function handleRestart() {
    setBaseline(null);
    setLatest(null);
    setSceneChoices({});
    setSceneIndex(0);
    setOfflineAgreed(false);
    setUndoStack([]);
    setExplicitChangeMade(false);
    setRecallActive(false);
    setRecallIdx(0);
    setRecallTyped('');
    setRecallRevealed(false);
    setRecallMatches({});
    setRecallCompleted(false);
    setBadgeFirstRehearsal(false);
    setBadgeReviewedGap(false);
    setBadgePractisedRecall(false);
    setCoachResult(null);
    setHistoryStatus(null);
  }

  function handleStartRecall() {
    setRecallActive(true);
    setRecallIdx(0);
    setRecallTyped('');
    setRecallRevealed(false);
    setRecallMatches({});
    setRecallCompleted(false);
  }

  function handleRecordRecall(matched: boolean) {
    const prompt = recallPrompts[recallIdx];
    if (!prompt) return;
    const updated = { ...recallMatches, [prompt.id]: matched };
    setRecallMatches(updated);
    setRecallTyped('');
    setRecallRevealed(false);
    if (recallIdx + 1 >= recallPrompts.length) {
      setRecallCompleted(true);
      if (recallPrompts.length > 0) {
        setBadgePractisedRecall(true);
      }
    } else {
      setRecallIdx((i) => i + 1);
    }
  }

  async function handleSaveHistory() {
    if (!FLAG_DRILL_HISTORY || canonicalSelected.length === 0) return;
    setHistoryBusy(true);
    setHistoryStatus(null);
    try {
      const saved = await api.saveDrillRun(plan.id, {
        version: plan.version,
        scenarios: canonicalSelected,
        offlineAgreed,
      });
      setHistoryItems((prev) => [saved, ...prev].slice(0, 5));
      setHistoryStatus('Practice run saved to server history.');
    } catch (err) {
      setHistoryStatus(`Not saved: ${describeApiError(err)}`);
    } finally {
      setHistoryBusy(false);
    }
  }

  async function handleLoadCoach(drillId: string) {
    if (!FLAG_DRILL_COACH) return;
    setHistoryBusy(true);
    setHistoryStatus(null);
    try {
      const coach = await api.getDrillCoach(plan.id, drillId, lang);
      setCoachResult(coach);
    } catch (err) {
      setHistoryStatus(`Coach unavailable: ${describeApiError(err)}`);
    } finally {
      setHistoryBusy(false);
    }
  }

  const activeSceneKey = orderedSelected[sceneIndex];
  const activeRun = latest ?? baseline;
  const activeCheck = activeRun?.result.checks.find((c) => c.key === activeSceneKey);
  const canShowComparison =
    baseline !== null &&
    latest !== null &&
    canCompareRuns(baseline.context, latest.context);
  const comparisonRows = canShowComparison
    ? compareDrillResults(baseline.result, latest.result)
    : [];

  const recallPrompt = recallPrompts[recallIdx];
  const recallAutoMatch = recallPrompt
    ? checkRecallAnswer(recallTyped, recallPrompt.expectedNormalized)
    : false;
  const recallMatchCount = Object.values(recallMatches).filter(Boolean).length;

  return (
    <section
      className="card card-practice"
      aria-labelledby="practice-heading"
      data-testid="family-practice-panel"
    >
      <div className="card-header">
        <div>
          <span className="badge badge-practice">
            <ShieldAlert size={14} aria-hidden="true" />
            {ui.practiceBadge}
          </span>
          <h2 id="practice-heading" className="card-title" style={{ marginTop: '0.45rem' }}>
            <Users size={20} aria-hidden="true" />
            {ui.practiceWithFamily} — {HAZARD_LABELS[lang][plan.input.hazard]}
          </h2>
          <p className="muted small" style={{ margin: '0.25rem 0 0' }}>
            Branching table-top rehearsal over your household plan. Fictional events only.
            Practice choices never overwrite saved facts or send answers to an AI model.
          </p>
        </div>
        <div className="btn-row">
          <button
            type="button"
            className="btn btn-sm"
            onClick={handleRestart}
          >
            <RotateCcw size={15} aria-hidden="true" />
            Restart
          </button>
          <button type="button" className="btn btn-sm" onClick={onExit}>
            <LogOut size={15} aria-hidden="true" />
            {ui.exitPractice}
          </button>
        </div>
      </div>

      {!TRANSLATION_STATUS[lang].reviewed && (
        <div className="notice notice-warn small" role="note">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{TRANSLATION_STATUS[lang].label}</span>
        </div>
      )}

      <div className="notice small" role="note">
        <EyeOff size={16} aria-hidden="true" />
        <span>{ui.screenShareWarning}</span>
      </div>

      {/* Distinct supply checklist count vs unanswered practice questions */}
      <div className="stat-row">
        <div className="stat-box">
          <span className="stat-label">Supply checklist items</span>
          <span className="stat-value">
            {supplyStats.done}/{supplyStats.total}
          </span>
        </div>
        <div className="stat-box">
          <span className="stat-label">Unanswered planning questions</span>
          <span className="stat-value" data-testid="drill-gap-count">
            {activeRun ? `${activeRun.result.gaps}/${activeRun.result.total}` : '—'}
          </span>
        </div>
        <div className="stat-box">
          <span className="stat-label">Plan version</span>
          <span className="stat-value">v{plan.version}</span>
        </div>
      </div>
      <p className="muted small" style={{ marginTop: 0 }}>
        Supply completion is tracked separately from planning checks. Neither value estimates
        actual safety.
      </p>

      {/* Scenario toggles and order preset */}
      <div className="card" style={{ marginBottom: '0.85rem' }}>
        <h3 className="card-title" style={{ fontSize: '1rem', marginBottom: '0.5rem' }}>
          1. Choose disruptions and order
        </h3>
        <div className="field-grid" style={{ marginBottom: '0.75rem' }}>
          {CANONICAL_SCENARIOS.map((key) => (
            <label key={key} className="checkbox-row">
              <input
                type="checkbox"
                checked={selected[key]}
                onChange={(e) =>
                  setSelected((prev) => ({ ...prev, [key]: e.target.checked }))
                }
              />
              <span>
                <strong>{scenarioLabels[key].title}</strong>
                <br />
                <span className="muted small">{scenarioLabels[key].assumption}</span>
              </span>
            </label>
          ))}
        </div>

        <div className="field-grid" style={{ alignItems: 'end' }}>
          <div className="field">
            <label htmlFor="drill-order-preset">Scene order preset</label>
            <select
              id="drill-order-preset"
              value={presetId}
              onChange={(e) => {
                setPresetId(e.target.value);
                setSceneIndex(0);
              }}
            >
              {ORDER_PRESETS.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-practice"
              disabled={canonicalSelected.length === 0}
              onClick={handleRunDrill}
            >
              <Play size={16} aria-hidden="true" />
              {baseline ? 'Replay drill' : ui.runDrill}
            </button>
            <button
              type="button"
              className="btn"
              disabled={recallPrompts.length === 0}
              onClick={handleStartRecall}
            >
              <Brain size={16} aria-hidden="true" />
              {ui.recallMode}
            </button>
          </div>
        </div>

        {canonicalSelected.length === 0 && (
          <p className="muted small" role="alert" style={{ marginBottom: 0 }}>
            Select at least one disruption to run the drill.
          </p>
        )}
      </div>

      {/* Recall mode hides source fields visually and from the accessibility tree */}
      {recallActive && (
        <div
          className="card"
          style={{ borderColor: '#3730a3' }}
          data-testid="recall-panel"
        >
          <div className="card-header">
            <h3 className="card-title" style={{ fontSize: '1.05rem' }}>
              <Brain size={18} aria-hidden="true" />
              {ui.recallMode}
            </h3>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setRecallActive(false)}
            >
              Close recall
            </button>
          </div>
          <p className="muted small">
            Source plan fields are hidden while recall is active. Phone numbers are never
            asked. Answers stay in memory only and are never saved or sent to AI.
          </p>

          {recallPrompts.length === 0 ? (
            <p>
              No non-blank primary contact, distinct alternate place, or check-in time is
              recorded yet. Update your plan first.
            </p>
          ) : recallCompleted ? (
            <div className="notice notice-success" role="status">
              <CheckCircle2 size={18} aria-hidden="true" />
              <div>
                <strong>
                  Answers matched: {recallMatchCount}/{recallPrompts.length}
                </strong>{' '}
                — this counts matched labels only, not knowledge of emergency safety.
              </div>
            </div>
          ) : recallPrompt ? (
            <div>
              <p className="small muted">
                Question {recallIdx + 1} of {recallPrompts.length}
              </p>
              <div className="field" style={{ maxWidth: '460px' }}>
                <label htmlFor="recall-answer-input">
                  {recallPrompt.id === 'primary_contact' &&
                    'Who is your recorded primary contact (name only)?'}
                  {recallPrompt.id === 'alternate_place' &&
                    'What alternate meeting point is recorded?'}
                  {recallPrompt.id === 'check_in' &&
                    'When is the household scheduled to check in?'}
                </label>
                <input
                  id="recall-answer-input"
                  type="text"
                  value={recallTyped}
                  onChange={(e) => setRecallTyped(e.target.value)}
                  autoComplete="off"
                />
              </div>

              <div className="btn-row" style={{ marginTop: '0.7rem' }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => setRecallRevealed(true)}
                >
                  <Eye size={15} aria-hidden="true" />
                  Reveal recorded answer
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => handleRecordRecall(false)}
                >
                  Skip / next
                </button>
              </div>

              {recallRevealed && (
                <div className="notice" style={{ marginTop: '0.75rem' }}>
                  <div>
                    <p style={{ margin: '0 0 0.35rem' }}>
                      <strong>Recorded label:</strong> {recallPrompt.expectedDisplay}
                    </p>
                    <p className="small muted" style={{ margin: '0 0 0.5rem' }}>
                      Normalized comparison:{' '}
                      {recallTyped.trim()
                        ? recallAutoMatch
                          ? 'Exact normalized match'
                          : 'Different wording — reconcile manually'
                        : 'Revealed without typing'}
                    </p>
                    <div className="btn-row">
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => handleRecordRecall(true)}
                      >
                        Count as match
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => handleRecordRecall(false)}
                      >
                        Did not match
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>
      )}

      {/* Branching walkthrough (hidden visually & from a11y tree during recall mode) */}
      {activeRun && !recallActive && (
        <div
          className="card"
          aria-hidden={recallActive ? 'true' : undefined}
        >
          <div className="card-header">
            <h3 className="card-title" style={{ fontSize: '1.05rem' }}>
              2. Branching scene walkthrough
            </h3>
            <span className="badge badge-muted">
              Scene {Math.min(sceneIndex + 1, orderedSelected.length)} of{' '}
              {orderedSelected.length}
            </span>
          </div>

          {activeSceneKey && activeCheck && (
            <div>
              <div className="notice notice-practice">
                <ShieldAlert size={18} aria-hidden="true" />
                <div>
                  <strong>{scenarioLabels[activeSceneKey].title}</strong>
                  <div>{scenarioLabels[activeSceneKey].event}</div>
                </div>
              </div>

              <p style={{ fontWeight: 600, marginBottom: '0.35rem' }}>
                {scenarioLabels[activeSceneKey].question}
              </p>
              <p className="muted small" style={{ marginTop: 0 }}>
                Current check: <strong>{codeText[activeCheck.code]}</strong>{' '}
                {activeCheck.recorded ? (
                  <span className="badge badge-success">Recorded</span>
                ) : (
                  <span className="badge badge-warn">Gap</span>
                )}
              </p>

              <div className="btn-row" style={{ marginBottom: '0.75rem' }}>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => handleSceneChoice(activeSceneKey, 'review')}
                >
                  <CheckCircle2 size={15} aria-hidden="true" />
                  {ui.reviewAgreed}
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => handleSceneChoice(activeSceneKey, 'not_agreed')}
                >
                  <AlertTriangle size={15} aria-hidden="true" />
                  {ui.notAgreedYet}
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => handleSceneChoice(activeSceneKey, 'skip')}
                >
                  <SkipForward size={15} aria-hidden="true" />
                  {ui.skip}
                </button>
              </div>

              {sceneChoices[activeSceneKey] === 'skip' && (
                <div className="notice notice-warn small">
                  Explicitly skipped — no success awarded and no saved plan fact changed.
                </div>
              )}

              {/* Gap remediation or extra disruption when recorded */}
              {(!activeCheck.recorded ||
                sceneChoices[activeSceneKey] === 'not_agreed') && (
                <div className="notice" style={{ flexDirection: 'column', alignItems: 'flex-start' }}>
                  {activeSceneKey === 'network' && (
                    <>
                      <span>
                        <strong>Offline household check-in agreement:</strong> Discuss how
                        members will share status without SMS/mobile data. We never store
                        your private method or treat <code>channel=other</code> as proof.
                      </span>
                      <div className="btn-row">
                        <label className="checkbox-row" style={{ padding: '0.35rem 0.6rem' }}>
                          <input
                            type="checkbox"
                            checked={offlineAgreed}
                            onChange={(e) => handleToggleOfflineAgreed(e.target.checked)}
                          />
                          <span>
                            We discussed an offline fallback ({ui.selfReported})
                          </span>
                        </label>
                        {undoStack.length > 0 && (
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={handleUndoOffline}
                          >
                            <Undo2 size={14} aria-hidden="true" />
                            Undo local choice
                          </button>
                        )}
                      </div>
                    </>
                  )}
                  {activeSceneKey === 'contact' && (
                    <>
                      <span>
                        Missing a single named primary contact or distinct backup contact
                        with a different phone number.
                      </span>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={onOpenContactEditor}
                      >
                        Open contact editor
                        <ArrowRight size={14} aria-hidden="true" />
                      </button>
                    </>
                  )}
                  {activeSceneKey === 'place' && (
                    <>
                      <span>
                        Missing a primary meeting point or a distinct alternate meeting
                        point. Location labels remain private.
                      </span>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={onOpenPlaceEditor}
                      >
                        Open meeting point editor
                        <ArrowRight size={14} aria-hidden="true" />
                      </button>
                    </>
                  )}
                </div>
              )}

              {activeCheck.recorded && sceneChoices[activeSceneKey] === 'review' && (
                <div className="notice notice-success small">
                  <div>
                    <strong>Recorded assumption checked.</strong> Extra disruption prompt:
                    What if a second route or power backup also fails? Try the{' '}
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={handleStartRecall}
                      style={{ marginLeft: '0.25rem' }}
                    >
                      {ui.recallMode}
                    </button>
                  </div>
                </div>
              )}

              <div className="btn-row" style={{ marginTop: '0.65rem' }}>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={sceneIndex === 0}
                  onClick={() => setSceneIndex((i) => Math.max(0, i - 1))}
                >
                  Previous scene
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={sceneIndex + 1 >= orderedSelected.length}
                  onClick={() =>
                    setSceneIndex((i) => Math.min(orderedSelected.length - 1, i + 1))
                  }
                >
                  Next scene
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Baseline vs Replay side-by-side comparison */}
      {baseline && !recallActive && (
        <div className="card">
          <h3 className="card-title" style={{ fontSize: '1.05rem', marginBottom: '0.5rem' }}>
            3. Baseline and replay comparison
          </h3>
          {!canShowComparison ? (
            <p className="muted small">
              Baseline recorded: <strong>{baseline.result.gaps}</strong> gap(s) out of{' '}
              {baseline.result.total}. Update a contact/place or confirm offline agreement,
              then click <strong>Replay drill</strong> with the same disruptions.
            </p>
          ) : (
            <div className="split-grid">
              <div className="card" style={{ marginBottom: 0 }}>
                <h4 style={{ margin: '0 0 0.4rem' }}>
                  Baseline ({baseline.result.gaps}/{baseline.result.total} gaps)
                </h4>
                <ul className="list-clean small">
                  {baseline.result.checks.map((c) => (
                    <li key={c.key} className="list-item">
                      <span>
                        <strong>{scenarioLabels[c.key].title}:</strong> {codeText[c.code]}
                      </span>
                      <span className={`badge ${c.recorded ? 'badge-success' : 'badge-warn'}`}>
                        {c.recorded ? 'Recorded' : 'Gap'}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="card" style={{ marginBottom: 0 }}>
                <h4 style={{ margin: '0 0 0.4rem' }}>
                  Replay ({latest.result.gaps}/{latest.result.total} gaps)
                </h4>
                <ul className="list-clean small">
                  {comparisonRows.map((row) => (
                    <li key={row.key} className="list-item">
                      <span>
                        <strong>{scenarioLabels[row.key].title}:</strong>{' '}
                        {codeText[row.replayCode]}
                        {row.resolved && (
                          <>
                            {' '}
                            <span className="badge badge-success">Updated in session</span>
                          </>
                        )}
                      </span>
                      <span
                        className={`badge ${
                          row.resolved ||
                          latest.result.checks.find((c) => c.key === row.key)?.recorded
                            ? 'badge-success'
                            : 'badge-warn'
                        }`}
                      >
                        {latest.result.checks.find((c) => c.key === row.key)?.recorded
                          ? 'Recorded'
                          : 'Remaining gap'}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Three session-only achievement badges */}
      <div className="card" style={{ marginBottom: FLAG_DRILL_HISTORY ? '0.85rem' : 0 }}>
        <h3 className="card-title" style={{ fontSize: '1rem' }}>
          <Award size={18} aria-hidden="true" />
          Session-only practice badges
        </h3>
        <p className="muted small" style={{ margin: '0.2rem 0 0.5rem' }}>
          Cleared on restart or logout. No scores, leaderboards, or speed rewards.
        </p>
        <div className="badge-grid">
          <div className={`achievement-card ${badgeFirstRehearsal ? 'earned' : ''}`}>
            <Award size={18} aria-hidden="true" />
            <div>
              <strong>First rehearsal</strong>
              <div className="small muted">
                {badgeFirstRehearsal ? 'Earned this session' : 'Finish a drill run'}
              </div>
            </div>
          </div>
          <div className={`achievement-card ${badgeReviewedGap ? 'earned' : ''}`}>
            <CheckCircle2 size={18} aria-hidden="true" />
            <div>
              <strong>Reviewed a gap</strong>
              <div className="small muted">
                {badgeReviewedGap
                  ? 'Earned this session'
                  : 'Replay after an explicit change'}
              </div>
            </div>
          </div>
          <div className={`achievement-card ${badgePractisedRecall ? 'earned' : ''}`}>
            <Brain size={18} aria-hidden="true" />
            <div>
              <strong>Practised recall</strong>
              <div className="small muted">
                {badgePractisedRecall
                  ? 'Earned this session'
                  : 'Complete a nonempty recall round'}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Optional history & coach clients behind disabled-by-default flags */}
      {(FLAG_DRILL_HISTORY || FLAG_DRILL_COACH) && (
        <div className="card" style={{ marginBottom: 0 }}>
          <h3 className="card-title" style={{ fontSize: '1rem' }}>
            <History size={18} aria-hidden="true" />
            Optional saved practice history
          </h3>
          <div className="btn-row" style={{ marginTop: '0.5rem' }}>
            {FLAG_DRILL_HISTORY && (
              <button
                type="button"
                className="btn btn-sm"
                disabled={historyBusy || canonicalSelected.length === 0}
                onClick={handleSaveHistory}
              >
                Save practice result
              </button>
            )}
          </div>
          {historyStatus && (
            <p className="small muted" role="status">
              {historyStatus}
            </p>
          )}
          {historyItems.length > 0 && (
            <ul className="list-clean small" style={{ marginTop: '0.5rem' }}>
              {historyItems.map((item) => (
                <li key={item.id} className="list-item">
                  <span>
                    {item.createdAt} — {item.gaps}/{item.total} gaps (v{item.planVersion})
                  </span>
                  {FLAG_DRILL_COACH && (
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={historyBusy}
                      onClick={() => handleLoadCoach(item.id)}
                    >
                      Ask coach questions
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
          {coachResult && (
            <div className="notice small" style={{ marginTop: '0.5rem' }}>
              <div>
                <strong>Follow-up questions ({coachResult.mode}, {coachResult.contentLang}):</strong>
                <ul>
                  {coachResult.questions.map((q) => (
                    <li key={q.key}>{q.text}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
