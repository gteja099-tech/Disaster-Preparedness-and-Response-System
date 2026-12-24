import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Copy,
  Mic,
  MicOff,
  Phone,
  RefreshCw,
  Square,
  Trash2,
  Volume2,
} from 'lucide-react';
import { api, describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import { PageHeader } from '../components/PageHeader';
import { HAZARD_LABELS, LANG_LOCALE, LOCATION_LABELS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { ChatResponseMode, Hazard, Lang, LocationId, Source } from '../types/api';

interface SpeechRecInstance {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: ((e: { results: ArrayLike<{ 0: { transcript: string } }> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
}

type SpeechRecCtor = new () => SpeechRecInstance;

function getSpeechRec(): SpeechRecCtor | null {
  if (typeof window === 'undefined') return null;
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecCtor;
    webkitSpeechRecognition?: SpeechRecCtor;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

const SUGGESTIONS = [
  'How can my family prepare for floods?',
  'What should go in a cyclone emergency go-bag?',
  'What should we do immediately during an earthquake?',
  'How do I verify a forwarded evacuation message?',
];

interface Message {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  mode?: ChatResponseMode;
  sources?: Source[];
  notice?: string;
  contentLang?: Lang;
}

const MODE_BADGES: Record<ChatResponseMode, { label: string; style: string }> = {
  generated: { label: 'Generated from reviewed sources', style: 'bg-[#0E4F4A] text-[#F1EEE8]' },
  extractive: { label: 'Extractive source match', style: 'bg-[#E7E3DA] text-[#0C302A]' },
  insufficient: { label: 'Insufficient evidence', style: 'bg-[#FCF4E3] text-[#824E00] border border-[#D69B2B]/50' },
  urgent: { label: 'Urgent — contact authorities', style: 'bg-[#FDF2F2] text-[#9B1C1C] border border-[#C84040]/50' },
};

export function AssistantPage() {
  const { lang, setLang, locationId, setLocationId } = useApp();
  const [searchParams] = useSearchParams();
  const recRef = useRef<SpeechRecInstance | null>(null);

  const [hazard, setHazard] = useState<Hazard>('flood');
  const [question, setQuestion] = useState(searchParams.get('q') ?? '');
  const [allowCloud, setAllowCloud] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedQuestion, setLastFailedQuestion] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Voice
  const recSupported = getSpeechRec() !== null;
  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;
  const [voiceOptIn, setVoiceOptIn] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
    return () => {
      recRef.current?.abort();
      if (ttsSupported) window.speechSynthesis.cancel();
    };
  }, [ttsSupported]);

  async function ask(raw: string) {
    const trimmed = raw.trim();
    if (!trimmed) return;
    setBusy(true);
    setError(null);
    setLastFailedQuestion(null);
    const userMsg: Message = { id: `u-${Date.now()}`, role: 'user', text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion('');

    try {
      const res = await api.chat({
        question: trimmed,
        hazard,
        locationId,
        lang,
        allowCloud,
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: res.answer,
          mode: res.mode ?? 'generated',
          sources: res.sources ?? [],
          notice: res.notice,
          contentLang: res.contentLang,
        },
      ]);
    } catch (err) {
      setError(describeApiError(err));
      setLastFailedQuestion(trimmed);
    } finally {
      setBusy(false);
    }
  }

  function startMic() {
    const Ctor = getSpeechRec();
    if (!Ctor || !voiceOptIn) return;
    const rec = new Ctor();
    rec.lang = LANG_LOCALE[lang];
    rec.interimResults = true;
    rec.continuous = false;
    rec.onresult = (e) => {
      const parts: string[] = [];
      for (let i = 0; i < e.results.length; i++) parts.push(e.results[i][0].transcript);
      setQuestion(parts.join(' ').trim());
    };
    rec.onerror = (e) => {
      setListening(false);
      setVoiceNote(
        e.error === 'not-allowed'
          ? 'Microphone permission denied. Type your question below.'
          : `Voice recognition stopped (${e.error}).`
      );
    };
    rec.onend = () => setListening(false);
    recRef.current = rec;
    try {
      rec.start();
      setListening(true);
      setVoiceNote(`Listening in ${LANG_LOCALE[lang]} — review text before sending.`);
    } catch {
      setListening(false);
    }
  }

  function speakText(text: string, contentLang?: Lang) {
    if (!ttsSupported) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = LANG_LOCALE[contentLang ?? lang];
    u.onend = () => setSpeaking(false);
    u.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(u);
  }

  async function copyText(id: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1600);
    } catch {
      // ignore clipboard restriction
    }
  }

  return (
    <PageTransition>
      <PageHeader
        eyebrow="Evidence-grounded conversation"
        title="Ask Saathi"
        subtitle="Questions are answered strictly from reviewed preparedness sources. Never rely on an AI response during an immediate life-safety emergency."
        actions={
          <Link
            to="/alerts#emergency"
            className="inline-flex items-center gap-1.5 rounded-full bg-[#FDF2F2] border border-[#C84040]/50 text-[#9B1C1C] px-4 py-2 text-[0.86rem] font-medium"
          >
            <Phone size={14} /> Immediate help: 112
          </Link>
        }
      />

      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-8">
        {/* Controls strip */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-5 pb-7 border-b border-[#C9D0C8]">
          <div>
            <label htmlFor="ai-loc" className="eyebrow block mb-1.5">Location</label>
            <select
              id="ai-loc"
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
            <label htmlFor="ai-hazard" className="eyebrow block mb-1.5">Hazard</label>
            <select
              id="ai-hazard"
              className="input-box"
              value={hazard}
              onChange={(e) => setHazard(e.target.value as Hazard)}
            >
              {(Object.keys(HAZARD_LABELS[lang]) as Hazard[]).map((h) => (
                <option key={h} value={h}>{HAZARD_LABELS[lang][h]}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="ai-lang" className="eyebrow block mb-1.5">Language</label>
            <select
              id="ai-lang"
              className="input-box"
              value={lang}
              onChange={(e) => setLang(e.target.value as Lang)}
            >
              <option value="en">English (en-IN)</option>
              <option value="hi">हिन्दी (hi-IN)</option>
              <option value="te">తెలుగు (te-IN)</option>
            </select>
          </div>
        </div>

        {/* Consent & Voice opt-in */}
        <div className="flex flex-col sm:flex-row gap-4 sm:gap-8 text-[0.86rem] text-[#526762]">
          <label className="flex items-start gap-2.5 cursor-pointer">
            <input
              type="checkbox"
              checked={allowCloud}
              onChange={(e) => setAllowCloud(e.target.checked)}
              className="w-4 h-4 mt-0.5 accent-[#0E4F4A]"
            />
            <span>
              Allow cloud AI model if local generation is unavailable (leave unchecked for
              local-only / extractive answers).
            </span>
          </label>
          {recSupported && (
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                checked={voiceOptIn}
                onChange={(e) => {
                  setVoiceOptIn(e.target.checked);
                  if (!e.target.checked && listening) recRef.current?.stop();
                }}
                className="w-4 h-4 mt-0.5 accent-[#0E4F4A]"
              />
              <span>Opt in to push-to-talk (browser may send audio externally).</span>
            </label>
          )}
        </div>

        {/* Conversation stream */}
        <div className="min-h-[260px] space-y-6 py-4" aria-live="polite">
          {messages.length === 0 ? (
            <div className="py-8">
              <p className="eyebrow mb-4">Suggested Questions</p>
              <div className="flex flex-wrap gap-2.5">
                {SUGGESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => ask(q)}
                    className="btn-outline text-[0.86rem]"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`border-b border-[#C9D0C8] pb-6 ${
                  m.role === 'user' ? 'text-[#0C302A]' : ''
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <span className="eyebrow">
                    {m.role === 'user' ? 'You asked' : 'Saathi response'}
                  </span>
                  <div className="flex items-center gap-2">
                    {m.mode && (
                      <span className={`text-[0.72rem] font-medium px-2.5 py-0.5 rounded-full ${MODE_BADGES[m.mode].style}`}>
                        {MODE_BADGES[m.mode].label}
                      </span>
                    )}
                    {m.role === 'assistant' && (
                      <>
                        <button
                          type="button"
                          onClick={() => copyText(m.id, m.text)}
                          className="p-1.5 text-[#526762] hover:text-[#0E4F4A] cursor-pointer"
                          aria-label="Copy response"
                        >
                          {copiedId === m.id ? <Check size={14} /> : <Copy size={14} />}
                        </button>
                        {ttsSupported && (
                          <button
                            type="button"
                            onClick={() => speakText(m.text, m.contentLang)}
                            className="p-1.5 text-[#526762] hover:text-[#0E4F4A] cursor-pointer"
                            aria-label="Read response aloud"
                          >
                            <Volume2 size={14} />
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>
                <p
                  className={
                    m.role === 'user'
                      ? 'font-display font-bold text-[22px] tracking-[-0.015em] text-[#0C302A]'
                      : 'text-[#0C302A] text-[16px] leading-[1.65] whitespace-pre-wrap prose-measure'
                  }
                >
                  {m.text}
                </p>
                {m.notice && <p className="text-[0.82rem] text-[#526762] mt-2">{m.notice}</p>}
                {m.sources && m.sources.length > 0 && (
                  <details className="mt-4 text-[0.86rem] text-[#526762]">
                    <summary className="cursor-pointer font-medium text-[#0E4F4A]">
                      Verified references ({m.sources.length})
                    </summary>
                    <ul className="mt-2 space-y-1.5 pl-4">
                      {m.sources.map((s) => (
                        <li key={s.id}>
                          <strong>{s.publisher}</strong> — {s.title} ({s.section}, {s.checkedOn}){' '}
                          <a href={s.url} target="_blank" rel="noopener noreferrer" className="underline text-[#0E4F4A]">
                            Original
                          </a>
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            ))
          )}
          {busy && <p className="text-[#526762] text-[0.94rem]">Consulting reviewed guidance…</p>}
        </div>

        {speaking && (
          <button
            type="button"
            onClick={() => {
              window.speechSynthesis.cancel();
              setSpeaking(false);
            }}
            className="btn-outline text-[0.85rem]"
          >
            <Square size={13} /> Stop read-aloud
          </button>
        )}

        {voiceNote && <p className="text-[0.85rem] text-[#526762]">{voiceNote}</p>}

        {error && (
          <div className="bg-[#FDF2F2] border border-[#C84040]/40 text-[#9B1C1C] px-5 py-4 rounded-xl text-[0.9rem] flex flex-wrap items-center justify-between gap-3" role="alert">
            <span className="inline-flex items-center gap-2">
              <AlertTriangle size={16} />
              {error}
            </span>
            {lastFailedQuestion && (
              <button
                type="button"
                onClick={() => ask(lastFailedQuestion)}
                className="btn-outline border-[#C84040] text-[#9B1C1C] text-[0.82rem] py-1 px-3"
              >
                <RefreshCw size={13} /> Retry
              </button>
            )}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(question);
          }}
          className="pt-6 border-t border-[#0C302A] flex flex-col sm:flex-row gap-4 items-stretch sm:items-end"
        >
          <div className="flex-1">
            <label htmlFor="ai-composer" className="eyebrow block mb-1.5">
              Your question
            </label>
            <input
              id="ai-composer"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Type or dictate a preparedness question…"
              className="input-editorial text-[1.08rem]"
            />
          </div>
          <div className="flex items-center gap-2.5 shrink-0">
            {recSupported && (
              <button
                type="button"
                disabled={!voiceOptIn}
                onClick={() => (listening ? recRef.current?.stop() : startMic())}
                className="btn-outline"
                aria-label={listening ? 'Stop microphone' : 'Start push-to-talk'}
              >
                {listening ? <MicOff size={16} /> : <Mic size={16} />}
                {listening ? 'Stop' : 'Speak'}
              </button>
            )}
            <button type="submit" disabled={busy || !question.trim()} className="btn-teal">
              Ask <ArrowRight size={15} />
            </button>
            {messages.length > 0 && (
              <button
                type="button"
                onClick={() => {
                  setMessages([]);
                  setError(null);
                }}
                className="btn-outline px-3"
                aria-label="Clear conversation"
                title="Clear conversation"
              >
                <Trash2 size={15} />
              </button>
            )}
          </div>
        </form>
      </div>
    </PageTransition>
  );
}
