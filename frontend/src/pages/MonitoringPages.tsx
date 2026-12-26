import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ExternalLink,
  MapPin,
  Navigation,
  Pause,
  Play,
  RefreshCw,
  ShieldCheck,
  Square,
  Trash2,
} from 'lucide-react';
import {
  safetyApi,
  type DisasterAlertDoc,
  type EmergencyFacility,
  type SavedLocation,
} from '../api/safetyClient';
import { PageContainer, PageTitle } from '../components/layout/PageContainer';
import { SafetyMap } from '../components/safety/SafetyMap';
import { NoticeBanner, StatusPill } from '../components/ui/SaathiUI';
import { useApp } from '../services/appContext';

// ------------------------------------------------------------------ #
// 1. Live Disaster Map (/monitoring/map)
// ------------------------------------------------------------------ #
export function LiveDisasterMapPage() {
  const { lang } = useApp();
  const [alerts, setAlerts] = useState<DisasterAlertDoc[]>([]);
  const [status, setStatus] = useState<string>('unavailable');
  const [message, setMessage] = useState<string | null>(null);
  const [lastAt, setLastAt] = useState<string | null>(null);
  const [selectedPrecautions, setSelectedPrecautions] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await safetyApi.getCurrentAlerts(false);
      setAlerts(res.items);
      setStatus(res.status);
      setMessage(res.message || null);
      setLastAt(res.lastRetrievedAt || null);
    } catch {
      setStatus('unavailable');
      setMessage('Official alert information is currently unavailable.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleSelectAlert(al: DisasterAlertDoc) {
    try {
      const data = await safetyApi.getAlertPrecautions(al.id, lang);
      setSelectedPrecautions(data);
    } catch {
      setSelectedPrecautions(null);
    }
  }

  return (
    <PageContainer size="full" className="space-y-5">
      <PageTitle
        eyebrow="Disaster Monitoring"
        title="Live Disaster Map"
        description="Official disaster warnings from NDMA SACHET (CAP v1.2). Never assume safety from an empty map."
        actions={
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              try {
                await safetyApi.refreshAlerts();
                await load();
              } finally {
                setBusy(false);
              }
            }}
            className="btn-outline"
          >
            <RefreshCw size={15} /> {busy ? 'Refreshing…' : 'Refresh SACHET feed'}
          </button>
        }
      />

      {status !== 'ok' && (
        <NoticeBanner tone="warning" title="Official alert information is currently unavailable.">
          {message || 'Check https://sachet.ndma.gov.in/ directly for official national bulletins.'}
        </NoticeBanner>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-8 space-y-2">
          <SafetyMap
            center={[20.59, 78.96]}
            zoom={5}
            alerts={alerts}
            showWarnings
            showFacilities={false}
            onAlertClick={handleSelectAlert}
          />
          <p className="text-[12.5px] text-[#526762]">
            Source: NDMA SACHET (CAP v1.2) · Last retrieved: {lastAt || 'Not yet retrieved'}
          </p>
        </div>

        <aside className="lg:col-span-4 space-y-4">
          <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-3">
            <h2 className="font-display font-bold text-[18px] text-[#0C302A]">Active warnings ({alerts.length})</h2>
            {alerts.length === 0 ? (
              <p className="text-[14px] text-[#526762]">
                {status === 'ok'
                  ? 'No active non-expired polygons returned at this check.'
                  : 'Feed unavailable — do not interpret this as absence of danger.'}
              </p>
            ) : (
              <ul className="space-y-2">
                {alerts.map((al) => (
                  <li
                    key={al.id}
                    onClick={() => handleSelectAlert(al)}
                    className="p-3 rounded-xl border border-[#DCE2DC] bg-[#F8F8F6] hover:border-[#0E4F4A] cursor-pointer"
                  >
                    <p className="font-semibold text-[14.5px] text-[#0C302A]">{al.headline}</p>
                    <p className="text-[12.5px] text-[#526762]">{al.issuer} · {al.severity}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {selectedPrecautions && (
            <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-4">
              <div>
                <StatusPill tone="danger">1. Official warning</StatusPill>
                <p className="font-bold text-[15px] text-[#0C302A] mt-2">{selectedPrecautions.officialWarning.headline}</p>
                <p className="text-[13px] text-[#526762]">{selectedPrecautions.officialWarning.issuer}</p>
              </div>
              <div>
                <StatusPill tone="brand">2. Official precautions</StatusPill>
                <ul className="list-disc pl-5 text-[13.5px] text-[#0C302A] space-y-1 mt-2">
                  {selectedPrecautions.officialPrecautions.map((s: string, i: number) => <li key={i}>{s}</li>)}
                </ul>
              </div>
              <div>
                <StatusPill tone="success">3. Personalized reminders</StatusPill>
                <ul className="list-disc pl-5 text-[13.5px] text-[#0C302A] space-y-1 mt-2">
                  {selectedPrecautions.personalizedReminders.map((s: string, i: number) => <li key={i}>{s}</li>)}
                </ul>
              </div>
            </div>
          )}
        </aside>
      </div>
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 2. My Location Sharing (/monitoring/location)
// ------------------------------------------------------------------ #
export function MyLocationPage() {
  const { user } = useApp();
  const [families, setFamilies] = useState<any[]>([]);
  const [selectedFamilyIds, setSelectedFamilyIds] = useState<string[]>([]);
  const [duration, setDuration] = useState<'15m' | '1h' | '8h' | 'manual'>('1h');
  const [precision, setPrecision] = useState<'precise' | 'approximate'>('approximate');
  const [consent, setConsent] = useState(false);
  const [share, setShare] = useState<any>(null);
  const [loc, setLoc] = useState<any>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const watchIdRef = useRef<number | null>(null);

  const load = useCallback(async () => {
    if (!user) return;
    const [fRes, mRes] = await Promise.all([safetyApi.listFamilies(), safetyApi.getMyLocation()]);
    setFamilies(fRes.items);
    setShare(mRes.share);
    setLoc(mRes.location);
    if (mRes.share?.familyIds) setSelectedFamilyIds(mRes.share.familyIds);
  }, [user]);

  useEffect(() => {
    void load();
    return () => {
      if (watchIdRef.current != null && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchIdRef.current);
      }
    };
  }, [load]);

  if (!user) {
    return (
      <PageContainer size="md">
        <NoticeBanner tone="info" title="Sign in required">
          Location sharing is disabled by default and requires your individual account and explicit consent.
        </NoticeBanner>
      </PageContainer>
    );
  }

  async function startSharing() {
    if (!consent) {
      setErrMsg('Please confirm consent before sharing your location.');
      return;
    }
    setErrMsg(null);
    const created = await safetyApi.startLocationShare({
      familyIds: selectedFamilyIds,
      precision,
      duration,
      paused: false,
      consentGranted: true,
    });
    setShare(created);
    setStatusMsg('Sharing enabled. Requesting browser location…');

    if (!navigator.geolocation) {
      setErrMsg('Geolocation is not supported by this browser.');
      return;
    }
    if (watchIdRef.current != null) navigator.geolocation.clearWatch(watchIdRef.current);
    watchIdRef.current = navigator.geolocation.watchPosition(
      async (pos) => {
        try {
          const res = await safetyApi.updateCurrentLocation({
            lon: pos.coords.longitude,
            lat: pos.coords.latitude,
            accuracyMeters: pos.coords.accuracy,
          });
          setLoc(res.location);
          setStatusMsg(
            res.alertMatches.length > 0
              ? `Location updated — ${res.alertMatches.length} matching warning(s) found.`
              : 'Location updated securely.'
          );
        } catch (e: any) {
          setErrMsg(e.message);
        }
      },
      (geoErr) => {
        setErrMsg(
          geoErr.code === 1
            ? 'Browser location permission denied. You can continue using Saathi without live tracking.'
            : 'Location is currently unavailable from your device.'
        );
      },
      { enableHighAccuracy: precision === 'precise', maximumAge: 15000, timeout: 10000 }
    );
  }

  async function stopSharing() {
    if (watchIdRef.current != null && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
    }
    await safetyApi.stopLocationShare();
    setShare(null);
    setLoc(null);
    setConsent(false);
    setStatusMsg('Location sharing stopped and coordinates removed.');
  }

  async function togglePause() {
    if (!share) return;
    const nextPaused = !share.paused;
    const updated = await safetyApi.startLocationShare({
      familyIds: share.familyIds || selectedFamilyIds,
      precision: share.precision || precision,
      duration: share.durationMode || duration,
      paused: nextPaused,
      consentGranted: true,
    });
    setShare(updated);
    setStatusMsg(nextPaused ? 'Location sharing paused.' : 'Location sharing resumed.');
  }

  return (
    <PageContainer size="lg" className="space-y-6">
      <PageTitle
        eyebrow="Disaster Monitoring"
        title="My Location"
        description="Disabled by default. You control who sees your location, precision level, and duration. No continuous movement history is stored."
      />

      {errMsg && <NoticeBanner tone="danger">{errMsg}</NoticeBanner>}
      {statusMsg && <NoticeBanner tone="success">{statusMsg}</NoticeBanner>}

      <NoticeBanner tone="info" title="Important browser limitation">
        Browser location updates may pause when this tab is hidden, suspended, or closed. Saathi never silently tracks your device.
      </NoticeBanner>

      <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display font-bold text-[19px] text-[#0C302A]">Location sharing controls</h2>
          <StatusPill tone={share && !share.paused ? 'success' : share?.paused ? 'warning' : 'neutral'}>
            {share ? (share.paused ? 'Paused' : 'Active') : 'Off'}
          </StatusPill>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="field">
            <label htmlFor="loc-dur">Duration</label>
            <select id="loc-dur" value={duration} onChange={(e) => setDuration(e.target.value as any)}>
              <option value="15m">Share for 15 minutes</option>
              <option value="1h">Share for 1 hour</option>
              <option value="8h">Share for 8 hours</option>
              <option value="manual">Until stopped (max 24h session)</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="loc-prec">Precision</label>
            <select id="loc-prec" value={precision} onChange={(e) => setPrecision(e.target.value as any)}>
              <option value="approximate">Approximate (~1 km grid)</option>
              <option value="precise">Precise GPS</option>
            </select>
          </div>
        </div>

        <div>
          <p className="font-semibold text-[14.5px] text-[#0C302A] mb-2">Share with family groups</p>
          {families.length === 0 ? (
            <p className="text-[14px] text-[#526762]">No family groups yet — you can still enable sharing for personal warning checks.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {families.map((f) => {
                const checked = selectedFamilyIds.includes(f.id);
                return (
                  <label key={f.id} className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-[#DCE2DC] bg-[#F8F8F6] cursor-pointer text-[14px]">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) =>
                        setSelectedFamilyIds((prev) =>
                          e.target.checked ? [...prev, f.id] : prev.filter((id) => id !== f.id)
                        )
                      }
                      className="w-4 h-4 accent-[#0E4F4A]"
                    />
                    {f.name}
                  </label>
                );
              })}
            </div>
          )}
        </div>

        <label className="flex items-start gap-2.5 text-[14.5px] text-[#0C302A] cursor-pointer">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="w-4 h-4 mt-1 accent-[#0E4F4A]" />
          <span>I explicitly consent to share my current location using the settings above. I can pause or stop at any time.</span>
        </label>

        <div className="flex flex-wrap gap-2.5">
          {!share ? (
            <button type="button" onClick={startSharing} className="btn-teal">
              <Navigation size={16} /> Start sharing my location
            </button>
          ) : (
            <>
              <button type="button" onClick={togglePause} className="btn-outline">
                {share.paused ? <><Play size={15} /> Resume</> : <><Pause size={15} /> Pause</>}
              </button>
              <button type="button" onClick={stopSharing} className="btn-emergency">
                <Square size={15} /> Stop &amp; delete shared location
              </button>
            </>
          )}
        </div>

        {loc && (
          <div className="p-4 rounded-xl bg-[#F8F8F6] border border-[#DCE2DC] text-[14px] text-[#0C302A]">
            <strong>Last shared:</strong> {loc.updatedAt} · Accuracy: ±{Math.round(loc.accuracyMeters ?? 0)} m ({loc.precision})
          </div>
        )}
      </section>
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 3. Saved Location Monitoring (/monitoring/saved-locations)
// ------------------------------------------------------------------ #
export function SavedLocationsPage() {
  const { user } = useApp();
  const [items, setItems] = useState<SavedLocation[]>([]);
  const [label, setLabel] = useState('');
  const [district, setDistrict] = useState('Visakhapatnam');
  const [picked, setPicked] = useState<[number, number]>([17.6868, 83.2185]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!user) return;
    const res = await safetyApi.listSavedLocations();
    setItems(res.items);
  }, [user]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!user) {
    return (
      <PageContainer size="md">
        <NoticeBanner tone="info" title="Sign in required">
          Sign in to save Home, College, Office, or Parents&apos; Home for background warning monitoring.
        </NoticeBanner>
      </PageContainer>
    );
  }

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    const created = await safetyApi.createSavedLocation({
      label: label.trim(),
      lat: picked[0],
      lon: picked[1],
      district,
      monitoringEnabled: true,
    });
    setLabel('');
    setMsg(`Saved "${created.label}" for warning monitoring.`);
    await load();
  }

  return (
    <PageContainer size="xl" className="space-y-6">
      <PageTitle
        eyebrow="Disaster Monitoring"
        title="Saved Locations"
        description="Monitor important places (Home, Office, College, Parents' home) even when your browser is closed. Not the same as live GPS tracking."
      />
      {msg && <NoticeBanner tone="success">{msg}</NoticeBanner>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <form onSubmit={handleAdd} className="lg:col-span-5 bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-4">
          <h2 className="font-display font-bold text-[18px] text-[#0C302A]">Add a monitored location</h2>
          <div className="field">
            <label htmlFor="sl-label">Label</label>
            <input id="sl-label" required placeholder="e.g. Parents' Home" value={label} onChange={(e) => setLabel(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="sl-dist">District / Area</label>
            <input id="sl-dist" value={district} onChange={(e) => setDistrict(e.target.value)} />
          </div>
          <p className="text-[13px] text-[#526762]">Click anywhere on the map to move the pin: <strong>{picked[0].toFixed(4)}, {picked[1].toFixed(4)}</strong></p>
          <button type="submit" className="btn-teal w-full"><MapPin size={15} /> Save location</button>
        </form>

        <div className="lg:col-span-7 space-y-4">
          <SafetyMap
            center={picked}
            zoom={12}
            pickedPoint={picked}
            heightClass="h-[320px]"
            onMapClick={(lat, lon) => setPicked([lat, lon])}
          />
          <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-3">
            <h2 className="font-display font-bold text-[17px] text-[#0C302A]">Saved places ({items.length})</h2>
            {items.length === 0 ? (
              <p className="text-[14px] text-[#526762]">No saved locations yet.</p>
            ) : (
              <ul className="divide-y divide-[#ECEFE9]">
                {items.map((sl) => (
                  <li key={sl.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-[#0C302A]">{sl.label}</p>
                      <p className="text-[13px] text-[#526762]">{sl.district || 'Area'} · Monitoring {sl.monitoringEnabled ? 'on' : 'paused'}</p>
                    </div>
                    <div className="flex gap-2">
                      <button type="button" onClick={async () => { await safetyApi.updateSavedLocation(sl.id, { monitoringEnabled: !sl.monitoringEnabled }); await load(); }} className="btn-outline text-[13px] py-1 px-3 min-h-[34px]">
                        {sl.monitoringEnabled ? 'Pause' : 'Enable'}
                      </button>
                      <button type="button" onClick={async () => { await safetyApi.deleteSavedLocation(sl.id); await load(); }} className="btn-outline text-[13px] py-1 px-3 min-h-[34px] text-[#B42318] border-[#F0B4AE]">
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 4. Nearby Emergency Services (/monitoring/nearby)
// ------------------------------------------------------------------ #
export function NearbyHelpPage() {
  const [center, setCenter] = useState<[number, number]>([17.6868, 83.2185]);
  const [facilityType, setFacilityType] = useState<string>('');
  const [items, setItems] = useState<EmergencyFacility[]>([]);
  const [status, setStatus] = useState<string>('idle');
  const [notice, setNotice] = useState<string>('');
  const [busy, setBusy] = useState(false);

  const search = useCallback(async (lat: number, lon: number, ftype: string) => {
    setBusy(true);
    try {
      const res = await safetyApi.getNearbyFacilities(lon, lat, ftype || undefined, 5000);
      setItems(res.items);
      setStatus(res.status);
      setNotice(res.notice);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void search(center[0], center[1], facilityType);
  }, [center, facilityType, search]);

  return (
    <PageContainer size="full" className="space-y-5">
      <PageTitle
        eyebrow="Disaster Monitoring"
        title="Nearby Help"
        description="Mapped hospitals, police stations, fire stations, and shelters from OpenStreetMap. Operating status during disasters must be confirmed locally."
        actions={
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Facility type"
              value={facilityType}
              onChange={(e) => setFacilityType(e.target.value)}
              className="bg-white border border-[#C9D0C8] rounded-full px-3.5 h-[40px] text-[14px]"
            >
              <option value="">All facilities</option>
              <option value="hospital">Hospitals</option>
              <option value="police">Police stations</option>
              <option value="fire_station">Fire stations</option>
              <option value="shelter">Shelters</option>
              <option value="community_centre">Community centres</option>
            </select>
            <button
              type="button"
              onClick={() => {
                navigator.geolocation?.getCurrentPosition((p) =>
                  setCenter([p.coords.latitude, p.coords.longitude])
                );
              }}
              className="btn-outline"
            >
              <Navigation size={15} /> Use my location
            </button>
          </div>
        }
      />

      {notice && (
        <NoticeBanner tone={status === 'unavailable' ? 'warning' : 'info'}>
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck size={16} className="shrink-0" /> {notice}
          </span>
        </NoticeBanner>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-7">
          <SafetyMap
            center={center}
            zoom={13}
            focusPoint={center}
            facilities={items}
            showWarnings={false}
            showFacilities
            onMapClick={(lat, lon) => setCenter([lat, lon])}
          />
        </div>
        <div className="lg:col-span-5 bg-white border border-[#DCE2DC] rounded-2xl p-5 max-h-[540px] overflow-y-auto space-y-3">
          <h2 className="font-display font-bold text-[18px] text-[#0C302A]">
            {busy ? 'Searching nearby…' : `Mapped facilities (${items.length})`}
          </h2>
          {items.length === 0 ? (
            <p className="text-[14px] text-[#526762]">Click the map or change facility type to search another area.</p>
          ) : (
            <ul className="divide-y divide-[#ECEFE9]">
              {items.map((f) => (
                <li key={f.id} className="py-3 space-y-1">
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-semibold text-[15px] text-[#0C302A]">{f.name}</p>
                    <span className="text-[12.5px] font-medium text-[#526762] whitespace-nowrap">{(f.distanceMeters / 1000).toFixed(1)} km</span>
                  </div>
                  <p className="text-[13px] text-[#526762] capitalize">{f.type.replace('_', ' ')}{f.address ? ` · ${f.address}` : ''}</p>
                  <div className="flex flex-wrap gap-3 pt-0.5 text-[13px]">
                    {f.phone && <a href={`tel:${f.phone}`} className="font-semibold text-[#0E4F4A] hover:underline">{f.phone}</a>}
                    <a href={f.externalMapUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-[#0E4F4A] hover:underline">
                      Open map <ExternalLink size={12} />
                    </a>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </PageContainer>
  );
}
