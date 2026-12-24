import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Check, Plus, Trash2 } from 'lucide-react';
import { describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { HAZARD_LABELS, LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { Contact, Hazard, HouseholdDetails, LocationId } from '../types/api';

const STEPS = [
  'Location & hazard',
  'Household details',
  'Emergency contacts',
  'Communication',
  'Review & generate',
];

export function PlanWizardPage() {
  const { lang, locationId: defaultLoc, createPlan, user } = useApp();
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [title, setTitle] = useState('My Family Plan');
  const [locationId, setLocationId] = useState<LocationId>(defaultLoc);
  const [hazard, setHazard] = useState<Hazard>('flood');
  const [household, setHousehold] = useState<HouseholdDetails>({
    adults: 2,
    children: 1,
    olderAdults: 1,
    mobilitySupport: false,
    medicationReminder: true,
    pets: 0,
  });
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [meetingPoint, setMeetingPoint] = useState('');
  const [backupMeetingPoint, setBackupMeetingPoint] = useState('');
  const [checkIn, setCheckIn] = useState('Every 6 hours');
  const [channel, setChannel] = useState('sms');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function addContact(isPrimary: boolean) {
    setContacts((prev) => [
      ...prev,
      {
        name: '',
        role: isPrimary ? 'Primary contact' : 'Backup contact',
        relationship: '',
        phone: '',
        isPrimary,
      },
    ]);
  }

  async function handleGenerate() {
    if (!user) {
      navigate('/login');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await createPlan({
        title: title.trim() || 'My Family Plan',
        hazard,
        locationId,
        lang,
        household,
        contacts,
        meetingPoint: meetingPoint.trim(),
        backupMeetingPoint: backupMeetingPoint.trim(),
        checkIn: checkIn.trim(),
        channel: channel.trim() || 'sms',
      });
      navigate('/plan');
    } catch (err) {
      setError(describeApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <PageTransition>
      <PageHeader
        eyebrow="Five-step household builder"
        title="Build your family plan"
        subtitle="Create a personalized preparedness summary, supply checklist, contact directory, and printable A4 emergency sheet."
      />

      <div className="max-w-[1040px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        {!user && (
          <div className="mb-8 bg-[#FCF4E3] border border-[#D69B2B]/50 text-[#824E00] px-5 py-4 rounded-xl text-[0.92rem]">
            Sign in (or load a sample preview household) before saving your plan.{' '}
            <Link to="/login" className="underline font-medium">
              Go to sign in
            </Link>
          </div>
        )}

        {/* Stepper */}
        <ol className="flex flex-wrap gap-x-6 gap-y-3 pb-8 mb-10 border-b border-[#C9D0C8]">
          {STEPS.map((label, idx) => (
            <li key={label}>
              <button
                type="button"
                onClick={() => setStep(idx)}
                className={`inline-flex items-center gap-2 text-[0.86rem] cursor-pointer ${
                  idx === step
                    ? 'text-[#0E4F4A] font-semibold'
                    : idx < step
                    ? 'text-[#0C302A]'
                    : 'text-[#526762]'
                }`}
              >
                <span
                  className={`w-6 h-6 rounded-full inline-flex items-center justify-center text-[0.75rem] border ${
                    idx === step
                      ? 'bg-[#0E4F4A] text-[#F1EEE8] border-[#0E4F4A]'
                      : idx < step
                      ? 'bg-[#0C302A] text-[#F1EEE8] border-[#0C302A]'
                      : 'border-[#C9D0C8]'
                  }`}
                >
                  {idx < step ? <Check size={12} /> : idx + 1}
                </span>
                <span>{label}</span>
              </button>
            </li>
          ))}
        </ol>

        {/* Step Panels */}
        <div className="min-h-[300px] space-y-6">
          {step === 0 && (
            <div className="space-y-6 max-w-xl">
              <div>
                <label htmlFor="wiz-title" className="eyebrow block mb-1.5">Plan title</label>
                <input
                  id="wiz-title"
                  className="input-editorial"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                <div>
                  <label htmlFor="wiz-loc" className="eyebrow block mb-1.5">Location</label>
                  <select
                    id="wiz-loc"
                    className="input-box"
                    value={locationId}
                    onChange={(e) => setLocationId(e.target.value as LocationId)}
                  >
                    {(Object.keys(LOCATION_LABELS[lang]) as LocationId[]).map((id) => (
                      <option key={id} value={id}>{LOCATION_LABELS[lang][id]}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="wiz-hazard" className="eyebrow block mb-1.5">Disaster type</label>
                  <select
                    id="wiz-hazard"
                    className="input-box"
                    value={hazard}
                    onChange={(e) => setHazard(e.target.value as Hazard)}
                  >
                    {(Object.keys(HAZARD_LABELS[lang]) as Hazard[]).map((h) => (
                      <option key={h} value={h}>{HAZARD_LABELS[lang][h]}</option>
                    ))}
                  </select>
                </div>
              </div>
            </div>
          )}

          {step === 1 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 max-w-2xl">
              {(['adults', 'children', 'olderAdults', 'pets'] as const).map((field) => (
                <div key={field}>
                  <label htmlFor={`hh-${field}`} className="eyebrow block mb-1.5">
                    {field === 'olderAdults' ? 'Older adults' : field}
                  </label>
                  <input
                    id={`hh-${field}`}
                    type="number"
                    min={0}
                    max={30}
                    className="input-box"
                    value={household[field]}
                    onChange={(e) =>
                      setHousehold((prev) => ({
                        ...prev,
                        [field]: Math.max(0, Number(e.target.value) || 0),
                      }))
                    }
                  />
                </div>
              ))}
              <label className="flex items-center gap-3 py-3 border-b border-[#C9D0C8] cursor-pointer">
                <input
                  type="checkbox"
                  checked={household.mobilitySupport}
                  onChange={(e) =>
                    setHousehold((p) => ({ ...p, mobilitySupport: e.target.checked }))
                  }
                  className="w-4 h-4 accent-[#0E4F4A]"
                />
                <span>Mobility support needed</span>
              </label>
              <label className="flex items-center gap-3 py-3 border-b border-[#C9D0C8] cursor-pointer">
                <input
                  type="checkbox"
                  checked={household.medicationReminder}
                  onChange={(e) =>
                    setHousehold((p) => ({ ...p, medicationReminder: e.target.checked }))
                  }
                  className="w-4 h-4 accent-[#0E4F4A]"
                />
                <span>Daily medication reminders needed</span>
              </label>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-5">
              <p className="text-[#526762] text-[0.94rem] max-w-xl">
                Add one primary contact and at least one distinct backup contact with a
                separate phone number.
              </p>
              {contacts.map((c, idx) => (
                <div key={idx} className="grid grid-cols-1 sm:grid-cols-12 gap-3 pb-5 border-b border-[#C9D0C8] items-end">
                  <div className="sm:col-span-3">
                    <label className="eyebrow block mb-1">Name</label>
                    <input
                      className="input-box"
                      value={c.name}
                      onChange={(e) =>
                        setContacts((p) => p.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x)))
                      }
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <label className="eyebrow block mb-1">Relationship</label>
                    <input
                      className="input-box"
                      value={c.relationship ?? c.role}
                      onChange={(e) =>
                        setContacts((p) =>
                          p.map((x, i) =>
                            i === idx ? { ...x, relationship: e.target.value, role: e.target.value } : x
                          )
                        )
                      }
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <label className="eyebrow block mb-1">Phone</label>
                    <input
                      className="input-box"
                      type="tel"
                      value={c.phone}
                      onChange={(e) =>
                        setContacts((p) => p.map((x, i) => (i === idx ? { ...x, phone: e.target.value } : x)))
                      }
                    />
                  </div>
                  <div className="sm:col-span-2 flex items-center gap-2 pb-2">
                    <input
                      type="checkbox"
                      checked={c.isPrimary}
                      onChange={(e) =>
                        setContacts((p) => p.map((x, i) => (i === idx ? { ...x, isPrimary: e.target.checked } : x)))
                      }
                      className="w-4 h-4 accent-[#0E4F4A]"
                    />
                    <span className="text-[0.82rem]">Primary</span>
                  </div>
                  <div className="sm:col-span-1 flex justify-end pb-1">
                    <button
                      type="button"
                      onClick={() => setContacts((p) => p.filter((_, i) => i !== idx))}
                      className="p-2 text-[#9B1C1C] cursor-pointer"
                      aria-label="Remove contact"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              ))}
              <div className="flex flex-wrap gap-3">
                <button type="button" onClick={() => addContact(true)} className="btn-outline text-[0.88rem]">
                  <Plus size={15} /> Add primary contact
                </button>
                <button type="button" onClick={() => addContact(false)} className="btn-outline text-[0.88rem]">
                  <Plus size={15} /> Add backup contact
                </button>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 max-w-2xl">
              <div>
                <label htmlFor="wiz-mp" className="eyebrow block mb-1.5">Primary meeting point</label>
                <input
                  id="wiz-mp"
                  className="input-editorial"
                  placeholder="e.g. Community Hall Gate A"
                  value={meetingPoint}
                  onChange={(e) => setMeetingPoint(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="wiz-bmp" className="eyebrow block mb-1.5">Backup meeting point</label>
                <input
                  id="wiz-bmp"
                  className="input-editorial"
                  placeholder="Must be distinct from primary"
                  value={backupMeetingPoint}
                  onChange={(e) => setBackupMeetingPoint(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="wiz-checkin" className="eyebrow block mb-1.5">Check-in schedule</label>
                <input
                  id="wiz-checkin"
                  className="input-editorial"
                  value={checkIn}
                  onChange={(e) => setCheckIn(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="wiz-channel" className="eyebrow block mb-1.5">Communication channel</label>
                <select
                  id="wiz-channel"
                  className="input-box"
                  value={channel}
                  onChange={(e) => setChannel(e.target.value)}
                >
                  <option value="sms">SMS</option>
                  <option value="call">Phone call</option>
                  <option value="whatsapp">Messaging app</option>
                  <option value="other">Other</option>
                </select>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-4 max-w-2xl divide-y divide-[#C9D0C8] border-y border-[#C9D0C8]">
              <div className="py-4 flex justify-between"><span className="eyebrow">Title</span><strong>{title}</strong></div>
              <div className="py-4 flex justify-between"><span className="eyebrow">Hazard &amp; Location</span><span>{HAZARD_LABELS[lang][hazard]} • {LOCATION_LABELS[lang][locationId]}</span></div>
              <div className="py-4 flex justify-between"><span className="eyebrow">Household</span><span>{household.adults} adults, {household.children} children, {household.olderAdults} older adults, {household.pets} pets</span></div>
              <div className="py-4 flex justify-between"><span className="eyebrow">Contacts recorded</span><span>{contacts.length}</span></div>
              <div className="py-4 flex justify-between"><span className="eyebrow">Meeting points</span><span>{meetingPoint || '—'} / {backupMeetingPoint || '—'}</span></div>
            </div>
          )}
        </div>

        {error && (
          <p className="mt-6 text-[#9B1C1C] bg-[#FDF2F2] border border-[#C84040]/40 px-4 py-3 rounded-lg text-[0.9rem]" role="alert">
            {error}
          </p>
        )}

        <div className="mt-10 pt-6 border-t border-[#C9D0C8] flex flex-wrap justify-between gap-4">
          <button
            type="button"
            disabled={step === 0}
            onClick={() => setStep((s) => Math.max(0, s - 1))}
            className="btn-outline"
          >
            <ArrowLeft size={15} /> Back
          </button>
          {step < STEPS.length - 1 ? (
            <button
              type="button"
              onClick={() => setStep((s) => Math.min(STEPS.length - 1, s + 1))}
              className="btn-teal"
            >
              Continue <ArrowRight size={15} />
            </button>
          ) : (
            <button
              type="button"
              disabled={busy}
              onClick={handleGenerate}
              className="btn-teal"
            >
              {busy ? 'Generating plan…' : 'Generate family plan'}
              <Check size={16} />
            </button>
          )}
        </div>
      </div>
    </PageTransition>
  );
}
