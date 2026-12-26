import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  MapPin,
  Plus,
  Save,
  Trash2,
  Users,
} from 'lucide-react';
import { HAZARD_LABELS, LOCATION_LABELS } from '../i18n/messages';
import { getHouseholdTotal, toHouseholdObject, type Contact, type Hazard, type Lang, type LocationId, type PlanInput } from '../types/api';

interface PlanEditorProps {
  input: PlanInput;
  version: number;
  lang: Lang;
  focusTarget?: 'contacts' | 'place' | null;
  saving: boolean;
  errorMsg: string | null;
  statusMsg: string | null;
  onSave: (nextInput: PlanInput, confirmReset?: boolean) => Promise<void>;
  onCancel: () => void;
}

export function PlanEditor({
  input,
  version,
  lang,
  focusTarget,
  saving,
  errorMsg,
  statusMsg,
  onSave,
  onCancel,
}: PlanEditorProps) {
  const [draft, setDraft] = useState<PlanInput>(() => structuredClone(input));
  const [hazardWarningAccepted, setHazardWarningAccepted] = useState(false);

  useEffect(() => {
    setDraft(structuredClone(input));
    setHazardWarningAccepted(false);
  }, [input.hazard, version]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (focusTarget === 'contacts') {
      document.getElementById('plan-contacts-section')?.focus();
    } else if (focusTarget === 'place') {
      document.getElementById('plan-meeting-point')?.focus();
    }
  }, [focusTarget]);

  const hazardChanged = draft.hazard !== input.hazard;

  function updateContact(index: number, patch: Partial<Contact>) {
    setDraft((prev) => ({
      ...prev,
      contacts: prev.contacts.map((c, i) => (i === index ? { ...c, ...patch } : c)),
    }));
  }

  function addContact() {
    setDraft((prev) => ({
      ...prev,
      contacts: [
        ...prev.contacts,
        { name: '', role: 'Backup contact', phone: '', isPrimary: false },
      ],
    }));
  }

  function removeContact(index: number) {
    setDraft((prev) => ({
      ...prev,
      contacts: prev.contacts.filter((_, i) => i !== index),
    }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (hazardChanged && !hazardWarningAccepted) return;
    await onSave(draft, hazardChanged && hazardWarningAccepted);
  }

  return (
    <form onSubmit={handleSubmit} className="card" data-testid="plan-editor">
      <div className="card-header">
        <div>
          <h3 className="card-title">Edit household plan (v{version})</h3>
          <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
            Review changes carefully before saving. All existing plan fields are preserved on
            update.
          </p>
        </div>
        <button type="button" className="btn btn-sm" onClick={onCancel}>
          Close editor
        </button>
      </div>

      <div className="field-grid" style={{ marginBottom: '0.85rem' }}>
        <div className="field">
          <label htmlFor="plan-hazard">Hazard</label>
          <select
            id="plan-hazard"
            value={draft.hazard}
            onChange={(e) => {
              setDraft((prev) => ({ ...prev, hazard: e.target.value as Hazard }));
              setHazardWarningAccepted(false);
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
          <label htmlFor="plan-location">District / coverage</label>
          <select
            id="plan-location"
            value={draft.locationId}
            onChange={(e) =>
              setDraft((prev) => ({ ...prev, locationId: e.target.value as LocationId }))
            }
          >
            {(Object.keys(LOCATION_LABELS[lang]) as LocationId[]).map((loc) => (
              <option key={loc} value={loc}>
                {LOCATION_LABELS[lang][loc]}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="plan-household">Household size</label>
          <input
            id="plan-household"
            type="number"
            min={1}
            max={50}
            value={getHouseholdTotal(draft.household)}
            onChange={(e) => {
              const total = Math.max(1, Number(e.target.value) || 1);
              const existing = toHouseholdObject(draft.household);
              setDraft((prev) => ({
                ...prev,
                household: {
                  ...existing,
                  adults: Math.max(1, total - existing.children - existing.olderAdults),
                },
              }));
            }}
          />
        </div>
        <div className="field">
          <label htmlFor="plan-channel">Primary check-in channel</label>
          <input
            id="plan-channel"
            type="text"
            value={draft.channel}
            onChange={(e) => setDraft((prev) => ({ ...prev, channel: e.target.value }))}
          />
        </div>
        <div className="field">
          <label htmlFor="plan-checkin">Check-in schedule</label>
          <input
            id="plan-checkin"
            type="text"
            value={draft.checkIn}
            onChange={(e) => setDraft((prev) => ({ ...prev, checkIn: e.target.value }))}
          />
        </div>
      </div>

      {hazardChanged && (
        <label className="checkbox-row" style={{ marginBottom: '0.85rem', borderColor: 'var(--amber-border)', background: 'var(--amber-bg)' }}>
          <input
            type="checkbox"
            checked={hazardWarningAccepted}
            onChange={(e) => setHazardWarningAccepted(e.target.checked)}
          />
          <span className="small" style={{ color: 'var(--amber-text)' }}>
            Changing the hazard replaces checklist supply items and may clear obsolete
            inventory rows. I confirm this hazard change.
          </span>
        </label>
      )}

      {/* Meeting points */}
      <fieldset style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', padding: '0.75rem', marginBottom: '0.85rem' }}>
        <legend style={{ fontWeight: 700, color: 'var(--teal-900)', padding: '0 0.35rem' }}>
          <MapPin size={15} aria-hidden="true" /> Meeting points (kept private)
        </legend>
        <div className="field-grid">
          <div className="field">
            <label htmlFor="plan-meeting-point">Primary meeting point</label>
            <input
              id="plan-meeting-point"
              type="text"
              value={draft.meetingPoint}
              onChange={(e) => setDraft((prev) => ({ ...prev, meetingPoint: e.target.value }))}
            />
          </div>
          <div className="field">
            <label htmlFor="plan-backup-point">Backup / alternate meeting point</label>
            <input
              id="plan-backup-point"
              type="text"
              value={draft.backupMeetingPoint}
              onChange={(e) =>
                setDraft((prev) => ({ ...prev, backupMeetingPoint: e.target.value }))
              }
            />
          </div>
        </div>
      </fieldset>

      {/* Contacts */}
      <fieldset
        id="plan-contacts-section"
        tabIndex={-1}
        style={{ border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', padding: '0.75rem', marginBottom: '0.85rem' }}
      >
        <legend style={{ fontWeight: 700, color: 'var(--teal-900)', padding: '0 0.35rem' }}>
          <Users size={15} aria-hidden="true" /> Household contacts
        </legend>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
          {draft.contacts.map((contact, idx) => (
            <div
              key={idx}
              style={{
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '0.65rem',
                background: 'var(--teal-50)',
              }}
            >
              <div className="field-grid">
                <div className="field">
                  <label htmlFor={`contact-name-${idx}`}>Name</label>
                  <input
                    id={`contact-name-${idx}`}
                    type="text"
                    value={contact.name}
                    onChange={(e) => updateContact(idx, { name: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label htmlFor={`contact-role-${idx}`}>Role</label>
                  <input
                    id={`contact-role-${idx}`}
                    type="text"
                    value={contact.role}
                    onChange={(e) => updateContact(idx, { role: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label htmlFor={`contact-phone-${idx}`}>Phone</label>
                  <input
                    id={`contact-phone-${idx}`}
                    type="tel"
                    value={contact.phone}
                    onChange={(e) => updateContact(idx, { phone: e.target.value })}
                  />
                </div>
              </div>
              <div className="btn-row" style={{ marginTop: '0.5rem', justifyContent: 'space-between' }}>
                <label className="checkbox-row" style={{ padding: '0.25rem 0.5rem' }}>
                  <input
                    type="checkbox"
                    checked={contact.isPrimary}
                    onChange={(e) => updateContact(idx, { isPrimary: e.target.checked })}
                  />
                  <span className="small">Primary contact</span>
                </label>
                <button
                  type="button"
                  className="btn btn-sm btn-danger"
                  onClick={() => removeContact(idx)}
                >
                  <Trash2 size={14} aria-hidden="true" />
                  Remove
                </button>
              </div>
            </div>
          ))}
        </div>
        <button
          type="button"
          className="btn btn-sm"
          style={{ marginTop: '0.65rem' }}
          onClick={addContact}
        >
          <Plus size={14} aria-hidden="true" />
          Add contact
        </button>
      </fieldset>

      {errorMsg && (
        <div className="notice notice-danger small" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}
      {statusMsg && (
        <div className="notice notice-success small" role="status">
          <CheckCircle2 size={16} aria-hidden="true" />
          <span>{statusMsg}</span>
        </div>
      )}

      <div className="btn-row">
        <button
          type="submit"
          className="btn btn-primary"
          disabled={saving || (hazardChanged && !hazardWarningAccepted)}
        >
          <Save size={16} aria-hidden="true" />
          {saving ? 'Saving…' : 'Review & save plan'}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
