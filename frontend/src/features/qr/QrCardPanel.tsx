import { useState } from 'react';
import QRCode from 'qrcode';
import {
  AlertTriangle,
  Download,
  Printer,
  QrCode,
  Trash2,
} from 'lucide-react';
import { UI_STRINGS } from '../../i18n/messages';
import type { Lang } from '../../types/api';
import {
  buildQrPlainText,
  QR_MAX_UTF8_BYTES,
  utf8ByteLength,
  type QrCardFields,
} from './QrCard';

const EMPTY_FIELDS: QrCardFields = {
  alias: '',
  lang: 'en',
  assistancePhrase: '',
  includeContact: false,
  contactName: '',
  contactPhone: '',
};

interface QrCardPanelProps {
  lang: Lang;
}

export function QrCardPanel({ lang }: QrCardPanelProps) {
  const ui = UI_STRINGS[lang];
  const [fields, setFields] = useState<QrCardFields>({ ...EMPTY_FIELDS, lang });
  const [dataUrl, setDataUrl] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const plainText = buildQrPlainText(fields);
  const bytes = utf8ByteLength(plainText);
  const oversized = bytes > QR_MAX_UTF8_BYTES;

  async function handleGenerate() {
    setErrorMsg(null);
    if (!plainText.trim()) {
      setErrorMsg('Add at least an alias, assistance phrase, or opted-in contact first.');
      return;
    }
    if (oversized) {
      setErrorMsg(
        `Card text is ${bytes} bytes (max ${QR_MAX_UTF8_BYTES} bytes). Please shorten the fields for a reliable scan.`
      );
      return;
    }
    try {
      const url = await QRCode.toDataURL(plainText, {
        errorCorrectionLevel: 'M',
        margin: 2,
        width: 280,
      });
      setDataUrl(url);
    } catch {
      setErrorMsg('Could not generate QR image locally. Try shorter text.');
    }
  }

  function handleClear() {
    setFields({ ...EMPTY_FIELDS, lang });
    setDataUrl(null);
    setErrorMsg(null);
  }

  return (
    <section className="card" aria-labelledby="qr-heading">
      <div className="card-header">
        <div>
          <h2 id="qr-heading" className="card-title">
            <QrCode size={20} aria-hidden="true" />
            {ui.qrTitle}
          </h2>
          <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
            Generated locally in your browser using an offline QR library. No third-party QR
            service is contacted. Fields start empty so nothing private is included by
            default.
          </p>
        </div>
        <button type="button" className="btn btn-sm btn-danger" onClick={handleClear}>
          <Trash2 size={14} aria-hidden="true" />
          Clear card
        </button>
      </div>

      <div className="notice notice-warn small" role="note">
        <AlertTriangle size={16} aria-hidden="true" />
        <span>
          Anyone who scans this QR code can read its exact text. Never enter access tokens,
          medical diagnoses, full household plans, precise home addresses, or private URLs.
        </span>
      </div>

      <div className="field-grid" style={{ marginBottom: '0.75rem' }}>
        <div className="field">
          <label htmlFor="qr-alias">Chosen alias (optional)</label>
          <input
            id="qr-alias"
            type="text"
            value={fields.alias}
            onChange={(e) => {
              setFields((f) => ({ ...f, alias: e.target.value }));
              setDataUrl(null);
            }}
            placeholder="Short name or nickname"
          />
        </div>
        <div className="field">
          <label htmlFor="qr-lang">Preferred language</label>
          <select
            id="qr-lang"
            value={fields.lang}
            onChange={(e) => {
              setFields((f) => ({ ...f, lang: e.target.value as Lang }));
              setDataUrl(null);
            }}
          >
            <option value="en">English (en)</option>
            <option value="hi">हिन्दी (hi)</option>
            <option value="te">తెలుగు (te)</option>
          </select>
        </div>
      </div>

      <div className="field" style={{ marginBottom: '0.75rem' }}>
        <label htmlFor="qr-phrase">Optional assistance phrase</label>
        <input
          id="qr-phrase"
          type="text"
          value={fields.assistancePhrase}
          onChange={(e) => {
            setFields((f) => ({ ...f, assistancePhrase: e.target.value }));
            setDataUrl(null);
          }}
          placeholder="e.g. Speak slowly in Telugu"
        />
      </div>

      <label className="checkbox-row" style={{ marginBottom: '0.75rem' }}>
        <input
          type="checkbox"
          checked={fields.includeContact}
          onChange={(e) => {
            setFields((f) => ({ ...f, includeContact: e.target.checked }));
            setDataUrl(null);
          }}
        />
        <span className="small">
          I explicitly opt in to include a single contact name and phone number on this
          printable card.
        </span>
      </label>

      {fields.includeContact && (
        <div className="field-grid" style={{ marginBottom: '0.75rem' }}>
          <div className="field">
            <label htmlFor="qr-contact-name">Contact name</label>
            <input
              id="qr-contact-name"
              type="text"
              value={fields.contactName}
              onChange={(e) => {
                setFields((f) => ({ ...f, contactName: e.target.value }));
                setDataUrl(null);
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="qr-contact-phone">Contact phone</label>
            <input
              id="qr-contact-phone"
              type="tel"
              value={fields.contactPhone}
              onChange={(e) => {
                setFields((f) => ({ ...f, contactPhone: e.target.value }));
                setDataUrl(null);
              }}
            />
          </div>
        </div>
      )}

      <div className="field" style={{ marginBottom: '0.75rem' }}>
        <label>
          Exact plain-text preview ({bytes}/{QR_MAX_UTF8_BYTES} bytes)
        </label>
        <pre className="qr-plain-preview">
          {plainText || '(Empty — fill only fields you deliberately choose to share)'}
        </pre>
      </div>

      {oversized && (
        <div className="notice notice-danger small" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>Payload is too large. Shorten the fields above before generating.</span>
        </div>
      )}

      {errorMsg && (
        <div className="notice notice-danger small" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="btn-row no-print">
        <button
          type="button"
          className="btn btn-primary"
          disabled={!plainText.trim() || oversized}
          onClick={handleGenerate}
        >
          <QrCode size={16} aria-hidden="true" />
          Generate local QR preview
        </button>
        {dataUrl && (
          <>
            <a
              href={dataUrl}
              download="saathi-emergency-card.png"
              className="btn"
            >
              <Download size={16} aria-hidden="true" />
              Download PNG
            </a>
            <button type="button" className="btn" onClick={() => window.print()}>
              <Printer size={16} aria-hidden="true" />
              Print card
            </button>
          </>
        )}
      </div>

      {dataUrl && (
        <div className="qr-preview-box qr-print-area" style={{ marginTop: '0.85rem' }}>
          <img src={dataUrl} alt="Local emergency QR card" width={240} height={240} />
          <pre className="qr-plain-preview" style={{ maxWidth: '320px' }}>
            {plainText}
          </pre>
        </div>
      )}
    </section>
  );
}
