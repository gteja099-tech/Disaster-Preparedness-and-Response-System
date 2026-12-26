import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowRight,
  BookmarkCheck,
  ClipboardList,
  Compass,
  Download,
  ExternalLink,
  HeartPulse,
  MapPin,
  MessageSquare,
  Phone,
  ShieldCheck,
} from 'lucide-react';
import { api, describeApiError } from '../api/client';
import { DisasterArtwork } from '../components/home/DisasterArtwork';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import {
  EmergencyStrip,
  LoadingState,
  NoticeBanner,
  SegmentedTabs,
  StatusPill,
} from '../components/ui/SaathiUI';
import { saveOfflineBundle } from '../features/offline/offlineStore';
import { SYNTHETIC_GUIDE, SYNTHETIC_HELPLINES } from '../fixtures/demoFixtures';
import { LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { GuideContent, Hazard, HelplineEntry, LocationId } from '../types/api';
import { DISASTER_BY_HAZARD, DISASTER_LIST, LOCATION_LIST } from '../utils/disasterMeta';

type GuideTab = 'before' | 'during' | 'after' | 'more';

function splitIntoSteps(body: string): string[] {
  const cleaned = body.trim();
  if (!cleaned) return [];
  const parts = cleaned
    .split(/(?<=[.!?])\s+(?=[A-Z0-9\u0900-\u097F\u0C00-\u0C7F])/)
    .map((s) => s.trim())
    .filter(Boolean);
  return parts.length > 0 ? parts : [cleaned];
}

export function GuidesDirectoryPage() {
  const { lang, locationId, setLocationId } = useApp();

  return (
    <PageTransition>
      <PageHeader
        eyebrow="Safety guides"
        title="Which disaster are you preparing for?"
        subtitle={`Simple, reviewed before, during, and after safety steps for ${LOCATION_LABELS[lang][locationId]}. No sign-in required.`}
        actions={
          <Link to="/offline" className="btn-outline">
            <BookmarkCheck size={16} aria-hidden="true" />
            Saved offline guides
          </Link>
        }
      />

      <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 text-[15px] text-[#526762]">
            <MapPin size={17} className="text-[#0E4F4A]" aria-hidden="true" />
            <label htmlFor="guides-loc-select" className="font-medium text-[#0C302A]">
              Showing guidance for:
            </label>
            <select
              id="guides-loc-select"
              value={locationId}
              onChange={(e) => setLocationId(e.target.value as LocationId)}
              className="bg-white border border-[#C9D0C8] rounded-full px-3.5 py-2 text-[14.5px] font-medium text-[#0C302A] cursor-pointer"
            >
              {LOCATION_LIST.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name[lang]} ({loc.region[lang]})
                </option>
              ))}
            </select>
          </div>
          <Link to="/alerts" className="text-[14.5px] font-semibold text-[#B42318] hover:underline inline-flex items-center gap-1.5">
            <Phone size={15} aria-hidden="true" /> Need urgent help? Call 112
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {DISASTER_LIST.map((item) => (
              <Link
                key={item.hazard}
                to={`/guides/${item.hazard}`}
                className="group bg-white border border-[#DCE2DC] hover:border-[#0E4F4A] rounded-2xl p-6 shadow-[0_1px_2px_rgba(12,48,42,0.04)] hover:shadow-[0_8px_24px_rgba(12,48,42,0.08)] transition-all flex flex-col justify-between gap-5"
              >
                <div>
                  <span
                    className="w-14 h-14 rounded-2xl flex items-center justify-center border mb-4"
                    style={{
                      backgroundColor: item.tintBg,
                      borderColor: item.tintBorder,
                    }}
                  >
                    <DisasterArtwork hazard={item.hazard} size={40} />
                  </span>
                  <h2 className="font-display font-bold text-[21px] text-[#0C302A] group-hover:text-[#0E4F4A] transition-colors">
                    {item.guideTitle[lang]}
                  </h2>
                  <p className="text-[15.5px] text-[#526762] mt-1.5 leading-[1.55]">
                    {item.summary[lang]}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1.5 text-[14.5px] font-semibold text-[#0E4F4A]">
                  Read guide <ArrowRight size={15} className="transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                </span>
              </Link>
          ))}
        </div>

        <EmergencyStrip compact />
      </div>
    </PageTransition>
  );
}

export function GuideDetailPage() {
  const { hazard: paramHazard } = useParams<{ hazard: string }>();
  const validHazard: Hazard = DISASTER_LIST.some((h) => h.hazard === paramHazard)
    ? (paramHazard as Hazard)
    : 'flood';
  const meta = DISASTER_BY_HAZARD[validHazard];
  const HeroIcon = meta.icon;

  const { lang, locationId, demoMode, setSelectedHazard } = useApp();
  const [guide, setGuide] = useState<GuideContent | null>(null);
  const [helplines, setHelplines] = useState<HelplineEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<GuideTab>('before');

  useEffect(() => {
    setSelectedHazard(validHazard);
    setActiveTab('before');
  }, [validHazard, setSelectedHazard]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setSavedMsg(null);
    if (demoMode) {
      setGuide({
        ...SYNTHETIC_GUIDE,
        hazard: validHazard,
        locationId,
        lang,
        title: `${meta.guideTitle[lang]} (Sample Preview)`,
      });
      setHelplines(SYNTHETIC_HELPLINES);
      setLoading(false);
      return;
    }
    Promise.all([
      api.getGuide(validHazard, locationId, lang),
      api.getHelplines(locationId, lang),
    ])
      .then(([g, h]) => {
        if (!active) return;
        setGuide(g);
        setHelplines(h.items);
      })
      .catch((err) => {
        if (!active) return;
        setError(describeApiError(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [validHazard, locationId, lang, demoMode, meta.guideTitle]);

  function handleSaveOffline() {
    if (!guide || guide.withdrawn) return;
    saveOfflineBundle(guide, helplines);
    setSavedMsg('Saved this guide so you can read it even without internet.');
  }

  const groupedSections = useMemo(() => {
    const sections = guide?.sections ?? [];
    return {
      before: sections.filter((s) => s.phase === 'before'),
      during: sections.filter((s) => s.phase === 'during'),
      after: sections.filter((s) => s.phase === 'after'),
      more: sections.filter(
        (s) => s.phase === 'evacuation' || s.phase === 'first_aid' || !s.phase || s.phase === 'general'
      ),
    };
  }, [guide]);

  const tabMeta: Array<{ id: GuideTab; label: string; subtitle: string }> = [
    { id: 'before', label: 'Before', subtitle: 'Prepare in advance' },
    { id: 'during', label: 'During', subtitle: 'Immediate precautions' },
    { id: 'after', label: 'After', subtitle: 'Recovery precautions' },
    ...(groupedSections.more.length > 0
      ? [{ id: 'more' as GuideTab, label: 'Evacuation & first aid', subtitle: 'Additional safety guidance' }]
      : []),
  ];

  const currentSections = groupedSections[activeTab];

  return (
    <PageTransition>
      <PageHeader
        eyebrow={`Safety guide · ${LOCATION_LABELS[lang][locationId]}`}
        title={meta.guideTitle[lang]}
        subtitle={meta.summary[lang]}
        actions={
          <div className="flex flex-wrap gap-2.5">
            {guide && !guide.withdrawn && (
              <button type="button" onClick={handleSaveOffline} className="btn-outline">
                <Download size={16} aria-hidden="true" />
                Save guide offline
              </button>
            )}
            <Link to="/plan/new" className="btn-teal">
              <ClipboardList size={16} aria-hidden="true" />
              Create a plan for this disaster
            </Link>
          </div>
        }
      />

      <div className="max-w-[1040px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-8">
        <EmergencyStrip compact />

        {savedMsg && (
          <NoticeBanner
            tone="success"
            action={
              <Link to="/offline" className="text-[14px] font-semibold text-[#0E4F4A] underline">
                Open saved guides
              </Link>
            }
          >
            {savedMsg}
          </NoticeBanner>
        )}

        {loading && <LoadingState message="Loading reviewed safety guide…" />}

        {error && (
          <NoticeBanner
            tone="danger"
            title="Could not load this guide right now"
            action={
              <Link to="/offline" className="btn-outline text-[14px]">
                Saved offline guides
              </Link>
            }
          >
            {error}
          </NoticeBanner>
        )}

        {guide && !loading && (
          <div className="space-y-8">
            {/* Guide status pills */}
            <div className="flex flex-wrap items-center gap-2.5">
              <StatusPill tone="success" icon={<ShieldCheck size={14} />}>
                Reviewed sources ({guide.sources.length})
              </StatusPill>
              <StatusPill tone="neutral">Updated {guide.reviewedOn}</StatusPill>
              {guide.contentLang && guide.contentLang !== lang && (
                <StatusPill tone="warning">
                  Showing verified English version (translation pending review)
                </StatusPill>
              )}
              <Link
                to={`/assistant?q=${encodeURIComponent(`How should my family prepare for ${meta.shortTitle.en.toLowerCase()}?`)}`}
                className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-[#0E4F4A] hover:underline ml-auto"
              >
                <MessageSquare size={15} aria-hidden="true" />
                Ask Saathi a question
              </Link>
            </div>

            {/* Clean Before / During / After Tabs */}
            <div className="space-y-5">
              <SegmentedTabs
                tabs={tabMeta.map((t) => ({ id: t.id, label: t.label }))}
                activeId={activeTab}
                onChange={setActiveTab}
                ariaLabel="Safety guide stages"
              />

              <div
                role="tabpanel"
                className="bg-white border border-[#DCE2DC] rounded-2xl p-6 sm:p-8 shadow-[0_2px_10px_rgba(12,48,42,0.04)] space-y-6"
              >
                <div className="flex items-center gap-3 pb-4 border-b border-[#ECEFE9]">
                  <span
                    className="w-11 h-11 rounded-xl flex items-center justify-center border shrink-0"
                    style={{
                      backgroundColor: meta.tintBg,
                      color: meta.tintInk,
                      borderColor: meta.tintBorder,
                    }}
                  >
                    <HeroIcon size={21} aria-hidden="true" />
                  </span>
                  <div>
                    <h2 className="heading-md text-[#0C302A]">
                      {tabMeta.find((t) => t.id === activeTab)?.label}
                    </h2>
                    <p className="text-[14.5px] text-[#526762]">
                      {tabMeta.find((t) => t.id === activeTab)?.subtitle}
                    </p>
                  </div>
                </div>

                {currentSections.length === 0 ? (
                  <p className="text-[#526762]">
                    No additional steps listed under this tab. Check the other tabs or official sources below.
                  </p>
                ) : (
                  <div className="space-y-6">
                    {currentSections.map((sec) => {
                      const steps = splitIntoSteps(sec.body);
                      return (
                        <div key={sec.id} className="space-y-3">
                          {currentSections.length > 1 && (
                            <h3 className="inline-flex items-center gap-2 font-display font-bold text-[18px] text-[#0C302A]">
                              {sec.phase === 'first_aid' ? (
                                <HeartPulse size={18} className="text-[#0E4F4A]" aria-hidden="true" />
                              ) : (
                                <Compass size={18} className="text-[#0E4F4A]" aria-hidden="true" />
                              )}
                              {sec.title}
                            </h3>
                          )}
                          <ol className="space-y-3 list-none p-0 m-0">
                            {steps.map((step, i) => (
                              <li
                                key={`${sec.id}-${i}`}
                                className="flex items-start gap-3.5 p-4 rounded-xl bg-[#F8F8F6] border border-[#E5EAE5]"
                              >
                                <span className="w-7 h-7 rounded-full bg-[#E6F2ED] text-[#0E4F4A] font-display font-bold text-[13.5px] flex items-center justify-center shrink-0 mt-0.5 tabular-nums">
                                  {i + 1}
                                </span>
                                <p className="text-[16px] leading-[1.6] text-[#0C302A]">
                                  {step}
                                </p>
                              </li>
                            ))}
                          </ol>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            {/* Verified sources */}
            {guide.sources.length > 0 && (
              <section id="official-sources" className="bg-white border border-[#DCE2DC] rounded-2xl p-6 sm:p-7">
                <h2 className="heading-md text-[#0C302A] mb-1">Official sources</h2>
                <p className="text-[14.5px] text-[#526762] mb-4">
                  Every step in this guide comes from the reviewed publications below.
                </p>
                <ul className="divide-y divide-[#ECEFE9]">
                  {guide.sources.map((src) => (
                    <li
                      key={src.id}
                      className="py-3.5 flex flex-wrap items-center justify-between gap-3 text-[15px]"
                    >
                      <div className="min-w-0">
                        <p className="font-semibold text-[#0C302A]">{src.publisher}</p>
                        <p className="text-[14px] text-[#526762]">
                          {src.title} · Checked {src.checkedOn}
                        </p>
                      </div>
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-[14px] font-semibold text-[#0E4F4A] hover:underline shrink-0"
                      >
                        View source <ExternalLink size={14} aria-hidden="true" />
                      </a>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {/* Switch to another disaster */}
            <section className="pt-2">
              <p className="text-[14.5px] font-semibold text-[#526762] mb-3">
                Explore other safety guides
              </p>
              <div className="flex flex-wrap gap-2">
                {DISASTER_LIST.filter((d) => d.hazard !== validHazard).map((d) => {
                  const Icon = d.icon;
                  return (
                    <Link
                      key={d.hazard}
                      to={`/guides/${d.hazard}`}
                      className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-white border border-[#DCE2DC] hover:border-[#0E4F4A] text-[14.5px] font-medium text-[#0C302A] transition-colors"
                    >
                      <Icon size={15} className="text-[#0E4F4A]" aria-hidden="true" />
                      {d.shortTitle[lang]}
                    </Link>
                  );
                })}
              </div>
            </section>
          </div>
        )}
      </div>
    </PageTransition>
  );
}
