import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  Download,
  Phone,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { api, describeApiError } from '../../api/client';
import { SYNTHETIC_GUIDE, SYNTHETIC_HELPLINES } from '../../fixtures/demoFixtures';
import { HAZARD_LABELS, LOCATION_LABELS, UI_STRINGS } from '../../i18n/messages';
import type { GuideContent, Hazard, HelplineEntry, Lang, LocationId } from '../../types/api';
import {
  buildOfflineKey,
  loadOfflineIndex,
  readOfflinePayload,
  removeOfflineByScope,
  removeOfflineEntry,
  saveOfflineBundle,
  type OfflineIndexEntry,
} from './offlineStore';

interface GuideOfflinePanelProps {
  lang: Lang;
  defaultHazard: Hazard;
  defaultLocationId: LocationId;
  demoMode: boolean;
}

export function GuideOfflinePanel({
  lang,
  defaultHazard,
  defaultLocationId,
  demoMode,
}: GuideOfflinePanelProps) {
  const ui = UI_STRINGS[lang];
  const [online, setOnline] = useState<boolean>(
    typeof navigator === 'undefined' ? true : navigator.onLine
  );
  const [hazard, setHazard] = useState<Hazard>(defaultHazard);
  const [locationId, setLocationId] = useState<LocationId>(defaultLocationId);
  const [guide, setGuide] = useState<GuideContent | null>(null);
  const [helplines, setHelplines] = useState<HelplineEntry[]>([]);
  const [lastRefresh, setLastRefresh] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [savedIndex, setSavedIndex] = useState<OfflineIndexEntry[]>(() => loadOfflineIndex());

  useEffect(() => {
    const onOnline = () => setOnline(true);
    const onOffline = () => setOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  async function handleFetchGuide() {
    setLoading(true);
    setErrorMsg(null);
    setNotice(null);
    try {
      if (demoMode) {
        setGuide({ ...SYNTHETIC_GUIDE, hazard, locationId, lang });
        setHelplines(SYNTHETIC_HELPLINES);
        setLastRefresh(new Date().toISOString());
        setNotice('Loaded synthetic fixture guide for offline preview.');
        return;
      }

      const [g, h] = await Promise.all([
        api.getGuide(hazard, locationId, lang),
        api.getHelplines(locationId, lang),
      ]);

      if (g.withdrawn) {
        setSavedIndex(removeOfflineByScope(lang, locationId, hazard));
        setGuide(null);
        setHelplines([]);
        setErrorMsg('This guide revision was withdrawn and purged from offline storage.');
        return;
      }

      setGuide(g);
      setHelplines(h.items);
      setLastRefresh(new Date().toISOString());
    } catch (err) {
      setErrorMsg(describeApiError(err));
    } finally {
      setLoading(false);
    }
  }

  function handleSaveOffline() {
    if (!guide) return;
    if (guide.withdrawn) {
      setErrorMsg('Withdrawn guidance cannot be saved offline.');
      return;
    }
    const next = saveOfflineBundle(guide, helplines);
    setSavedIndex(next);
    setNotice(
      `Saved "${guide.title}" (key: ${buildOfflineKey(
        guide.lang,
        guide.locationId,
        guide.hazard,
        guide.revision
      )}) for offline reading.`
    );
  }

  function handleOpenSaved(entry: OfflineIndexEntry) {
    const payload = readOfflinePayload(entry.key);
    if (!payload) {
      setSavedIndex(loadOfflineIndex());
      setErrorMsg('Saved entry is no longer available or was withdrawn.');
      return;
    }
    setGuide(payload.guide);
    setHelplines(payload.helplines);
    setHazard(entry.hazard);
    setLocationId(entry.locationId);
    setNotice(`Opened offline copy saved on ${entry.savedAt.slice(0, 10)} (reviewed ${entry.reviewedOn}).`);
  }

  function handleRemoveSaved(key: string) {
    setSavedIndex(removeOfflineEntry(key));
    setNotice('Removed saved offline guide from local storage and service worker cache.');
  }

  return (
    <section className="card card-official" aria-labelledby="guide-heading">
      <div className="card-header">
        <div>
          <span className="badge badge-official">
            <ShieldCheck size={14} aria-hidden="true" />
            {ui.officialBadge} — Public guidance only
          </span>
          <h2 id="guide-heading" className="card-title" style={{ marginTop: '0.4rem' }}>
            <BookOpen size={20} aria-hidden="true" />
            {ui.navGuide}
          </h2>
          <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
            Only versioned public shell assets and guides you deliberately save are cached
            offline. Private plans, alerts, auth, chat, and writes remain network-only.
          </p>
        </div>
        <span className={`badge ${online ? 'badge-success' : 'badge-warn'}`}>
          {online ? <Wifi size={14} aria-hidden="true" /> : <WifiOff size={14} aria-hidden="true" />}
          {online ? 'Online' : 'Offline mode'}
        </span>
      </div>

      <div className="field-grid" style={{ marginBottom: '0.75rem', alignItems: 'end' }}>
        <div className="field">
          <label htmlFor="guide-hazard">Hazard</label>
          <select
            id="guide-hazard"
            value={hazard}
            onChange={(e) => setHazard(e.target.value as Hazard)}
          >
            {(Object.keys(HAZARD_LABELS[lang]) as Hazard[]).map((h) => (
              <option key={h} value={h}>
                {HAZARD_LABELS[lang][h]}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="guide-location">District / coverage</label>
          <select
            id="guide-location"
            value={locationId}
            onChange={(e) => setLocationId(e.target.value as LocationId)}
          >
            {(Object.keys(LOCATION_LABELS[lang]) as LocationId[]).map((loc) => (
              <option key={loc} value={loc}>
                {LOCATION_LABELS[lang][loc]}
              </option>
            ))}
          </select>
        </div>
        <div className="btn-row">
          <button
            type="button"
            className="btn btn-primary"
            disabled={loading}
            onClick={handleFetchGuide}
          >
            <RefreshCw size={15} aria-hidden="true" />
            {loading ? 'Loading…' : 'Load guide'}
          </button>
          {guide && !guide.withdrawn && (
            <button type="button" className="btn" onClick={handleSaveOffline}>
              <Download size={15} aria-hidden="true" />
              {ui.saveOffline}
            </button>
          )}
        </div>
      </div>

      {lastRefresh && (
        <p className="small muted" style={{ marginTop: 0 }}>
          Last refresh: {lastRefresh}
        </p>
      )}
      {notice && (
        <div className="notice notice-success small" role="status">
          <span>{notice}</span>
        </div>
      )}
      {errorMsg && (
        <div className="notice notice-danger small" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}

      {guide && (
        <div className="card" style={{ marginTop: '0.75rem' }}>
          <div className="btn-row" style={{ marginBottom: '0.45rem' }}>
            <span className="badge badge-muted">Rev: {guide.revision}</span>
            <span className="badge badge-muted">Reviewed: {guide.reviewedOn}</span>
            {guide.contentLang && guide.contentLang !== lang && (
              <span className="badge badge-warn">
                Fallback language: {guide.contentLang}
              </span>
            )}
            {guide.verifiedTranslation === false && (
              <span className="badge badge-warn">Draft translation</span>
            )}
          </div>
          <h3 style={{ margin: '0.2rem 0 0.4rem' }}>{guide.title}</h3>
          <p>{guide.summary}</p>
          {guide.sections.map((sec) => (
            <div key={sec.id} style={{ marginBottom: '0.65rem' }}>
              <h4 style={{ margin: '0 0 0.2rem', color: 'var(--teal-900)' }}>{sec.title}</h4>
              <p style={{ margin: 0 }}>{sec.body}</p>
            </div>
          ))}
          {helplines.length > 0 && (
            <div style={{ marginTop: '0.8rem' }}>
              <h4 style={{ margin: '0 0 0.4rem' }}>
                <Phone size={15} aria-hidden="true" /> Directory &amp; helplines
              </h4>
              <ul className="list-clean small">
                {helplines.map((hl) => (
                  <li key={hl.id} className="list-item">
                    <span>
                      <strong>{hl.name}</strong> — {hl.description} (Reviewed {hl.reviewedOn})
                    </span>
                    <span className="badge badge-official">{hl.number}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="card" style={{ marginBottom: 0 }}>
        <h3 className="card-title" style={{ fontSize: '1rem', marginBottom: '0.45rem' }}>
          {ui.offlineSavedTitle}
        </h3>
        {savedIndex.length === 0 ? (
          <p className="muted small" style={{ margin: 0 }}>
            No guides saved offline yet. Load a guide above and select{' '}
            <strong>{ui.saveOffline}</strong>.
          </p>
        ) : (
          <ul className="list-clean small">
            {savedIndex.map((entry) => (
              <li key={entry.key} className="list-item">
                <div>
                  <strong>{entry.title}</strong>
                  <div className="muted small">
                    {entry.lang} • {entry.locationId} • {entry.hazard} • rev{' '}
                    {entry.revision} • Reviewed {entry.reviewedOn}
                  </div>
                </div>
                <div className="btn-row">
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => handleOpenSaved(entry)}
                  >
                    Open offline
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-danger"
                    onClick={() => handleRemoveSaved(entry.key)}
                  >
                    <Trash2 size={14} aria-hidden="true" />
                    {ui.removeOffline}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
