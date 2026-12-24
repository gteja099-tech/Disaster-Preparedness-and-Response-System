import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  FileText,
  Trash2,
  Upload,
} from 'lucide-react';
import { api, ApiError, describeApiError } from '../../api/client';
import { UI_STRINGS } from '../../i18n/messages';
import type { DocSimplifyResponse, Lang } from '../../types/api';

const MAX_PDF_BYTES = 8 * 1024 * 1024;

interface PdfSimplifierProps {
  lang: Lang;
  accountId: string | null;
}

export function PdfSimplifier({ lang, accountId }: PdfSimplifierProps) {
  const ui = UI_STRINGS[lang];
  const fileRef = useRef<HTMLInputElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [activePage, setActivePage] = useState<number>(1);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<DocSimplifyResponse | null>(null);

  function clearAll() {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    if (pdfUrl) {
      URL.revokeObjectURL(pdfUrl);
    }
    setPdfUrl(null);
    setFile(null);
    setResult(null);
    setErrorMsg(null);
    setConsent(false);
    setActivePage(1);
    setBusy(false);
    if (fileRef.current) fileRef.current.value = '';
  }

  // Clear uploaded document state on tab exit (unmount) and session change
  useEffect(() => {
    return () => {
      if (abortRef.current) abortRef.current.abort();
      if (pdfUrl) URL.revokeObjectURL(pdfUrl);
    };
  }, [pdfUrl]);

  useEffect(() => {
    clearAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accountId]);

  function handleFileSelected(picked: File | undefined) {
    setErrorMsg(null);
    setResult(null);
    setActivePage(1);
    if (!picked) return;
    if (picked.type !== 'application/pdf' && !picked.name.toLowerCase().endsWith('.pdf')) {
      setErrorMsg('Only PDF files are accepted.');
      return;
    }
    if (picked.size > MAX_PDF_BYTES) {
      setErrorMsg('PDF exceeds the 8 MiB limit.');
      return;
    }
    if (pdfUrl) URL.revokeObjectURL(pdfUrl);
    setFile(picked);
    setPdfUrl(URL.createObjectURL(picked));
  }

  async function handleSimplify() {
    if (!file || !consent) return;
    if (!accountId) {
      setErrorMsg('Sign in required to simplify an uploaded PDF.');
      return;
    }
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setBusy(true);
    setErrorMsg(null);
    setResult(null);

    try {
      const res = await api.simplifyDocument(file, lang, controller.signal);
      setResult(res);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      if (err instanceof ApiError && err.status === 422) {
        setErrorMsg(
          'This PDF does not contain reliable extractable text. Try a text-based PDF exported from the original advisory or review the document manually.'
        );
      } else {
        setErrorMsg(describeApiError(err));
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="pdf-heading">
      <div className="card-header">
        <div>
          <span className="badge badge-warn">
            <AlertTriangle size={14} aria-hidden="true" />
            Summary of a user upload • authenticity unverified
          </span>
          <h2 id="pdf-heading" className="card-title" style={{ marginTop: '0.4rem' }}>
            <FileText size={20} aria-hidden="true" />
            {ui.simplifyPdf}
          </h2>
          <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
            Uploads only the selected PDF (max 8 MiB, 12 pages) to extract page-numbered
            points. It is never added to the official knowledge base or styled as an alert.
            The original stays on your device after processing and clears when you leave
            this tab or sign out.
          </p>
        </div>
        {(file || result) && (
          <button type="button" className="btn btn-sm btn-danger" onClick={clearAll}>
            <Trash2 size={15} aria-hidden="true" />
            Clear &amp; dismiss
          </button>
        )}
      </div>

      <div className="field" style={{ marginBottom: '0.75rem' }}>
        <label htmlFor="pdf-upload-input">Choose PDF advisory (max 8 MiB)</label>
        <input
          id="pdf-upload-input"
          ref={fileRef}
          type="file"
          accept="application/pdf,.pdf"
          onChange={(e) => handleFileSelected(e.target.files?.[0])}
        />
      </div>

      <label className="checkbox-row" style={{ marginBottom: '0.75rem' }}>
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
        />
        <span className="small">
          I understand this PDF will be sent for isolated temporary processing and that the
          resulting summary is unverified.
        </span>
      </label>

      <div className="btn-row" style={{ marginBottom: '0.75rem' }}>
        <button
          type="button"
          className="btn btn-primary"
          disabled={!file || !consent || busy || !accountId}
          onClick={handleSimplify}
        >
          <Upload size={16} aria-hidden="true" />
          {busy ? 'Processing…' : 'Simplify PDF'}
        </button>
        {!accountId && (
          <span className="small muted">Sign in to enable PDF simplification.</span>
        )}
      </div>

      {errorMsg && (
        <div className="notice notice-danger small" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}

      {(pdfUrl || result) && (
        <div className="split-grid" style={{ marginTop: '0.85rem' }}>
          <div>
            <h3 style={{ fontSize: '0.95rem', marginTop: 0 }}>
              Local original (page {activePage})
            </h3>
            {pdfUrl && (
              <iframe
                key={`${pdfUrl}#page=${activePage}`}
                src={`${pdfUrl}#page=${activePage}`}
                title="Uploaded PDF local preview"
                className="pdf-frame"
              />
            )}
          </div>
          <div>
            <h3 style={{ fontSize: '0.95rem', marginTop: 0 }}>
              Unverified page-numbered points
            </h3>
            {!result ? (
              <p className="muted small">
                Click <strong>Simplify PDF</strong> after consenting to view extracted
                points alongside the original document.
              </p>
            ) : (
              <div>
                <div className="notice notice-warn small">
                  <AlertTriangle size={16} aria-hidden="true" />
                  <span>
                    Summary of a user upload • authenticity unverified ({result.mode},{' '}
                    {result.pageCount} page(s), {result.contentLang}). {result.notice}
                  </span>
                </div>
                {result.uncertainPages.length > 0 && (
                  <div className="notice notice-warn small" role="note">
                    <AlertTriangle size={16} aria-hidden="true" />
                    <span>
                      OCR / readability uncertainty on page(s):{' '}
                      {result.uncertainPages.join(', ')}. Verify directly against the
                      original on the left.
                    </span>
                  </div>
                )}
                {result.points.length === 0 ? (
                  <p className="muted small">
                    No reliable text points were extracted. Try exporting a text-searchable
                    PDF or review the original manually.
                  </p>
                ) : (
                  <ul className="list-clean small">
                    {result.points.map((pt, i) => (
                      <li key={i} className="list-item">
                        <span>{pt.text}</span>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => setActivePage(pt.page)}
                        >
                          Page {pt.page}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
