import { useRef, useState } from 'react';
import {
  AlertTriangle,
  ExternalLink,
  SearchCheck,
  ShieldCheck,
} from 'lucide-react';
import { api, describeApiError } from '../../api/client';
import { HAZARD_LABELS, LOCATION_LABELS, UI_STRINGS } from '../../i18n/messages';
import type {
  ClaimCheckResponse,
  ClaimVerdict,
  Hazard,
  Lang,
  LocationId,
} from '../../types/api';

function safeExternalUrl(raw: string): string | null {
  try {
    const parsed = new URL(raw);
    if (parsed.protocol === 'https:' || parsed.protocol === 'http:') {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

const VERDICT_META: Record<ClaimVerdict, { label: string; className: string }> = {
  supported: { label: 'Supported by reviewed guidance', className: 'badge-success' },
  contradicted: { label: 'Contradicted by reviewed guidance', className: 'badge-danger' },
  unverified: { label: 'Unverified — check official portal', className: 'badge-warn' },
  outdated: { label: 'Outdated guidance', className: 'badge-warn' },
  insufficient: { label: 'Insufficient evidence', className: 'badge-muted' },
};

interface ClaimCheckerProps {
  defaultHazard: Hazard;
  defaultLocationId: LocationId;
  lang: Lang;
  onOpenAlerts: () => void;
}

export function ClaimChecker({
  defaultHazard,
  defaultLocationId,
  lang,
  onOpenAlerts,
}: ClaimCheckerProps) {
  const ui = UI_STRINGS[lang];
  const abortRef = useRef<AbortController | null>(null);

  const [claim, setClaim] = useState('');
  const [hazard, setHazard] = useState<Hazard>(defaultHazard);
  const [locationId, setLocationId] = useState<LocationId>(defaultLocationId);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<ClaimCheckResponse | null>(null);

  function clearResultsOnChange() {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setResult(null);
    setErrorMsg(null);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = claim.trim();
    if (!trimmed || trimmed.length > 1200) {
      setErrorMsg('Enter between 1 and 1,200 characters to check.');
      return;
    }

    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setBusy(true);
    setErrorMsg(null);
    setResult(null);

    try {
      const res = await api.checkClaim(
        { claim: trimmed, hazard, locationId, lang },
        controller.signal
      );
      setResult(res);
    } catch (err) {
      if (!(err instanceof DOMException && err.name === 'AbortError')) {
        // Never display a false verdict on failed lookup
        setErrorMsg(
          `Lookup failed — no verdict generated. ${describeApiError(err)}`
        );
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="claim-heading">
      <div className="card-header">
        <div>
          <span className="badge badge-official">
            <ShieldCheck size={14} aria-hidden="true" />
            {ui.officialBadge}
          </span>
          <h2 id="claim-heading" className="card-title" style={{ marginTop: '0.4rem' }}>
            <SearchCheck size={20} aria-hidden="true" />
            {ui.checkClaim}
          </h2>
          <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
            Paste a forwarded message in any supported language. Remove personal names or
            private phone numbers first. Links pasted here are never opened automatically.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="field" style={{ marginBottom: '0.75rem' }}>
          <label htmlFor="claim-textarea">Forwarded claim text (max 1,200 chars)</label>
          <textarea
            id="claim-textarea"
            maxLength={1200}
            value={claim}
            onChange={(e) => {
              setClaim(e.target.value);
              clearResultsOnChange();
            }}
            placeholder="Paste message text to compare against approved guidance…"
          />
          <span className="small muted">{claim.trim().length}/1200 characters</span>
        </div>

        <div className="field-grid" style={{ marginBottom: '0.75rem' }}>
          <div className="field">
            <label htmlFor="claim-hazard">Hazard</label>
            <select
              id="claim-hazard"
              value={hazard}
              onChange={(e) => {
                setHazard(e.target.value as Hazard);
                clearResultsOnChange();
              }}
            >
              {(Object.keys(HAZARD_LABELS[lang]) as Hazard[]).map((h) => (
                <option key={h} value={h}>
                  {HAZARD_LABELS[lang][h]}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="claim-location">District / coverage</label>
            <select
              id="claim-location"
              value={locationId}
              onChange={(e) => {
                setLocationId(e.target.value as LocationId);
                clearResultsOnChange();
              }}
            >
              {(Object.keys(LOCATION_LABELS[lang]) as LocationId[]).map((loc) => (
                <option key={loc} value={loc}>
                  {LOCATION_LABELS[lang][loc]}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="btn-row">
          <button
            type="submit"
            className="btn btn-primary"
            disabled={busy || claim.trim().length === 0}
          >
            <SearchCheck size={16} aria-hidden="true" />
            {busy ? 'Checking…' : 'Check claim'}
          </button>
          <button type="button" className="btn" onClick={onOpenAlerts}>
            <ExternalLink size={16} aria-hidden="true" />
            Official alerts portal
          </button>
        </div>
      </form>

      {errorMsg && (
        <div className="notice notice-danger small" role="alert" style={{ marginTop: '0.85rem' }}>
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}

      {result && (
        <div
          className="card"
          style={{ marginTop: '0.9rem', marginBottom: 0, background: 'var(--teal-50)' }}
          data-testid="claim-result"
        >
          <div className="btn-row" style={{ marginBottom: '0.5rem' }}>
            <span className={`badge ${VERDICT_META[result.verdict].className}`}>
              {VERDICT_META[result.verdict].label}
            </span>
            <span className="small muted">
              Checked: {result.checkedAt} • Language: {result.contentLang}
            </span>
          </div>
          <p style={{ marginTop: 0 }}>{result.explanation}</p>
          <p className="small muted">{result.notice}</p>

          {result.evidence.length > 0 && (
            <div>
              <h3 style={{ fontSize: '0.95rem', marginBottom: '0.4rem' }}>
                Evidence excerpts
              </h3>
              <ul className="list-clean small">
                {result.evidence.map((ev, idx) => (
                  <li key={`${ev.sourceId}-${idx}`} className="list-item">
                    <div>
                      <strong>{ev.section}</strong> ({ev.sourceId}): {ev.summary}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.sources.length > 0 && (
            <div style={{ marginTop: '0.7rem' }}>
              <h3 style={{ fontSize: '0.95rem', marginBottom: '0.4rem' }}>Sources</h3>
              <ul className="list-clean small">
                {result.sources.map((src) => {
                  const safeUrl = safeExternalUrl(src.url);
                  return (
                    <li key={src.id} className="list-item">
                      <span>
                        <strong>{src.publisher}</strong> — {src.title} ({src.section},
                        checked {src.checkedOn})
                      </span>
                      {safeUrl && (
                        <a
                          href={safeUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          Open source
                        </a>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
