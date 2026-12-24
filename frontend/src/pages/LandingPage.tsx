import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  CloudLightning,
  Flame,
  MapPin,
  Minus,
  Mountain,
  Plus,
  Waves,
  Wind,
} from 'lucide-react';
import heroMonsoon from '../assets/hero-monsoon.jpg';
import { Reveal } from '../components/MotionPrimitives';
import { LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { Hazard, LocationId } from '../types/api';

const HERO_GUIDES: Array<{ hazard: Hazard; label: string; icon: typeof Waves }> = [
  { hazard: 'flood', label: 'Flood', icon: Waves },
  { hazard: 'cyclone', label: 'Cyclone', icon: Wind },
  { hazard: 'earthquake', label: 'Earthquake', icon: Activity },
  { hazard: 'fire', label: 'Fire', icon: Flame },
  { hazard: 'landslide', label: 'Landslide', icon: Mountain },
  { hazard: 'severe_storm', label: 'Storm', icon: CloudLightning },
];

const CHANGE_SCENARIOS = [
  {
    num: '01',
    title: 'The network goes down',
    body: 'When mobile towers lose power during heavy rain, normal SMS and calls may stall. Rehearse how your household checks in without relying on a single signal.',
    link: '/practice/stress-test',
    cta: 'Test your network fallback',
  },
  {
    num: '02',
    title: 'A contact is unavailable',
    body: 'Your primary contact could be travelling, underground, or out of battery. Confirm a distinct named backup contact with a separate phone number ahead of time.',
    link: '/contacts',
    cta: 'Review emergency contacts',
  },
  {
    num: '03',
    title: 'A meeting place changes',
    body: 'Waterlogging or debris can block your usual landmark. Record a genuinely distinct alternate meeting point so nobody walks toward an unsafe road.',
    link: '/plan',
    cta: 'Update meeting points',
  },
];

const SUGGESTED_QUESTIONS = [
  'How should a family of four prepare before a cyclone warning?',
  'What documents belong in a waterproof emergency pouch?',
  'How do I tell if a forwarded flood evacuation message is official?',
];

const TOOL_DIRECTORY = [
  {
    num: '01',
    title: 'Emergency checklist',
    desc: 'Track essential supplies and household preparation tasks with honest progress.',
    to: '/checklist',
    tag: 'Plan',
  },
  {
    num: '02',
    title: 'Family emergency plan',
    desc: 'Build a five-step household plan with contacts, meeting points, and A4 print export.',
    to: '/plan/new',
    tag: 'Core',
  },
  {
    num: '03',
    title: 'Disaster simulation',
    desc: 'Step through branching fictional scenarios to practise calm decisions together.',
    to: '/practice/simulation',
    tag: 'Practice',
  },
  {
    num: '04',
    title: 'Emergency kit scanner',
    desc: 'Photograph your kit to suggest visible checklist items with manual confirmation.',
    to: '/tools/kit-scanner',
    tag: 'Vision',
  },
  {
    num: '05',
    title: 'Misinformation checker',
    desc: 'Compare forwarded messages against reviewed guidance and official sources.',
    to: '/tools/misinformation',
    tag: 'Verify',
  },
  {
    num: '06',
    title: 'Emergency QR card',
    desc: 'Generate a minimal printable personal card locally in your browser.',
    to: '/tools/qr-card',
    tag: 'Offline',
  },
  {
    num: '07',
    title: 'Budget planner',
    desc: 'Prioritize missing supply purchases from actual entered prices and exact INR math.',
    to: '/tools/budget',
    tag: 'Maintain',
  },
  {
    num: '08',
    title: 'Expiry tracker',
    desc: 'Review overdue, today, next-30-day, and missing supply dates in Asia/Kolkata time.',
    to: '/tools/expiry',
    tag: 'Maintain',
  },
  {
    num: '09',
    title: 'Document simplifier',
    desc: 'Summarize uploaded PDF advisories with page references and authenticity warnings.',
    to: '/tools/document-simplifier',
    tag: 'Verify',
  },
];

export function LandingPage() {
  const { lang, locationId, setLocationId } = useApp();
  const navigate = useNavigate();
  const reduced = useReducedMotion();
  const [openAccordion, setOpenAccordion] = useState<string>('01');
  const [question, setQuestion] = useState('');

  function submitQuestion(raw?: string) {
    const q = (raw ?? question).trim();
    if (!q) {
      navigate('/assistant');
      return;
    }
    navigate(`/assistant?q=${encodeURIComponent(q)}`);
  }

  return (
    <div className="bg-[#F1EEE8]">
      {/* SECTION B — Editorial Masthead & Oversized Headline */}
      <section className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 pt-5 pb-3 lg:pt-6 lg:pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-3">
          <div className="inline-flex items-center gap-2 text-[0.82rem] text-[#526762]">
            <MapPin size={14} strokeWidth={1.6} className="text-[#0E4F4A]" aria-hidden="true" />
            <label htmlFor="landing-location" className="sr-only">
              Select location
            </label>
            <select
              id="landing-location"
              value={locationId}
              onChange={(e) => setLocationId(e.target.value as LocationId)}
              className="bg-transparent border-0 text-[#0C302A] font-medium focus:outline-none cursor-pointer pr-1"
            >
              {(Object.keys(LOCATION_LABELS[lang]) as LocationId[]).map((id) => (
                <option key={id} value={id}>
                  {LOCATION_LABELS[lang][id]}
                </option>
              ))}
            </select>
          </div>
          <span className="eyebrow">Family preparedness guide</span>
        </div>

        <motion.div
          initial={reduced ? false : { opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
          className="py-1"
        >
          <h1 className="prepared-wordmark">PREPARED</h1>
        </motion.div>
      </section>

      {/* SECTION C — Full-Width Cinematic Hero */}
      <section className="relative w-full overflow-hidden bg-[#082F29] min-h-[560px] lg:min-h-[680px] flex items-end lg:items-center">
        <motion.img
          src={heroMonsoon}
          alt="Determined Indian woman wearing an ochre-yellow raincoat standing calmly in deep teal monsoon rain"
          initial={reduced ? false : { scale: 1.04 }}
          animate={{ scale: 1 }}
          transition={{ duration: 1.15, ease: [0.22, 1, 0.36, 1] }}
          className="absolute inset-0 w-full h-full object-cover object-[50%_22%]"
        />
        {/* Subtle edge overlays only where cream text needs high contrast; center face stays crisp */}
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-gradient-to-r from-[#082F29]/82 via-[#082F29]/15 to-[#082F29]/78"
        />
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-gradient-to-t from-[#082F29]/75 via-transparent to-[#082F29]/18 lg:hidden"
        />

        <div className="relative z-10 w-full max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-14 lg:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-6 items-end lg:items-center">
          {/* Left hero copy */}
          <div className="lg:col-span-5 text-[#F1EEE8]">
            <p className="eyebrow-light mb-3">Plan ahead</p>
            <h2 className="hero-subhead mb-5">
              For the people
              <br />
              <span className="font-semibold text-[#F1EEE8]/92">you love.</span>
            </h2>
            <p className="text-[#F1EEE8]/90 text-[clamp(16px,1.08vw,18px)] leading-[1.6] max-w-sm mb-8">
              Make a plan together, gather supplies and practise what to do if things
              change.
            </p>
            <Link to="/plan/new" className="btn-cream">
              Build my plan
              <ArrowUpRight size={17} strokeWidth={1.7} aria-hidden="true" />
            </Link>
          </div>

          {/* Open center breathing space for the portrait */}
          <div className="hidden lg:block lg:col-span-3" aria-hidden="true" />

          {/* Right hero guide pills */}
          <div className="lg:col-span-4 lg:justify-self-end w-full lg:max-w-[330px] text-[#F1EEE8]">
            <p className="eyebrow-light mb-4">Explore a guide</p>
            <div className="grid grid-cols-2 gap-2.5">
              {HERO_GUIDES.map(({ hazard, label, icon: Icon }) => (
                <Link
                  key={hazard}
                  to={`/guides/${hazard}`}
                  className="btn-outline-light justify-start px-4 py-2.5"
                >
                  <Icon size={15} strokeWidth={1.6} aria-hidden="true" />
                  <span>{label}</span>
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* SECTION D — Family Preparedness Accordion */}
      <section className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-20 lg:py-28">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-start">
          <Reveal className="lg:col-span-5">
            <p className="eyebrow mb-3">Family rehearsal</p>
            <h2 className="heading-xl text-[#0C302A] mb-5">
              What if the
              <br />
              <span className="text-[#0E4F4A]">plan changes?</span>
            </h2>
            <p className="text-[#526762] text-[clamp(15px,1vw,17px)] leading-[1.6] max-w-md mb-8">
              Checking off a kit is only the beginning. Run a quiet, fictional family
              walkthrough to discover missing backup contacts, offline check-ins, and
              alternate meeting points — without turning preparedness into a score.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link to="/practice" className="btn-teal">
                Start a drill
                <ArrowUpRight size={16} strokeWidth={1.7} aria-hidden="true" />
              </Link>
              <Link to="/practice/memory" className="btn-outline">
                Try memory challenge
              </Link>
            </div>
          </Reveal>

          <Reveal delay={0.08} className="lg:col-span-7 border-t border-[#C9D0C8]">
            {CHANGE_SCENARIOS.map((item) => {
              const isOpen = openAccordion === item.num;
              return (
                <div key={item.num} className="border-b border-[#C9D0C8]">
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setOpenAccordion(isOpen ? '' : item.num)}
                    className="w-full py-7 flex items-center justify-between gap-6 text-left cursor-pointer group"
                  >
                    <div className="flex items-baseline gap-6 sm:gap-9">
                      <span className="font-display font-semibold text-[15px] text-[#526762] tabular-nums">
                        {item.num}
                      </span>
                      <span className="font-display font-bold text-[clamp(20px,2vw,26px)] tracking-[-0.02em] text-[#0C302A] group-hover:text-[#0E4F4A] transition-colors leading-[1.25]">
                        {item.title}
                      </span>
                    </div>
                    <span className="shrink-0 w-9 h-9 rounded-full border border-[#C9D0C8] flex items-center justify-center text-[#0E4F4A] group-hover:border-[#0E4F4A] transition-colors">
                      {isOpen ? <Minus size={15} /> : <Plus size={15} />}
                    </span>
                  </button>
                  <AnimatePresence initial={false}>
                    {isOpen && (
                      <motion.div
                        initial={reduced ? false : { opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: 'auto' }}
                        exit={reduced ? undefined : { opacity: 0, height: 0 }}
                        transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                        className="overflow-hidden"
                      >
                        <div className="pb-7 pl-11 sm:pl-[4.25rem] max-w-xl">
                          <p className="text-[#526762] mb-4">{item.body}</p>
                          <Link
                            to={item.link}
                            className="inline-flex items-center gap-1.5 text-[0.9rem] font-medium text-[#0E4F4A] border-b border-[#0E4F4A]/40 hover:border-[#0E4F4A] pb-0.5"
                          >
                            {item.cta}
                            <ArrowRight size={14} />
                          </Link>
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              );
            })}
          </Reveal>
        </div>
      </section>

      {/* SECTION E — Deep Teal AI Assistant Feature */}
      <section className="bg-[#082F29] text-[#F1EEE8] on-dark py-24 lg:py-32">
        <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10">
          <Reveal>
            <p className="eyebrow-light mb-3">Evidence-grounded assistant</p>
            <h2 className="font-display font-extrabold text-[clamp(40px,5.5vw,76px)] leading-[1.02] tracking-[-0.035em] mb-5">
              Ask Saathi.
            </h2>
            <p className="text-[#F1EEE8]/82 max-w-xl text-[clamp(16px,1.05vw,18px)] leading-[1.6] mb-10">
              Ask practical questions about floods, cyclones, first aid, or documents in
              English, Hindi, or Telugu. Answers cite reviewed sources and never invent
              citations or replace emergency authorities.
            </p>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitQuestion();
              }}
              className="flex items-end gap-4 border-b border-[#F1EEE8]/35 focus-within:border-[#F1EEE8] transition-colors pb-2 max-w-3xl"
            >
              <label htmlFor="landing-ask-input" className="sr-only">
                Ask Saathi a preparedness question
              </label>
              <input
                id="landing-ask-input"
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask how to prepare for monsoon flooding in your district…"
                className="flex-1 bg-transparent border-0 text-[#F1EEE8] placeholder:text-[#F1EEE8]/45 text-[1.08rem] sm:text-[1.2rem] py-2 focus:outline-none"
              />
              <button
                type="submit"
                aria-label="Open AI assistant with question"
                className="shrink-0 w-12 h-12 rounded-full bg-[#F1EEE8] text-[#082F29] hover:bg-white inline-flex items-center justify-center transition-transform hover:scale-105 cursor-pointer"
              >
                <ArrowRight size={20} strokeWidth={1.7} />
              </button>
            </form>

            <div className="mt-7 flex flex-wrap gap-2.5">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => submitQuestion(q)}
                  className="text-left text-[0.83rem] text-[#F1EEE8]/85 border border-[#F1EEE8]/25 hover:border-[#F1EEE8]/70 hover:bg-[#F1EEE8]/8 rounded-full px-4 py-2 transition-colors cursor-pointer"
                >
                  {q}
                </button>
              ))}
            </div>
          </Reveal>
        </div>
      </section>

      {/* SECTION F — Preparedness Tools Editorial Directory */}
      <section className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-20 lg:py-28">
        <Reveal className="flex flex-col md:flex-row md:items-end md:justify-between gap-6 pb-10 border-b border-[#0C302A]">
          <div>
            <p className="eyebrow mb-2.5">Toolkit directory</p>
            <h2 className="heading-lg text-[#0C302A]">
              Nine clear tools for <span className="text-[#0E4F4A]">real readiness.</span>
            </h2>
          </div>
          <p className="text-[#526762] max-w-sm text-[15px] leading-[1.6]">
            Every tool is built to clarify facts, respect privacy, and work cleanly across
            mobile and desktop screens.
          </p>
        </Reveal>

        <div className="divide-y divide-[#C9D0C8] border-b border-[#C9D0C8]">
          {TOOL_DIRECTORY.map((tool, i) => (
            <Reveal key={tool.num} delay={Math.min(i * 0.03, 0.24)}>
              <Link
                to={tool.to}
                className="group py-6 sm:py-7 grid grid-cols-1 md:grid-cols-12 gap-3 md:gap-6 items-center hover:bg-[#E7E3DA]/45 transition-colors px-2 -mx-2 rounded-lg"
              >
                <span className="md:col-span-1 font-display font-semibold text-[15px] text-[#526762] tabular-nums">
                  {tool.num}
                </span>
                <span className="md:col-span-4 font-display font-bold text-[clamp(20px,1.7vw,24px)] tracking-[-0.015em] text-[#0C302A] group-hover:text-[#0E4F4A] transition-colors">
                  {tool.title}
                </span>
                <span className="md:col-span-5 text-[15px] leading-[1.55] text-[#526762]">
                  {tool.desc}
                </span>
                <span className="md:col-span-2 flex items-center md:justify-end gap-3">
                  <span className="eyebrow">{tool.tag}</span>
                  <span className="w-8 h-8 rounded-full border border-[#C9D0C8] group-hover:border-[#0E4F4A] group-hover:bg-[#0E4F4A] group-hover:text-[#F1EEE8] flex items-center justify-center transition-colors">
                    <ArrowUpRight size={15} strokeWidth={1.6} />
                  </span>
                </span>
              </Link>
            </Reveal>
          ))}
        </div>
      </section>
    </div>
  );
}
