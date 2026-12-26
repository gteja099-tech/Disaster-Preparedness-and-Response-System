import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  ArrowRight,
  Check,
  Copy,
  ExternalLink,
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
import { NoticeBanner, StatusPill } from '../components/ui/SaathiUI';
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
  'Help me prepare for a cyclone.',
  'What should I pack for my family?',
  'Help me understand a disaster warning.',
  'How can I create a family communication plan?',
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

const MODE_DISPLAY: Record<
  ChatResponseMode,
  { label: string; tone: 'success' | 'neutral' | 'warning' | 'danger' }
> = {
  generated: { label: 'Written from reviewed sources', tone: 'success' },
  extractive: { label: 'Direct from safety guide', tone: 'neutral' },
  insufficient: { label: 'Not enough verified info', tone: 'warning' },
  urgent: { label: 'Emergency — call 112', tone: 'danger' },
};

function FormattedAnswer({ text }: { text: string }) {
  const lines = text
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean);

  const bulletLines = lines.filter((l) => /^[-*•]\s+/.test(l));
  if (bulletLines.length >= 2 && bulletLines.length === lines.length) {
    return (
      <ul className="space-y-2 list-disc pl-5 text-[16px] leading-[1.6] text-[#0C302A]">
        {bulletLines.map((l, i) => (
          <li key={i}>{l.replace(/^[-*•]\s+/, '')}</li>
        ))}
      </ul>
    );
  }

  return (
    <div className="space-y-2.5 text-[16px] leading-[1.65] text-[#0C302A] prose-measure">
      {lines.map((line, i) => (
        <p key={i} className="m-0">
          {line.replace(/^[-*•]\s+/, '• ')}
        </p>
      ))}
    </div>
  );
}

export function AssistantPage() {
  const { lang, setLang, locationId, setLocationId } = useApp();
  const [searchParams] = useSearchParams();
  const recRef = useRef<SpeechRecInstance | null>(null);

  const [hazard, setHazard] = useState<Hazard>('cyclone');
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
          mode: res.mode ?? 'extractive',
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
          ? 'Microphone access was blocked. You can type your question below.'
          : 'Voice input stopped. You can type your question instead.'
      );
    };
    rec.onend = () => setListening(false);
    recRef.current = rec;
    try {
      rec.start();
      setListening(true);
      setVoiceNote(`Listening in ${LANG_LOCALE[lang]} — check the text before sending.`);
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
        eyebrow="Safety assistant"
        title="Ask Saathi"
        subtitle="Ask questions about preparing for emergencies. Answers come from reviewed public safety sources."
        actions={
          <a
            href="tel:112"
            className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF3F2] border border-[#F0B4AE] text-[#B42318] px-4 py-2 min-h-[42px] text-[14.5px] font-semibold"
          >
            <Phone size={15} aria-hidden="true" /> In danger? Call 112
          </a>
        }
      />

      <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-10 py-8 space-y-6">
        {/* Compact selectors */}
        <div className="bg-white border border-[#DCE2DC] rounded-2xl p-4 sm:p-5 grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="field">
            <label htmlFor="ai-loc">Location</label>
            <select
              id="ai-loc"
              value={locationId}
              onChange={(e) => setLocationId(e.target.value as LocationId)}
            >
              {(Object.keys(LOCATION_LABELS[lang]) as LocationId[]).map((id) => (
                <option key={id} value={id}>{LOCATION_LABELS[lang][id]}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="ai-hazard">Topic</label>
            <select
              id="ai-hazard"
              value={hazard}
              onChange={(e) => setHazard(e.target.value as Hazard)}
            >
              {(Object.keys(HAZARD_LABELS[lang]) as Hazard[]).map((h) => (
                <option key={h} value={h}>{HAZARD_LABELS[lang][h]}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="ai-lang">Language</label>
            <select
              id="ai-lang"
              value={lang}
              onChange={(e) => setLang(e.target.value as Lang)}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी</option>
              <option value="te">తెలుగు</option>
            </select>
          </div>
        </div>

        {/* Conversation area */}
        <div
          className="bg-white border border-[#DCE2DC] rounded-3xl p-5 sm:p-7 min-h-[320px] flex flex-col justify-between gap-6 shadow-[0_2px_10px_rgba(12,48,42,0.04)]"
          aria-live="polite"
        >
          <div className="space-y-5">
            {messages.length === 0 ? (
              <div className="py-8 text-center max-w-xl mx-auto space-y-5">
                <h2 className="heading-md text-[#0C302A]">How can I help you prepare?</h2>
                <p className="text-[15.5px] text-[#526762]">
                  Pick a question below or type your own. Please avoid sharing private phone
                  numbers or home addresses.
                </p>
                <div className="flex flex-wrap justify-center gap-2.5 pt-1">
                  {SUGGESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => ask(q)}
                      className="btn-outline text-[14.5px] py-2 px-4"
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
                  className={
                    m.role === 'user'
                      ? 'flex justify-end'
                      : 'bg-[#F8F8F6] border border-[#E5EAE5] rounded-2xl p-5 space-y-3'
                  }
                >
                  {m.role === 'user' ? (
                    <div className="bg-[#0E4F4A] text-white rounded-2xl rounded-br-md px-5 py-3 max-w-[85%] text-[15.5px] leading-[1.5]">
                      {m.text}
                    </div>
                  ) : (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        {m.mode && (
                          <StatusPill tone={MODE_DISPLAY[m.mode].tone}>
                            {MODE_DISPLAY[m.mode].label}
                          </StatusPill>
                        )}
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => copyText(m.id, m.text)}
                            className="p-2 rounded-lg text-[#526762] hover:bg-white hover:text-[#0E4F4A] cursor-pointer"
                            aria-label="Copy answer"
                          >
                            {copiedId === m.id ? <Check size={16} /> : <Copy size={16} />}
                          </button>
                          {ttsSupported && (
                            <button
                              type="button"
                              onClick={() => speakText(m.text, m.contentLang)}
                              className="p-2 rounded-lg text-[#526762] hover:bg-white hover:text-[#0E4F4A] cursor-pointer"
                              aria-label="Read answer aloud"
                            >
                              <Volume2 size={16} />
                            </button>
                          )}
                        </div>
                      </div>

                      <FormattedAnswer text={m.text} />

                      {m.notice && (
                        <p className="text-[13.5px] text-[#526762] pt-1">{m.notice}</p>
                      )}

                      {m.sources && m.sources.length > 0 && (
                        <details className="pt-2 border-t border-[#E5EAE5] text-[14px]">
                          <summary className="cursor-pointer font-semibold text-[#0E4F4A] py-1">
                            View sources ({m.sources.length})
                          </summary>
                          <ul className="mt-2 space-y-2">
                            {m.sources.map((s) => (
                              <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 bg-white border border-[#E5EAE5] rounded-xl px-3.5 py-2.5">
                                <span className="text-[#0C302A]">
                                  <strong>{s.publisher}</strong> — {s.title}
                                </span>
                                <a
                                  href={s.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-1 text-[13px] font-semibold text-[#0E4F4A] hover:underline shrink-0"
                                >
                                  Open <ExternalLink size={12} aria-hidden="true" />
                                </a>
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                    </>
                  )}
                </div>
              ))
            )}

            {busy && (
              <div className="bg-[#F8F8F6] border border-[#E5EAE5] rounded-2xl p-5 text-[15px] text-[#526762] animate-pulse">
                Checking reviewed safety guidance…
              </div>
            )}
          </div>

          {speaking && (
            <div>
              <button
                type="button"
                onClick={() => {
                  window.speechSynthesis.cancel();
                  setSpeaking(false);
                }}
                className="btn-outline text-[14px] py-1.5 px-4 min-h-[38px]"
              >
                <Square size={14} /> Stop reading aloud
              </button>
            </div>
          )}

          {error && (
            <NoticeBanner
              tone="danger"
              action={
                lastFailedQuestion && (
                  <button
                    type="button"
                    onClick={() => ask(lastFailedQuestion)}
                    className="btn-outline text-[14px] py-1.5 px-4 min-h-[38px]"
                  >
                    <RefreshCw size={14} /> Try again
                  </button>
                )
              }
            >
              {error}
            </NoticeBanner>
          )}

          {/* Composer + clean options */}
          <div className="space-y-3 pt-4 border-t border-[#ECEFE9]">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                ask(question);
              }}
              className="flex flex-col sm:flex-row gap-2.5"
            >
              <label htmlFor="ai-composer" className="sr-only">
                Ask a preparedness question
              </label>
              <input
                id="ai-composer"
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Type a preparedness question…"
                className="input-box flex-1"
              />
              <div className="flex gap-2 shrink-0">
                {recSupported && (
                  <button
                    type="button"
                    disabled={!voiceOptIn}
                    onClick={() => (listening ? recRef.current?.stop() : startMic())}
                    className="btn-outline px-3.5"
                    aria-label={listening ? 'Stop microphone' : 'Speak your question'}
                    title={voiceOptIn ? 'Speak your question' : 'Turn on microphone option below first'}
                  >
                    {listening ? <MicOff size={18} /> : <Mic size={18} />}
                  </button>
                )}
                <button type="submit" disabled={busy || !question.trim()} className="btn-teal">
                  Send <ArrowRight size={16} aria-hidden="true" />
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
                    <Trash2 size={17} />
                  </button>
                )}
              </div>
            </form>

            {voiceNote && <p className="text-[13.5px] text-[#526762]">{voiceNote}</p>}

            {/* Plain-language privacy toggles */}
            <div className="flex flex-col sm:flex-row gap-3 sm:gap-6 text-[13.5px] text-[#526762] pt-1">
              <label className="inline-flex items-start gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={allowCloud}
                  onChange={(e) => setAllowCloud(e.target.checked)}
                  className="w-4 h-4 mt-0.5 accent-[#0E4F4A]"
                />
                <span>
                  Allow enhanced answer phrasing (personal phone numbers and emails are removed first).
                </span>
              </label>
              {recSupported && (
                <label className="inline-flex items-start gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={voiceOptIn}
                    onChange={(e) => {
                      setVoiceOptIn(e.target.checked);
                      if (!e.target.checked && listening) recRef.current?.stop();
                    }}
                    className="w-4 h-4 mt-0.5 accent-[#0E4F4A]"
                  />
                  <span>Enable microphone input</span>
                </label>
              )}
            </div>
          </div>
        </div>
      </div>
    </PageTransition>
  );
}
