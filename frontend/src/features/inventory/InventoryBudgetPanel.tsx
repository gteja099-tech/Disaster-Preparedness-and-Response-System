import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calculator,
  CalendarClock,
  CheckCircle2,
  Package,
  RefreshCw,
  Save,
  Trash2,
} from 'lucide-react';
import { api, ApiError, describeApiError } from '../../api/client';
import { UI_STRINGS } from '../../i18n/messages';
import type {
  BudgetReason,
  BudgetResponse,
  InventoryItem,
  Lang,
  Plan,
} from '../../types/api';
import {
  classifyExpiry,
  formatPaiseInput,
  formatPaiseToInr,
  getTodayKolkata,
  isValidIsoDate,
  MAX_BUDGET_PAISE,
  parseInrToPaise,
  type ExpiryBucket,
} from './moneyAndDates';

interface RowDraft {
  ownedUnits: string;
  neededUnits: string;
  unitPriceInr: string;
  priority: 1 | 2 | 3;
  expiryDate: string;
}

const REASON_LABELS: Record<BudgetReason, { label: string; className: string }> = {
  covered: { label: 'Covered', className: 'badge-success' },
  funded: { label: 'Funded', className: 'badge-success' },
  partial: { label: 'Partial', className: 'badge-warn' },
  missing_price: { label: 'Missing price', className: 'badge-muted' },
  over_budget: { label: 'Over budget', className: 'badge-danger' },
};

const BUCKET_META: Record<ExpiryBucket, { title: string; className: string }> = {
  past: { title: 'Past date (overdue)', className: 'badge-danger' },
  today: { title: 'Today (Asia/Kolkata)', className: 'badge-warn' },
  next30: { title: 'Next 30 days', className: 'badge-warn' },
  later: { title: 'Later than 30 days', className: 'badge-muted' },
  missing: { title: 'Missing expiry date', className: 'badge-muted' },
};

function itemToDraft(item?: InventoryItem): RowDraft {
  if (!item) {
    return {
      ownedUnits: '0',
      neededUnits: '1',
      unitPriceInr: '',
      priority: 2,
      expiryDate: '',
    };
  }
  return {
    ownedUnits: String(item.ownedUnits),
    neededUnits: String(item.neededUnits),
    unitPriceInr: formatPaiseInput(item.unitPricePaise),
    priority: item.priority,
    expiryDate: item.expiryDate ?? '',
  };
}

interface InventoryBudgetPanelProps {
  plan: Plan;
  lang: Lang;
  demoMode: boolean;
  section?: 'all' | 'supplies' | 'budget' | 'expiry';
}

export function InventoryBudgetPanel({
  plan,
  lang,
  demoMode,
  section = 'all',
}: InventoryBudgetPanelProps) {
  const ui = UI_STRINGS[lang];
  const supplies = useMemo(
    () => plan.checklist.filter((item) => item.category === 'supply'),
    [plan.checklist]
  );

  const [itemsById, setItemsById] = useState<Record<string, InventoryItem>>({});
  const [drafts, setDrafts] = useState<Record<string, RowDraft>>({});
  const [rowErrors, setRowErrors] = useState<Record<string, string>>({});
  const [rowStatus, setRowStatus] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [globalError, setGlobalError] = useState<string | null>(null);

  const [budgetInr, setBudgetInr] = useState('350');
  const [budgetError, setBudgetError] = useState<string | null>(null);
  const [budgetBusy, setBudgetBusy] = useState(false);
  const [budgetResult, setBudgetResult] = useState<BudgetResponse | null>(null);

  async function loadInventory(preserveDraftIds: string[] = []) {
    if (demoMode) {
      setGlobalError(
        'Supply saving is unavailable in sample preview mode. Sign in with a real account to save your supplies and calculate your budget.'
      );
      return;
    }
    setLoading(true);
    setGlobalError(null);
    try {
      const res = await api.getInventory(plan.id);
      const map: Record<string, InventoryItem> = {};
      for (const it of res.items) map[it.itemId] = it;
      setItemsById(map);
      setDrafts((prev) => {
        const next: Record<string, RowDraft> = {};
        for (const sup of supplies) {
          if (preserveDraftIds.includes(sup.id) && prev[sup.id]) {
            next[sup.id] = prev[sup.id];
          } else {
            next[sup.id] = itemToDraft(map[sup.id]);
          }
        }
        return next;
      });
    } catch (err) {
      setGlobalError(describeApiError(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setItemsById({});
    setDrafts(() => {
      const initial: Record<string, RowDraft> = {};
      for (const s of supplies) initial[s.id] = itemToDraft();
      return initial;
    });
    setRowErrors({});
    setRowStatus({});
    setBudgetResult(null);
    if (!demoMode) {
      void loadInventory();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [plan.id, demoMode]);

  function updateDraft(itemId: string, patch: Partial<RowDraft>) {
    setDrafts((prev) => ({
      ...prev,
      [itemId]: { ...(prev[itemId] ?? itemToDraft()), ...patch },
    }));
    setRowErrors((prev) => {
      const next = { ...prev };
      delete next[itemId];
      return next;
    });
    setRowStatus((prev) => {
      const next = { ...prev };
      delete next[itemId];
      return next;
    });
  }

  async function handleSaveRow(itemId: string) {
    const draft = drafts[itemId] ?? itemToDraft();
    const owned = Number(draft.ownedUnits.trim());
    const needed = Number(draft.neededUnits.trim());

    if (!Number.isInteger(owned) || owned < 0 || owned > 999) {
      setRowErrors((p) => ({ ...p, [itemId]: 'Owned units must be an integer 0–999.' }));
      return;
    }
    if (!Number.isInteger(needed) || needed < 0 || needed > 999) {
      setRowErrors((p) => ({ ...p, [itemId]: 'Needed units must be an integer 0–999.' }));
      return;
    }

    const parsedPrice = parseInrToPaise(draft.unitPriceInr, { allowBlank: true });
    if (!parsedPrice.ok) {
      setRowErrors((p) => ({ ...p, [itemId]: parsedPrice.error }));
      return;
    }

    let expiryDate: string | null = null;
    if (draft.expiryDate.trim() !== '') {
      if (!isValidIsoDate(draft.expiryDate.trim())) {
        setRowErrors((p) => ({ ...p, [itemId]: 'Use a valid YYYY-MM-DD date.' }));
        return;
      }
      if (owned === 0) {
        setRowErrors((p) => ({
          ...p,
          [itemId]: 'Expiry date must be blank when owned units is 0.',
        }));
        return;
      }
      expiryDate = draft.expiryDate.trim();
    }

    if (demoMode) {
      setRowErrors((p) => ({
        ...p,
        [itemId]: 'Sample preview does not save changes. Sign in with a real account to update your supplies.',
      }));
      return;
    }

    setSavingId(itemId);
    setGlobalError(null);
    const current = itemsById[itemId];
    const nextVersion = current ? current.version : 0;

    try {
      const saved = await api.putInventoryItem(plan.id, itemId, {
        version: nextVersion,
        ownedUnits: owned,
        neededUnits: needed,
        unitPricePaise: parsedPrice.paise,
        priority: draft.priority,
        expiryDate,
      });
      setItemsById((prev) => ({ ...prev, [itemId]: saved }));
      setDrafts((prev) => ({ ...prev, [itemId]: itemToDraft(saved) }));
      setRowStatus((prev) => ({ ...prev, [itemId]: `Saved (v${saved.version})` }));
      setBudgetResult(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setRowErrors((p) => ({
          ...p,
          [itemId]: 'This supply list was updated elsewhere. We reloaded the latest values — please review your draft and save again.',
        }));
        await loadInventory([itemId]);
      } else {
        setRowErrors((p) => ({ ...p, [itemId]: describeApiError(err) }));
      }
    } finally {
      setSavingId(null);
    }
  }

  async function handleDeleteRow(itemId: string) {
    const existing = itemsById[itemId];
    if (!existing || demoMode) return;
    setSavingId(itemId);
    try {
      await api.deleteInventoryItem(plan.id, itemId, existing.version);
      setItemsById((prev) => {
        const next = { ...prev };
        delete next[itemId];
        return next;
      });
      setDrafts((prev) => ({ ...prev, [itemId]: itemToDraft() }));
      setRowStatus((prev) => ({ ...prev, [itemId]: 'Cleared inventory entry' }));
      setBudgetResult(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        await loadInventory();
      }
      setRowErrors((p) => ({ ...p, [itemId]: describeApiError(err) }));
    } finally {
      setSavingId(null);
    }
  }

  async function handleCalculateBudget(e: React.FormEvent) {
    e.preventDefault();
    setBudgetError(null);
    const parsed = parseInrToPaise(budgetInr, {
      allowBlank: false,
      maxPaise: MAX_BUDGET_PAISE,
    });
    if (!parsed.ok || parsed.paise === null) {
      setBudgetError(parsed.ok ? 'Enter a valid budget.' : parsed.error);
      return;
    }
    if (demoMode) {
      setBudgetError(
        'Budget calculation requires a signed-in account connected to live saving.'
      );
      return;
    }

    setBudgetBusy(true);
    try {
      const res = await api.calculateBudget(plan.id, parsed.paise);
      setBudgetResult(res);
    } catch (err) {
      setBudgetError(describeApiError(err));
    } finally {
      setBudgetBusy(false);
    }
  }

  const todayKolkata = getTodayKolkata();
  const expiryGroups = useMemo(() => {
    const buckets: Record<ExpiryBucket, Array<{ label: string; itemId: string; date: string | null }>> = {
      past: [],
      today: [],
      next30: [],
      later: [],
      missing: [],
    };
    for (const sup of supplies) {
      const inv = itemsById[sup.id];
      const date = inv?.expiryDate ?? null;
      const bucket = classifyExpiry(date, todayKolkata);
      buckets[bucket].push({ label: sup.label, itemId: sup.id, date });
    }
    return buckets;
  }, [supplies, itemsById, todayKolkata]);

  const supplyLabel = (id: string) => supplies.find((s) => s.id === id)?.label || id;

  return (
    <div data-testid="inventory-panel">
      {(section === 'all' || section === 'supplies') && (
      <section className="card" aria-labelledby="inventory-heading">
        <div className="card-header">
          <div>
            <h2 id="inventory-heading" className="card-title">
              <Package size={20} aria-hidden="true" />
              {ui.inventoryTitle}
            </h2>
          <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
              Enter how many units you have, how many you need, your estimated price in INR
              (leave blank if unknown, or enter 0 if free), and the earliest expiry date.
              Nothing is checked off or purchased automatically.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-sm"
            disabled={loading || demoMode}
            onClick={() => loadInventory()}
          >
            <RefreshCw size={15} aria-hidden="true" />
            Refresh
          </button>
        </div>

        <div className="notice notice-warn small" role="note">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{ui.labelWarning}</span>
        </div>

        {globalError && (
          <div className="notice notice-warn small" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            <span>{globalError}</span>
          </div>
        )}

        <div className="inv-table-wrap">
          <table className="inv-table">
            <thead>
              <tr>
                <th>Supply item</th>
                <th>Owned</th>
                <th>Needed</th>
                <th>Unit price (₹)</th>
                <th>Priority</th>
                <th>Earliest expiry</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {supplies.map((sup) => {
                const draft = drafts[sup.id] ?? itemToDraft(itemsById[sup.id]);
                const existing = itemsById[sup.id];
                const isPriceBlank = draft.unitPriceInr.trim() === '';
                return (
                  <tr key={sup.id}>
                    <td data-label="Supply item">
                      <div>
                        <strong>{sup.label}</strong>
                        <div className="small muted">
                          {existing ? `Saved v${existing.version}` : 'Not configured'}
                        </div>
                        {rowErrors[sup.id] && (
                          <div className="small" style={{ color: 'var(--danger-text)' }} role="alert">
                            {rowErrors[sup.id]}
                          </div>
                        )}
                        {rowStatus[sup.id] && (
                          <div className="small" style={{ color: 'var(--success-text)' }} role="status">
                            <CheckCircle2 size={12} aria-hidden="true" /> {rowStatus[sup.id]}
                          </div>
                        )}
                      </div>
                    </td>
                    <td data-label="Owned">
                      <input
                        type="number"
                        min={0}
                        max={999}
                        step={1}
                        aria-label={`${sup.label} owned units`}
                        value={draft.ownedUnits}
                        onChange={(e) => updateDraft(sup.id, { ownedUnits: e.target.value })}
                      />
                    </td>
                    <td data-label="Needed">
                      <input
                        type="number"
                        min={0}
                        max={999}
                        step={1}
                        aria-label={`${sup.label} needed units`}
                        value={draft.neededUnits}
                        onChange={(e) => updateDraft(sup.id, { neededUnits: e.target.value })}
                      />
                    </td>
                    <td data-label="Unit price (₹)">
                      <div>
                        <input
                          type="text"
                          inputMode="decimal"
                          placeholder="Blank = unknown"
                          aria-label={`${sup.label} unit price in INR`}
                          value={draft.unitPriceInr}
                          onChange={(e) => updateDraft(sup.id, { unitPriceInr: e.target.value })}
                        />
                        <div className="small muted">
                          {isPriceBlank
                            ? 'Unknown'
                            : draft.unitPriceInr.trim() === '0'
                            ? 'Explicit ₹0'
                            : ''}
                        </div>
                      </div>
                    </td>
                    <td data-label="Priority">
                      <select
                        aria-label={`${sup.label} priority`}
                        style={{ minWidth: '116px' }}
                        value={draft.priority}
                        onChange={(e) =>
                          updateDraft(sup.id, {
                            priority: Number(e.target.value) as 1 | 2 | 3,
                          })
                        }
                      >
                        <option value={1}>1 (High)</option>
                        <option value={2}>2 (Medium)</option>
                        <option value={3}>3 (Low)</option>
                      </select>
                    </td>
                    <td data-label="Earliest expiry">
                      <input
                        type="date"
                        aria-label={`${sup.label} earliest expiry date`}
                        value={draft.expiryDate}
                        onChange={(e) => updateDraft(sup.id, { expiryDate: e.target.value })}
                      />
                    </td>
                    <td data-label="Actions">
                      <div className="btn-row">
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={savingId === sup.id}
                          onClick={() => handleSaveRow(sup.id)}
                        >
                          <Save size={14} aria-hidden="true" />
                          Save
                        </button>
                        {existing && (
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            disabled={savingId === sup.id}
                            aria-label={`Remove inventory settings for ${sup.label}`}
                            onClick={() => handleDeleteRow(sup.id)}
                          >
                            <Trash2 size={14} aria-hidden="true" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      )}

      {/* Budget Planner (server-calculated) */}
      {(section === 'all' || section === 'budget') && (
      <section className="card" aria-labelledby="budget-heading">
        <h2 id="budget-heading" className="card-title">
          <Calculator size={20} aria-hidden="true" />
          {ui.budgetTitle}
        </h2>
        <p className="muted small">
          Transparent priority calculation from your saved inventory prices. Never makes
          purchases or guarantees safety.
        </p>

        <form onSubmit={handleCalculateBudget} className="btn-row" style={{ alignItems: 'flex-end' }}>
          <div className="field" style={{ maxWidth: '240px' }}>
            <label htmlFor="budget-input">Available budget (INR)</label>
            <input
              id="budget-input"
              type="text"
              inputMode="decimal"
              value={budgetInr}
              onChange={(e) => setBudgetInr(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={budgetBusy}>
            <Calculator size={16} aria-hidden="true" />
            {budgetBusy ? 'Calculating…' : 'Calculate priority preview'}
          </button>
        </form>

        {budgetError && (
          <div className="notice notice-warn small" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            <span>{budgetError}</span>
          </div>
        )}

        {budgetResult && (
          <div style={{ marginTop: '0.85rem' }}>
            <div className="stat-row">
              <div className="stat-box">
                <span className="stat-label">Budget</span>
                <span className="stat-value">{formatPaiseToInr(budgetResult.budgetPaise)}</span>
              </div>
              <div className="stat-box">
                <span className="stat-label">Planned spend</span>
                <span className="stat-value">{formatPaiseToInr(budgetResult.spentPaise)}</span>
              </div>
              <div className="stat-box">
                <span className="stat-label">Remaining</span>
                <span className="stat-value">{formatPaiseToInr(budgetResult.remainingPaise)}</span>
              </div>
            </div>

            <ul className="list-clean small">
              {budgetResult.lines.map((line) => (
                <li key={line.itemId} className="list-item">
                  <span>
                    <strong>{supplyLabel(line.itemId)}</strong> — Shortfall: {line.shortfall},
                    Buy: {line.buyUnits}, Unfunded: {line.unfundedUnits}, Cost:{' '}
                    {formatPaiseToInr(line.costPaise)}
                  </span>
                  <span className={`badge ${REASON_LABELS[line.reason].className}`}>
                    {REASON_LABELS[line.reason].label}
                  </span>
                </li>
              ))}
            </ul>

            {budgetResult.unconfiguredItemIds.length > 0 && (
              <div className="notice notice-warn small">
                <AlertTriangle size={16} aria-hidden="true" />
                <span>
                  Unconfigured supplies (missing inventory row):{' '}
                  {budgetResult.unconfiguredItemIds.map(supplyLabel).join(', ')}
                </span>
              </div>
            )}
          </div>
        )}
      </section>
      )}

      {/* Expiry Tracker (always visible even if budget exhausted) */}
      {(section === 'all' || section === 'expiry') && (
      <section className="card" aria-labelledby="expiry-heading">
        <h2 id="expiry-heading" className="card-title">
          <CalendarClock size={20} aria-hidden="true" />
          {ui.expiryTitle}
        </h2>
        <p className="muted small">
          Grouped by earliest user-entered date using <strong>Asia/Kolkata</strong> calendar
          date ({todayKolkata}). Overdue and unpriced items stay visible even when budget is
          exhausted.
        </p>

        <div className="field-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
          {(['past', 'today', 'next30', 'later', 'missing'] as ExpiryBucket[]).map((bucket) => (
            <div key={bucket} className="card" style={{ marginBottom: 0 }}>
              <span className={`badge ${BUCKET_META[bucket].className}`}>
                {BUCKET_META[bucket].title} ({expiryGroups[bucket].length})
              </span>
              {expiryGroups[bucket].length === 0 ? (
                <p className="muted small" style={{ margin: '0.5rem 0 0' }}>
                  None
                </p>
              ) : (
                <ul className="list-clean small" style={{ marginTop: '0.5rem' }}>
                  {expiryGroups[bucket].map((entry) => (
                    <li key={entry.itemId}>
                      <strong>{entry.label}</strong>
                      {entry.date ? ` — ${entry.date}` : ''}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      </section>
      )}
    </div>
  );
}
