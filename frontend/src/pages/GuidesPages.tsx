import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Activity,
  ArrowUpRight,
  CloudLightning,
  Download,
  Flame,
  Mountain,
  Waves,
  Wind,
} from 'lucide-react';
import { api, describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { saveOfflineBundle } from '../features/offline/offlineStore';
import { SYNTHETIC_GUIDE, SYNTHETIC_HELPLINES } from '../fixtures/demoFixtures';
import { HAZARD_LABELS, LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { GuideContent, Hazard, HelplineEntry } from '../types/api';

const HAZARDS: Array<{ key: Hazard; icon: typeof Waves; summary: string }> = [
  { key: 'flood', icon: Waves, summary: 'Heavy rainfall, urban waterlogging, riverine overflow, and safe post-flood recovery.' },
  { key: 'cyclone', icon: Wind, summary: 'Coastal wind preparedness, securing loose items, evacuation timing, and shelter checklists.' },
  { key: 'earthquake', icon: Activity, summary: 'Drop, cover, and hold on; structural checks; gas shutoff; and aftershock readiness.' },
  { key: 'fire', icon: Flame, summary: 'Domestic fire and wildfire distinction, smoke safety, exits, and extinguisher awareness.' },
  { key: 'landslide', icon: Mountain, summary: 'Slope warning signs, monsoon travel caution, and early relocation planning.' },
  { key: 'severe_storm', icon: CloudLightning, summary: 'Lightning safety, high-wind shelter indoors, and power-outage preparations.' },
];

export function GuidesDirectoryPage() {
  const { lang, locationId } = useApp();
  return (
    <PageTransition>
      <PageHeader
        eyebrow="Reviewed public guidance"
        title="Disaster guides"
        subtitle={`Practical before, during, and after checklists grounded in reviewed sources for ${LOCATION_LABELS[lang][locationId]}.`}
        actions={
          <Link to="/offline" className="btn-outline">
            Manage offline copies
          </Link>
        }
      />

      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        <div className="divide-y divide-[#C9D0C8] border-b border-[#C9D0C8]">
          {HAZARDS.map(({ key, icon: Icon, summary }, i) => (
            <Link
              key={key}
              to={`/guides/${key}`}
              className="group py-8 grid grid-cols-1 md:grid-cols-12 gap-4 items-center hover:bg-[#E7E3DA]/45 transition-colors px-2 -mx-2 rounded-lg"
            >
              <span className="md:col-span-1 font-display font-semibold text-[15px] text-[#526762] tabular-nums">
                {String(i + 1).padStart(2, '0')}
              </span>
              <div className="md:col-span-4 flex items-center gap-3.5">
                <Icon size={22} strokeWidth={1.7} className="text-[#0E4F4A]" />
                <span className="font-display font-bold text-[clamp(22px,2.2vw,30px)] tracking-[-0.02em] text-[#0C302A] group-hover:text-[#0E4F4A]">
                  {HAZARD_LABELS[lang][key]}
                </span>
              </div>
              <p className="md:col-span-6 text-[#526762] text-[0.96rem]">{summary}</p>
              <span className="md:col-span-1 flex md:justify-end">
                <span className="w-9 h-9 rounded-full border border-[#C9D0C8] group-hover:border-[#0E4F4A] group-hover:bg-[#0E4F4A] group-hover:text-[#F1EEE8] flex items-center justify-center transition-colors">
                  <ArrowUpRight size={16} />
                </span>
              </span>
            </Link>
          ))}
        </div>
      </div>
    </PageTransition>
  );
}

export function GuideDetailPage() {
  const { hazard: paramHazard } = useParams<{ hazard: string }>();
  const validHazard: Hazard = HAZARDS.some((h) => h.key === paramHazard)
    ? (paramHazard as Hazard)
    : 'flood';
  const { lang, locationId, demoMode } = useApp();
  const [guide, setGuide] = useState<GuideContent | null>(null);
  const [helplines, setHelplines] = useState<HelplineEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setSavedMsg(null);
    if (demoMode) {
      setGuide({ ...SYNTHETIC_GUIDE, hazard: validHazard, locationId, lang, title: `${HAZARD_LABELS[lang][validHazard]} Preparedness Guide (Sample Fixture)` });
      setHelplines(SYNTHETIC_HELPLINES);
      setLoading(false);
      return;
    }
    Promise.all([api.getGuide(validHazard, locationId, lang), api.getHelplines(locationId, lang)])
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
  }, [validHazard, locationId, lang, demoMode]);

  function handleSaveOffline() {
    if (!guide || guide.withdrawn) return;
    saveOfflineBundle(guide, helplines);
    setSavedMsg('Saved this reviewed public guide for offline reading.');
  }

  return (
    <PageTransition>
      <PageHeader
        eyebrow={`Official guidance · ${LOCATION_LABELS[lang][locationId]}`}
        title={`${HAZARD_LABELS[lang][validHazard]} guide`}
        subtitle={guide?.summary ?? 'Reviewed preparedness steps, sources, and emergency directory.'}
        actions={
          <div className="flex flex-wrap gap-3">
            {guide && !guide.withdrawn && (
              <button type="button" onClick={handleSaveOffline} className="btn-outline">
                <Download size={15} />
                Save offline
              </button>
            )}
            <Link to="/plan/new" className="btn-teal">
              Build plan for this hazard
              <ArrowUpRight size={15} />
            </Link>
          </div>
        }
      />

      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-12">
        {savedMsg && (
          <p className="mb-6 bg-[#082F29] text-[#F1EEE8] px-5 py-3 rounded-lg text-[0.9rem]">
            {savedMsg}{' '}
            <Link to="/offline" className="underline">
              View offline library
            </Link>
          </p>
        )}
        {loading && <p className="text-[#526762]">Loading reviewed guide…</p>}
        {error && (
          <div className="bg-[#FDF2F2] border border-[#C84040]/40 text-[#9B1C1C] px-5 py-4 rounded-lg text-[0.92rem]">
            <p className="font-medium mb-1">Could not fetch live guide from backend.</p>
            <p>{error}</p>
            <p className="mt-2">
              <Link to="/offline" className="underline font-medium">
                Check saved offline guides
              </Link>
            </p>
          </div>
        )}
        {guide && !loading && (
          <article className="space-y-10">
            <div className="flex flex-wrap gap-4 text-[0.8rem] text-[#526762] pb-6 border-b border-[#C9D0C8]">
              <span>Revision: {guide.revision}</span>
              <span>Reviewed: {guide.reviewedOn}</span>
              <span>Language: {guide.contentLang ?? guide.lang}</span>
            </div>

            <div className="divide-y divide-[#C9D0C8]">
              {guide.sections.map((sec, idx) => (
                <section key={sec.id} className="py-8 grid grid-cols-1 md:grid-cols-12 gap-6">
                  <span className="md:col-span-1 font-display font-semibold text-[#526762] tabular-nums">
                    {String(idx + 1).padStart(2, '0')}
                  </span>
                  <h2 className="md:col-span-4 heading-md text-[#0C302A]">{sec.title}</h2>
                  <p className="md:col-span-7 text-[#526762] leading-relaxed">{sec.body}</p>
                </section>
              ))}
            </div>

            {guide.sources.length > 0 && (
              <section className="pt-8 border-t border-[#0C302A]">
                <h2 className="heading-md text-[#0C302A] mb-4">Verified sources</h2>
                <ul className="divide-y divide-[#C9D0C8]">
                  {guide.sources.map((src) => (
                    <li key={src.id} className="py-3.5 flex flex-wrap justify-between gap-3 text-[0.92rem]">
                      <span>
                        <strong>{src.publisher}</strong> — {src.title} ({src.section}, checked {src.checkedOn})
                      </span>
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[#0E4F4A] inline-flex items-center gap-1 underline underline-offset-4"
                      >
                        Source <ArrowUpRight size={13} />
                      </a>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </article>
        )}
      </div>
    </PageTransition>
  );
}
