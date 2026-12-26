import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  Download,
  MapPin,
  Plus,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import {
  NoticeBanner,
  NumberStepper,
  ProgressBar,
} from '../components/ui/SaathiUI';
import { useApp } from '../services/appContext';
import type { Contact, Hazard, HouseholdDetails, LocationId, Plan } from '../types/api';
import { DISASTER_BY_HAZARD, DISASTER_LIST, LOCATION_LIST } from '../utils/disasterMeta';
import { buildSelfContainedPlanHtml, triggerHtmlDownload } from '../utils/planExport';

const STEP_LABELS = [
  'Location',
  'Disaster',
  'Household',
  'Contacts & meeting',
  'Review',
];

export function PlanWizardPage() {
  const { lang, locationId: defaultLoc, createPlan, user } = useApp();
  const navigate = useNavigate();

  const [step, setStep] = useState(0); // 0..4 input steps, 5 = success state
  const [title, setTitle] = useState('');
  const [locationId, setLocationId] = useState<LocationId>(defaultLoc);
  const [hazard, setHazard] = useState<Hazard>('flood');
  const [household, setHousehold] = useState<HouseholdDetails>({
    adults: 2,
    children: 0,
    olderAdults: 0,
    mobilitySupport: false,
    medicationReminder: false,
    pets: 0,
  });
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [meetingPoint, setMeetingPoint] = useState('');
  const [backupMeetingPoint, setBackupMeetingPoint] = useState('');
  const [checkIn, setCheckIn] = useState('Every 6 hours');
  const [channel, setChannel] = useState('sms');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdPlan, setCreatedPlan] = useState<Plan | null>(null);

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

  function validateContactsStep(): string | null {
    for (let i = 0; i < contacts.length; i++) {
      const c = contacts[i];
      if (!c.name.trim()) return `Please enter a name for contact ${i + 1}, or remove it.`;
      if (!c.phone.trim()) return `Please enter a phone number for ${c.name.trim()}.`;
    }
    return null;
  }

  function handleNext() {
    setError(null);
    if (step === 3) {
      const contactErr = validateContactsStep();
      if (contactErr) {
        setError(contactErr);
        return;
      }
    }
    setStep((s) => Math.min(4, s + 1));
  }

  async function handleGenerate() {
    if (!user) {
      navigate('/login');
      return;
    }
    const contactErr = validateContactsStep();
    if (contactErr) {
      setStep(3);
      setError(contactErr);
      return;
    }
    setBusy(true);
    setError(null);
    const defaultTitle = `${DISASTER_BY_HAZARD[hazard].shortTitle[lang]} Family Plan`;
    try {
      const plan = await createPlan({
        title: title.trim() || defaultTitle,
        hazard,
        locationId,
        lang,
        household: {
          ...household,
          adults: Math.max(1, household.adults),
        },
        contacts: contacts.map((c) => ({
          ...c,
          name: c.name.trim(),
          phone: c.phone.trim(),
          role: (c.role || c.relationship || (c.isPrimary ? 'Primary contact' : 'Backup contact')).trim(),
        })),
        meetingPoint: meetingPoint.trim(),
        backupMeetingPoint: backupMeetingPoint.trim(),
        checkIn: checkIn.trim() || 'Every 6 hours',
        channel: channel.trim() || 'sms',
      });
      setCreatedPlan(plan);
      setStep(5);
    } catch (err) {
      setError(describeApiError(err));
    } finally {
      setBusy(false);
    }
  }

  // STEP 6 — Success State (only after real API confirms creation)
  if (step === 5 && createdPlan) {
    return (
      <PageTransition>
        <div className="max-w-[760px] mx-auto px-4 sm:px-6 py-14 lg:py-20">
          <div className="bg-white border border-[#DCE2DC] rounded-3xl p-8 sm:p-10 text-center shadow-[0_6px_24px_rgba(12,48,42,0.06)] space-y-6">
            <span className="w-16 h-16 rounded-full bg-[#E6F2ED] text-[#0E4F4A] flex items-center justify-center mx-auto">
              <CheckCircle2 size={34} aria-hidden="true" />
            </span>
            <div>
              <h1 className="heading-xl text-[#0C302A]">Your family plan is ready.</h1>
              <p className="text-[16.5px] text-[#526762] mt-2 max-w-md mx-auto">
                We created <strong>{createdPlan.title || createdPlan.input.title}</strong> with{' '}
                <strong>{createdPlan.totalCount}</strong> checklist items tailored to your household.
              </p>
            </div>
            <div className="flex flex-col sm:flex-row flex-wrap justify-center gap-3 pt-2">
              <Link to="/plan" className="btn-teal">
                View my plan
                <ArrowRight size={16} aria-hidden="true" />
              </Link>
              <Link to="/checklist" className="btn-outline">
                Start my checklist
              </Link>
              <button
                type="button"
                className="btn-outline"
                onClick={() => {
                  const html = buildSelfContainedPlanHtml(createdPlan, {
                    includePrivateDetails: false,
                  });
                  triggerHtmlDownload(`saathi-${createdPlan.input.hazard}-plan.html`, html);
                }}
              >
                <Download size={16} aria-hidden="true" />
                Download my plan
              </button>
            </div>
          </div>
        </div>
      </PageTransition>
    );
  }

  const totalPeople = household.adults + household.children + household.olderAdults;
  const selectedLoc = LOCATION_LIST.find((l) => l.id === locationId) ?? LOCATION_LIST[0];
  const selectedDisaster = DISASTER_BY_HAZARD[hazard];

  return (
    <PageTransition>
      <div className="max-w-[880px] mx-auto px-4 sm:px-6 py-10 lg:py-14">
        {/* Clean progress header */}
        <div className="mb-8 space-y-4">
          <div className="flex items-center justify-between gap-4">
            <span className="eyebrow">
              Step {step + 1} of {STEP_LABELS.length} · {STEP_LABELS[step]}
            </span>
            <Link to="/dashboard" className="text-[14px] text-[#526762] hover:text-[#0C302A]">
              Cancel
            </Link>
          </div>
          <ProgressBar value={step + 1} max={STEP_LABELS.length} />
        </div>

        {!user && (
          <div className="mb-6">
            <NoticeBanner
              tone="warning"
              title="Sign in to save your plan"
              action={
                <Link to="/login" className="btn-outline text-[14px] py-1.5 px-4 min-h-[38px]">
                  Sign in
                </Link>
              }
            >
              You can walk through the steps now, then sign in before saving your private family plan.
            </NoticeBanner>
          </div>
        )}

        <div className="bg-white border border-[#DCE2DC] rounded-3xl p-6 sm:p-9 shadow-[0_4px_20px_rgba(12,48,42,0.05)]">
          {/* STEP 1 — Location */}
          {step === 0 && (
            <div className="space-y-6">
              <div>
                <h1 className="heading-xl text-[#0C302A]">Where do you live?</h1>
                <p className="text-[16px] text-[#526762] mt-1.5">
                  We use this to include the right local safety guidance and emergency numbers.
                </p>
              </div>
              <div className="space-y-3">
                {LOCATION_LIST.map((loc) => {
                  const selected = loc.id === locationId;
                  return (
                    <button
                      key={loc.id}
                      type="button"
                      onClick={() => setLocationId(loc.id)}
                      className={`w-full text-left p-5 rounded-2xl border-2 transition-all flex items-start gap-4 cursor-pointer ${
                        selected
                          ? 'border-[#0E4F4A] bg-[#E6F2ED]'
                          : 'border-[#DCE2DC] bg-white hover:border-[#0E4F4A]/50'
                      }`}
                    >
                      <span
                        className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                          selected ? 'bg-[#0E4F4A] text-white' : 'bg-[#F1EEE8] text-[#0E4F4A]'
                        }`}
                      >
                        <MapPin size={19} aria-hidden="true" />
                      </span>
                      <div className="flex-1 min-w-0">
                        <p className="font-display font-bold text-[18px] text-[#0C302A]">
                          {loc.name[lang]}{' '}
                          <span className="font-sans font-normal text-[15px] text-[#526762]">
                            — {loc.region[lang]}
                          </span>
                        </p>
                        <p className="text-[14.5px] text-[#526762] mt-0.5">{loc.desc[lang]}</p>
                      </div>
                      {selected && (
                        <CheckCircle2 size={22} className="text-[#0E4F4A] shrink-0 mt-1" aria-hidden="true" />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* STEP 2 — Disaster */}
          {step === 1 && (
            <div className="space-y-6">
              <div>
                <h1 className="heading-xl text-[#0C302A]">What are you preparing for?</h1>
                <p className="text-[16px] text-[#526762] mt-1.5">
                  Choose the main disaster for this plan. You can always create additional plans later.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                {DISASTER_LIST.map((item) => {
                  const Icon = item.icon;
                  const selected = item.hazard === hazard;
                  return (
                    <button
                      key={item.hazard}
                      type="button"
                      onClick={() => setHazard(item.hazard)}
                      className={`text-left p-5 rounded-2xl border-2 transition-all flex items-start gap-3.5 cursor-pointer ${
                        selected
                          ? 'border-[#0E4F4A] bg-[#E6F2ED]'
                          : 'border-[#DCE2DC] bg-white hover:border-[#0E4F4A]/50'
                      }`}
                    >
                      <span
                        className="w-11 h-11 rounded-xl flex items-center justify-center shrink-0 border"
                        style={{
                          backgroundColor: item.tintBg,
                          color: item.tintInk,
                          borderColor: item.tintBorder,
                        }}
                      >
                        <Icon size={21} aria-hidden="true" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="font-display font-bold text-[17.5px] text-[#0C302A]">
                          {item.shortTitle[lang]}
                        </p>
                        <p className="text-[13.5px] text-[#526762] mt-0.5 leading-[1.45]">
                          {item.summary[lang]}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* STEP 3 — Household */}
          {step === 2 && (
            <div className="space-y-6">
              <div>
                <h1 className="heading-xl text-[#0C302A]">Tell us about your household</h1>
                <p className="text-[16px] text-[#526762] mt-1.5">
                  This helps us adjust water, food, and special preparation reminders for your family.
                </p>
              </div>

              <div className="space-y-3">
                <NumberStepper
                  id="hh-adults"
                  label="Adults"
                  hint="Ages 18 to 59"
                  min={1}
                  value={household.adults}
                  onChange={(v) => setHousehold((p) => ({ ...p, adults: v }))}
                />
                <NumberStepper
                  id="hh-children"
                  label="Children"
                  hint="Under age 18"
                  min={0}
                  value={household.children}
                  onChange={(v) => setHousehold((p) => ({ ...p, children: v }))}
                />
                <NumberStepper
                  id="hh-older"
                  label="Older adults"
                  hint="Ages 60 and above"
                  min={0}
                  value={household.olderAdults}
                  onChange={(v) => setHousehold((p) => ({ ...p, olderAdults: v }))}
                />
                <NumberStepper
                  id="hh-pets"
                  label="Pets"
                  hint="Animals that need food, water, or carriers"
                  min={0}
                  value={household.pets}
                  onChange={(v) => setHousehold((p) => ({ ...p, pets: v }))}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={household.mobilitySupport}
                    onChange={(e) => setHousehold((p) => ({ ...p, mobilitySupport: e.target.checked }))}
                  />
                  <span>
                    <strong className="block text-[#0C302A]">Mobility support needed</strong>
                    <span className="text-[13.5px] text-[#526762]">
                      Adds accessible route &amp; mobility aid reminders.
                    </span>
                  </span>
                </label>
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={household.medicationReminder}
                    onChange={(e) => setHousehold((p) => ({ ...p, medicationReminder: e.target.checked }))}
                  />
                  <span>
                    <strong className="block text-[#0C302A]">Daily medication needed</strong>
                    <span className="text-[13.5px] text-[#526762]">
                      Adds a reminder to keep prescriptions waterproof.
                    </span>
                  </span>
                </label>
              </div>
            </div>
          )}

          {/* STEP 4 — Stay Connected */}
          {step === 3 && (
            <div className="space-y-6">
              <div>
                <h1 className="heading-xl text-[#0C302A]">How will your family stay connected?</h1>
                <p className="text-[16px] text-[#526762] mt-1.5">
                  Save who to call and where to meet if mobile networks go down or you get separated.
                </p>
              </div>

              <NoticeBanner tone="info">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck size={16} className="text-[#0E4F4A] shrink-0" aria-hidden="true" />
                  Contacts and meeting points stay private to your account and are never sent to AI.
                </span>
              </NoticeBanner>

              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-display font-bold text-[18px] text-[#0C302A]">
                    Emergency contacts
                  </h2>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => addContact(true)}
                      className="btn-outline text-[14px] py-1.5 px-3.5 min-h-[38px]"
                    >
                      <Plus size={15} /> Primary contact
                    </button>
                    <button
                      type="button"
                      onClick={() => addContact(false)}
                      className="btn-outline text-[14px] py-1.5 px-3.5 min-h-[38px]"
                    >
                      <Plus size={15} /> Backup contact
                    </button>
                  </div>
                </div>

                {contacts.length === 0 ? (
                  <p className="text-[14.5px] text-[#526762] bg-[#F8F8F6] border border-dashed border-[#C9D0C8] rounded-xl px-4 py-4">
                    No contacts added yet. We recommend one main contact and one backup person (for example, a relative in another area).
                  </p>
                ) : (
                  contacts.map((c, idx) => (
                    <div
                      key={idx}
                      className="p-4 rounded-xl bg-[#F8F8F6] border border-[#DCE2DC] space-y-3"
                    >
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <div className="field">
                          <label htmlFor={`wiz-c-name-${idx}`}>Name</label>
                          <input
                            id={`wiz-c-name-${idx}`}
                            value={c.name}
                            placeholder="e.g. Asha Rao"
                            onChange={(e) =>
                              setContacts((p) => p.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x)))
                            }
                          />
                        </div>
                        <div className="field">
                          <label htmlFor={`wiz-c-role-${idx}`}>Relation / role</label>
                          <input
                            id={`wiz-c-role-${idx}`}
                            value={c.relationship ?? c.role}
                            placeholder="e.g. Sister"
                            onChange={(e) =>
                              setContacts((p) =>
                                p.map((x, i) =>
                                  i === idx ? { ...x, relationship: e.target.value, role: e.target.value } : x
                                )
                              )
                            }
                          />
                        </div>
                        <div className="field">
                          <label htmlFor={`wiz-c-phone-${idx}`}>Phone number</label>
                          <input
                            id={`wiz-c-phone-${idx}`}
                            type="tel"
                            value={c.phone}
                            placeholder="e.g. 9876543210"
                            onChange={(e) =>
                              setContacts((p) => p.map((x, i) => (i === idx ? { ...x, phone: e.target.value } : x)))
                            }
                          />
                        </div>
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <label className="inline-flex items-center gap-2 text-[14px] text-[#0C302A] cursor-pointer">
                          <input
                            type="checkbox"
                            checked={c.isPrimary}
                            onChange={(e) =>
                              setContacts((p) => p.map((x, i) => (i === idx ? { ...x, isPrimary: e.target.checked } : x)))
                            }
                            className="w-4 h-4 accent-[#0E4F4A]"
                          />
                          Primary contact
                        </label>
                        <button
                          type="button"
                          onClick={() => setContacts((p) => p.filter((_, i) => i !== idx))}
                          className="inline-flex items-center gap-1 text-[13.5px] font-medium text-[#B42318] hover:underline cursor-pointer"
                        >
                          <Trash2 size={14} /> Remove
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                <div className="field">
                  <label htmlFor="wiz-mp">Main meeting point</label>
                  <input
                    id="wiz-mp"
                    placeholder="e.g. Community Hall Gate A"
                    value={meetingPoint}
                    onChange={(e) => setMeetingPoint(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="wiz-bmp">Alternative meeting point</label>
                  <input
                    id="wiz-bmp"
                    placeholder="A different safe landmark"
                    value={backupMeetingPoint}
                    onChange={(e) => setBackupMeetingPoint(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="wiz-channel">Preferred way to check in</label>
                  <select
                    id="wiz-channel"
                    value={channel}
                    onChange={(e) => setChannel(e.target.value)}
                  >
                    <option value="sms">SMS text message (works best on low signal)</option>
                    <option value="call">Phone call</option>
                    <option value="whatsapp">Messaging app</option>
                    <option value="other">Other agreed method</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="wiz-checkin">How often to check in</label>
                  <input
                    id="wiz-checkin"
                    value={checkIn}
                    onChange={(e) => setCheckIn(e.target.value)}
                    placeholder="e.g. Every 6 hours"
                  />
                </div>
              </div>
            </div>
          )}

          {/* STEP 5 — Review */}
          {step === 4 && (
            <div className="space-y-6">
              <div>
                <h1 className="heading-xl text-[#0C302A]">Review your information</h1>
                <p className="text-[16px] text-[#526762] mt-1.5">
                  Everything looks good? Give your plan a name and create it.
                </p>
              </div>

              <div className="field">
                <label htmlFor="wiz-title">Plan name (optional)</label>
                <input
                  id="wiz-title"
                  placeholder={`${selectedDisaster.shortTitle[lang]} Family Plan`}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>

              <div className="divide-y divide-[#ECEFE9] border border-[#DCE2DC] rounded-2xl overflow-hidden bg-[#F8F8F6]">
                {[
                  {
                    label: 'Location',
                    value: `${selectedLoc.name[lang]} (${selectedLoc.region[lang]})`,
                    editStep: 0,
                  },
                  {
                    label: 'Disaster',
                    value: selectedDisaster.shortTitle[lang],
                    editStep: 1,
                  },
                  {
                    label: 'Household',
                    value: `${totalPeople} ${totalPeople === 1 ? 'person' : 'people'} (${household.adults} ${household.adults === 1 ? 'adult' : 'adults'}, ${household.children} ${household.children === 1 ? 'child' : 'children'}, ${household.olderAdults} ${household.olderAdults === 1 ? 'older adult' : 'older adults'}, ${household.pets} ${household.pets === 1 ? 'pet' : 'pets'})`,
                    editStep: 2,
                  },
                  {
                    label: 'Contacts & meeting points',
                    value: `${contacts.length} contact(s) · Meeting: ${meetingPoint || 'Not set'} · Backup: ${backupMeetingPoint || 'Not set'}`,
                    editStep: 3,
                  },
                ].map((row) => (
                  <div
                    key={row.label}
                    className="px-5 py-4 flex items-center justify-between gap-4"
                  >
                    <div className="min-w-0">
                      <p className="text-[13px] font-semibold text-[#526762]">{row.label}</p>
                      <p className="text-[15.5px] font-medium text-[#0C302A] mt-0.5">
                        {row.value}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setStep(row.editStep)}
                      className="text-[14px] font-semibold text-[#0E4F4A] hover:underline shrink-0 cursor-pointer"
                    >
                      Edit
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {error && (
            <div className="mt-6">
              <NoticeBanner tone="danger">{error}</NoticeBanner>
            </div>
          )}

          {/* Wizard footer controls */}
          <div className="mt-8 pt-6 border-t border-[#ECEFE9] flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              disabled={step === 0 || busy}
              onClick={() => {
                setError(null);
                setStep((s) => Math.max(0, s - 1));
              }}
              className="btn-outline"
            >
              <ArrowLeft size={16} aria-hidden="true" />
              Back
            </button>

            {step < 4 ? (
              <button type="button" onClick={handleNext} className="btn-teal">
                Continue
                <ArrowRight size={16} aria-hidden="true" />
              </button>
            ) : (
              <button
                type="button"
                disabled={busy}
                onClick={handleGenerate}
                className="btn-teal"
              >
                {busy ? 'Creating your plan…' : 'Create my emergency plan'}
                <Check size={17} aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      </div>
    </PageTransition>
  );
}
