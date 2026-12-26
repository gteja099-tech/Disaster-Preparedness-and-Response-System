import { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Image as ImageIcon,
  RefreshCw,
  Trash2,
  X,
} from 'lucide-react';
import { api, ApiError, describeApiError } from '../../api/client';
import { UI_STRINGS } from '../../i18n/messages';
import type { KitScanResponse, Lang, Plan } from '../../types/api';

const MAX_BYTES = 5 * 1024 * 1024;
const MAX_PIXELS = 16_000_000;
const ALLOWED_TYPES = new Set(['image/jpeg', 'image/png']);

/**
 * Re-encodes image via canvas to strip EXIF/GPS metadata where supported.
 */
async function reencodeStripMetadata(
  file: File
): Promise<{ blob: Blob; filename: string; stripped: boolean }> {
  if (typeof createImageBitmap !== 'function') {
    return { blob: file, filename: file.name, stripped: false };
  }
  const bitmap = await createImageBitmap(file);
  try {
    if (bitmap.width * bitmap.height > MAX_PIXELS) {
      throw new Error('Image exceeds the 16 megapixel decoded limit.');
    }
    const canvas = document.createElement('canvas');
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      return { blob: file, filename: file.name, stripped: false };
    }
    ctx.drawImage(bitmap, 0, 0);
    const outType = file.type === 'image/png' ? 'image/png' : 'image/jpeg';
    const blob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error('Could not re-encode image.'))),
        outType,
        outType === 'image/jpeg' ? 0.9 : undefined
      );
    });
    const ext = outType === 'image/png' ? 'png' : 'jpg';
    return { blob, filename: `kit-scan.${ext}`, stripped: true };
  } finally {
    bitmap.close();
  }
}

interface KitScannerProps {
  plan: Plan;
  lang: Lang;
  onPlanUpdated: (plan: Plan) => void;
  onRefreshPlan: () => Promise<Plan | null>;
}

export function KitScanner({
  plan,
  lang,
  onPlanUpdated,
  onRefreshPlan,
}: KitScannerProps) {
  const ui = UI_STRINGS[lang];
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const activePlanKeyRef = useRef(`${plan.id}:${plan.version}`);

  const [open, setOpen] = useState(false);
  const [consent, setConsent] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<KitScanResponse | null>(null);
  const [checkedIds, setCheckedIds] = useState<Record<string, boolean>>({});
  const [applyBusy, setApplyBusy] = useState(false);
  const [succeededIds, setSucceededIds] = useState<string[]>([]);
  const [conflictPending, setConflictPending] = useState(false);

  const supplies = useMemo(
    () => plan.checklist.filter((item) => item.category === 'supply'),
    [plan.checklist]
  );

  // Clean up object URL on unmount / change
  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  // Cancel stale scan if plan changes
  useEffect(() => {
    const nextKey = `${plan.id}:${plan.version}`;
    if (activePlanKeyRef.current !== nextKey) {
      const planIdChanged = activePlanKeyRef.current.split(':')[0] !== plan.id;
      activePlanKeyRef.current = nextKey;
      if (abortRef.current) {
        abortRef.current.abort();
        abortRef.current = null;
        setScanning(false);
        setErrorMsg('Plan changed during scan; stale response rejected.');
      }
      if (planIdChanged) {
        clearImage();
        setScanResult(null);
        setCheckedIds({});
        setSucceededIds([]);
        setConflictPending(false);
      }
    }
  });

  function clearImage() {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setPreviewUrl(null);
    setSelectedFile(null);
    setScanning(false);
    setScanResult(null);
    setCheckedIds({});
    setSucceededIds([]);
    setConflictPending(false);
    setErrorMsg(null);
    setStatusMsg(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    if (cameraInputRef.current) cameraInputRef.current.value = '';
  }

  function handleFilePicked(file: File | undefined) {
    setErrorMsg(null);
    setStatusMsg(null);
    setScanResult(null);
    setCheckedIds({});
    setSucceededIds([]);
    setConflictPending(false);

    if (!file) return;
    if (!ALLOWED_TYPES.has(file.type)) {
      setErrorMsg('Please select a JPEG or PNG image only.');
      return;
    }
    if (file.size > MAX_BYTES) {
      setErrorMsg('Image is larger than 5 MiB. Choose a smaller photo.');
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  }

  async function handleScan() {
    if (!selectedFile || !consent) return;
    const expectedPlanId = plan.id;
    const expectedVersion = plan.version;
    const controller = new AbortController();
    abortRef.current = controller;

    setScanning(true);
    setErrorMsg(null);
    setStatusMsg('Preparing image (stripping metadata where supported)…');
    setScanResult(null);
    setCheckedIds({});
    setSucceededIds([]);
    setConflictPending(false);

    try {
      const prepared = await reencodeStripMetadata(selectedFile);
      if (controller.signal.aborted) return;

      setStatusMsg(
        prepared.stripped
          ? 'Uploading re-encoded image without metadata…'
          : 'Uploading image…'
      );
      const res = await api.scanKit(
        expectedPlanId,
        prepared.blob,
        prepared.filename,
        expectedVersion,
        lang,
        controller.signal
      );

      // Guard against stale plan version/id
      if (activePlanKeyRef.current !== `${expectedPlanId}:${expectedVersion}`) {
        setErrorMsg('Plan changed while scanning. Stale result ignored.');
        return;
      }

      setScanResult(res);
      if (res.mode === 'VISION_UNAVAILABLE' || res.status === 'VISION_UNAVAILABLE') {
        setStatusMsg('Local image recognition is unavailable in this environment. You can still review checklist items manually below.');
      } else {
        setStatusMsg(
          res.candidates.length === 0
            ? 'Scan complete. No supply items were confidently identified.'
            : `Scan complete. Review ${res.candidates.length} suggested item(s) below.`
        );
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        setStatusMsg('Scan cancelled.');
      } else {
        setErrorMsg(describeApiError(err));
        setStatusMsg(null);
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setScanning(false);
    }
  }

  function handleCancelScan() {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setScanning(false);
    setStatusMsg('Scan cancelled.');
  }

  async function handleConfirmSelected() {
    const idsToApply = Object.entries(checkedIds)
      .filter(([, checked]) => checked)
      .map(([id]) => id);
    if (idsToApply.length === 0) return;

    setApplyBusy(true);
    setErrorMsg(null);
    setConflictPending(false);
    let currentPlan = plan;
    const doneNow: string[] = [...succeededIds];

    for (const itemId of idsToApply) {
      if (doneNow.includes(itemId)) continue;
      try {
        currentPlan = await api.patchChecklistItem(
          currentPlan.id,
          itemId,
          currentPlan.version,
          true
        );
        onPlanUpdated(currentPlan);
        doneNow.push(itemId);
        setSucceededIds([...doneNow]);
        setCheckedIds((prev) => ({ ...prev, [itemId]: false }));
      } catch (err) {
        if (err instanceof ApiError && err.status === 409) {
          setConflictPending(true);
          setErrorMsg(
            `Conflict (409) while updating "${labelFor(itemId)}". Fetching latest plan — remaining selections are preserved so you can review and retry.`
          );
          await onRefreshPlan();
          break;
        }
        setErrorMsg(
          `Updated ${doneNow.length} item(s). Failed on "${labelFor(itemId)}": ${describeApiError(err)}`
        );
        break;
      }
    }

    setApplyBusy(false);
  }

  function labelFor(itemId: string): string {
    return supplies.find((s) => s.id === itemId)?.label || itemId;
  }

  const candidateMap = useMemo(() => {
    const map = new Map<string, string>();
    if (scanResult) {
      for (const c of scanResult.candidates) {
        map.set(c.itemId, c.observation);
      }
    }
    return map;
  }, [scanResult]);

  if (!open) {
    return (
      <button
        type="button"
        className="btn btn-sm"
        onClick={() => setOpen(true)}
      >
        <Camera size={16} aria-hidden="true" />
        {ui.checkMyKit}
      </button>
    );
  }

  return (
    <div className="card" style={{ marginTop: '0.75rem' }} data-testid="kit-scanner-panel">
      <div className="card-header">
        <div>
          <h3 className="card-title" style={{ fontSize: '1.05rem' }}>
            <Camera size={18} aria-hidden="true" />
            {ui.checkMyKit}
          </h3>
            <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
              Optional photo check. Only visible items can be suggested — photos cannot
              confirm condition, expiry dates, or sealed contents. Use a photo of supplies only.
            </p>
        </div>
        <button
          type="button"
          className="btn btn-sm"
          onClick={() => {
            clearImage();
            setOpen(false);
          }}
        >
          <X size={15} aria-hidden="true" />
          Close
        </button>
      </div>

      <label className="checkbox-row" style={{ marginBottom: '0.75rem' }}>
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
        />
        <span className="small">
          I confirm this photo shows only emergency supplies and agree to check it for my
          plan. Nothing is marked complete automatically.
        </span>
      </label>

      <div className="btn-row" style={{ marginBottom: '0.75rem' }}>
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png"
          className="sr-only"
          aria-label="Choose supply kit image file"
          onChange={(e) => handleFilePicked(e.target.files?.[0])}
        />
        <input
          ref={cameraInputRef}
          type="file"
          accept="image/jpeg,image/png"
          capture="environment"
          className="sr-only"
          aria-label="Take photo of supply kit"
          onChange={(e) => handleFilePicked(e.target.files?.[0])}
        />
        <button
          type="button"
          className="btn btn-sm"
          disabled={scanning}
          onClick={() => fileInputRef.current?.click()}
        >
          <ImageIcon size={15} aria-hidden="true" />
          Choose photo (JPEG/PNG ≤ 5 MiB)
        </button>
        <button
          type="button"
          className="btn btn-sm"
          disabled={scanning}
          onClick={() => cameraInputRef.current?.click()}
        >
          <Camera size={15} aria-hidden="true" />
          Use camera
        </button>
        {selectedFile && (
          <button
            type="button"
            className="btn btn-sm btn-danger"
            disabled={scanning}
            onClick={clearImage}
          >
            <Trash2 size={15} aria-hidden="true" />
            Remove / retake
          </button>
        )}
      </div>

      {previewUrl && (
        <div style={{ marginBottom: '0.75rem' }}>
          <img
            src={previewUrl}
            alt="Selected emergency kit preview"
            className="media-preview"
          />
          <div className="btn-row" style={{ marginTop: '0.6rem' }}>
            {!scanning ? (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={!consent}
                onClick={handleScan}
              >
                <Camera size={15} aria-hidden="true" />
                Scan visible supplies
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={handleCancelScan}
              >
                <X size={15} aria-hidden="true" />
                Cancel scan
              </button>
            )}
          </div>
        </div>
      )}

      {statusMsg && (
        <div className="notice small" role="status">
          <CheckCircle2 size={16} aria-hidden="true" />
          <span>{statusMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="notice notice-danger small" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <div>
            <span>{errorMsg}</span>
            {selectedFile && !scanning && !conflictPending && (
              <button
                type="button"
                className="btn btn-sm"
                style={{ marginLeft: '0.5rem' }}
                onClick={handleScan}
              >
                <RefreshCw size={14} aria-hidden="true" />
                Retry scan
              </button>
            )}
          </div>
        </div>
      )}

      {succeededIds.length > 0 && (
        <div className="notice notice-success small" role="status">
          <CheckCircle2 size={16} aria-hidden="true" />
          <span>
            Confirmed &amp; saved: {succeededIds.map((id) => labelFor(id)).join(', ')}
          </span>
        </div>
      )}

      {scanResult && (
        <div style={{ marginTop: '0.75rem' }}>
          <p className="small muted">{scanResult.notice}</p>
          <ul className="list-clean">
            {supplies.map((item) => {
              const observation = candidateMap.get(item.id);
              const alreadySaved = succeededIds.includes(item.id);
              return (
                <li key={item.id} className="list-item">
                  <label className="checkbox-row" style={{ border: 0, padding: 0, flex: 1 }}>
                    <input
                      type="checkbox"
                      disabled={alreadySaved || applyBusy}
                      checked={Boolean(checkedIds[item.id])}
                      onChange={(e) =>
                        setCheckedIds((prev) => ({
                          ...prev,
                          [item.id]: e.target.checked,
                        }))
                      }
                    />
                    <span>
                      <strong>{item.label}</strong>
                      <br />
                      {observation ? (
                        <span className="small" style={{ color: 'var(--teal-800)' }}>
                          Suggested: {observation}
                        </span>
                      ) : (
                        <span className="small muted">Not identified in this photo</span>
                      )}
                    </span>
                  </label>
                  {alreadySaved && (
                    <span className="badge badge-success">Saved</span>
                  )}
                </li>
              );
            })}
          </ul>
          <div className="btn-row" style={{ marginTop: '0.75rem' }}>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={
                applyBusy || !Object.values(checkedIds).some(Boolean)
              }
              onClick={handleConfirmSelected}
            >
              {conflictPending
                ? 'Retry remaining checked items'
                : 'Confirm checked checklist updates'}
            </button>
          </div>
          <p className="muted small" style={{ marginBottom: 0 }}>
            Inventory quantities and expiry dates are never changed automatically. Manual
            checklist review always works without photo scanning.
          </p>
        </div>
      )}
    </div>
  );
}
