import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  MessageSquare,
  Mic,
  MicOff,
  Pause,
  Play,
  Send,
  Square,
  Volume2,
} from 'lucide-react';
import { api, describeApiError } from '../../api/client';
import { HAZARD_LABELS, LANG_LOCALE, LOCATION_LABELS, UI_STRINGS } from '../../i18n/messages';
import type { Hazard, Lang, LocationId } from '../../types/api';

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

function getSpeechRecognitionCtor(): SpeechRecCtor | null {
  if (typeof window === 'undefined') return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecCtor;
    webkitSpeechRecognition?: SpeechRecCtor;
  };
  return win.SpeechRecognition || win.webkitSpeechRecognition || null;
}

interface ChatMessage {
  id: string;
  role: 'user' | 'bot';
  text: string;
  contentLang?: Lang;
  notice?: string;
}

interface ChatVoicePanelProps {
  defaultHazard: Hazard;
  defaultLocationId: LocationId;
  lang: Lang;
}

export function ChatVoicePanel({
  defaultHazard,
  defaultLocationId,
  lang,
}: ChatVoicePanelProps) {
  const ui = UI_STRINGS[lang];
  const recRef = useRef<SpeechRecInstance | null>(null);

  const recognitionSupported = getSpeechRecognitionCtor() !== null;
  const synthesisSupported =
    typeof window !== 'undefined' && 'speechSynthesis' in window;

  const [hazard, setHazard] = useState<Hazard>(defaultHazard);
  const [locationId, setLocationId] = useState<LocationId>(defaultLocationId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [allowCloud, setAllowCloud] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Voice controls
  const [voiceOptIn, setVoiceOptIn] = useState(false);
  const [listening, setListening] = useState(false);
  const [transcriptPreview, setTranscriptPreview] = useState('');
  const [voiceStatus, setVoiceStatus] = useState<string | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [paused, setPaused] = useState(false);

  // Stop recognition and synthesis on unmount
  useEffect(() => {
    return () => {
      if (recRef.current) {
        try {
          recRef.current.abort();
        } catch {
          // ignore
        }
        recRef.current = null;
      }
      if (synthesisSupported) {
        window.speechSynthesis.cancel();
      }
    };
  }, [synthesisSupported]);

  async function sendQuestion(text: string) {
    const trimmed = text.trim();
    if (!trimmed) return;
    setBusy(true);
    setErrorMsg(null);
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      text: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setDraft('');
    setTranscriptPreview('');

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
          id: `b-${Date.now()}`,
          role: 'bot',
          text: res.answer,
          contentLang: res.contentLang,
          notice: res.notice,
        },
      ]);
    } catch (err) {
      setErrorMsg(describeApiError(err));
    } finally {
      setBusy(false);
    }
  }

  function startListening() {
    if (!recognitionSupported || !voiceOptIn) return;
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) return;

    setVoiceStatus(null);
    setErrorMsg(null);
    const rec = new Ctor();
    rec.lang = LANG_LOCALE[lang];
    rec.interimResults = true;
    rec.continuous = false;

    rec.onresult = (event) => {
      const chunks: string[] = [];
      for (let i = 0; i < event.results.length; i++) {
        chunks.push(event.results[i][0].transcript);
      }
      setTranscriptPreview(chunks.join(' ').trim());
    };
    rec.onerror = (event) => {
      setListening(false);
      if (event.error === 'not-allowed') {
        setVoiceStatus('Microphone permission denied. Use ordinary typing instead.');
      } else if (event.error === 'network') {
        setVoiceStatus('Voice recognition failed offline or without network. Please type.');
      } else {
        setVoiceStatus(`Voice capture error: ${event.error}. You can type your question.`);
      }
    };
    rec.onend = () => {
      setListening(false);
    };

    recRef.current = rec;
    try {
      rec.start();
      setListening(true);
      setVoiceStatus(`Listening (${LANG_LOCALE[lang]})… Speak clearly, then review the transcript.`);
    } catch {
      setListening(false);
      setVoiceStatus('Could not start voice capture. Use typing instead.');
    }
  }

  function stopListening() {
    if (recRef.current) {
      try {
        recRef.current.stop();
      } catch {
        // ignore
      }
      recRef.current = null;
    }
    setListening(false);
  }

  function readPublicTextAloud(text: string, contentLang?: Lang) {
    if (!synthesisSupported) {
      setVoiceStatus('Read-aloud is not supported in this browser.');
      return;
    }
    const targetLocale = LANG_LOCALE[contentLang || lang];
    const voices = window.speechSynthesis.getVoices();
    const matchingVoice = voices.find((v) =>
      v.lang.toLowerCase().startsWith(targetLocale.slice(0, 2).toLowerCase())
    );

    if (!matchingVoice && voices.length > 0) {
      setVoiceStatus(
        `No voice installed for ${targetLocale}. Using browser default voice if available.`
      );
    }

    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = targetLocale;
    if (matchingVoice) utter.voice = matchingVoice;
    utter.onend = () => {
      setSpeaking(false);
      setPaused(false);
    };
    utter.onerror = () => {
      setSpeaking(false);
      setPaused(false);
      setVoiceStatus('Speech synthesis failed.');
    };
    setSpeaking(true);
    setPaused(false);
    window.speechSynthesis.speak(utter);
  }

  return (
    <section className="card" aria-labelledby="chat-heading">
      <div className="card-header">
        <div>
          <h2 id="chat-heading" className="card-title">
            <MessageSquare size={20} aria-hidden="true" />
            {ui.navChat}
          </h2>
          <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
            Ask preparedness questions using reviewed guidance. Chat messages are never
            cached offline. Avoid typing personal phone numbers or private addresses.
          </p>
        </div>
        <div className="btn-row">
          <span className={`badge ${recognitionSupported ? 'badge-success' : 'badge-muted'}`}>
            Speech input: {recognitionSupported ? 'Available' : 'Unsupported'}
          </span>
          <span className={`badge ${synthesisSupported ? 'badge-success' : 'badge-muted'}`}>
            Read aloud: {synthesisSupported ? 'Available' : 'Unsupported'}
          </span>
        </div>
      </div>

      <div className="field-grid" style={{ marginBottom: '0.75rem' }}>
        <div className="field">
          <label htmlFor="chat-hazard">Hazard</label>
          <select
            id="chat-hazard"
            value={hazard}
            onChange={(e) => setHazard(e.target.value as Hazard)}
          >
            {(Object.keys(HAZARD_LABELS[lang]) as Hazard[]).map((h) => (
              <option key={h} value={h}>
                {HAZARD_LABELS[lang][h]}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="chat-location">District / coverage</label>
          <select
            id="chat-location"
            value={locationId}
            onChange={(e) => setLocationId(e.target.value as LocationId)}
          >
            {(Object.keys(LOCATION_LABELS[lang]) as LocationId[]).map((loc) => (
              <option key={loc} value={loc}>
                {LOCATION_LABELS[lang][loc]}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Cloud AI consent toggle (opt-in) */}
      <label className="checkbox-row" style={{ marginBottom: '0.65rem' }}>
        <input
          type="checkbox"
          checked={allowCloud}
          onChange={(e) => setAllowCloud(e.target.checked)}
        />
        <span className="small">
          Allow Groq Cloud AI to rephrase answers from retrieved official sources (personal phone numbers and emails are redacted before sending). Leave unchecked for local-only extractive guidance.
        </span>
      </label>

      {/* Explicit voice disclosure & opt-in */}
      {recognitionSupported && (
        <label className="checkbox-row" style={{ marginBottom: '0.65rem' }}>
          <input
            type="checkbox"
            checked={voiceOptIn}
            onChange={(e) => {
              setVoiceOptIn(e.target.checked);
              if (!e.target.checked && listening) stopListening();
            }}
          />
          <span className="small">
            I opt in to push-to-talk ({LANG_LOCALE[lang]}). Disclosure: some browsers send
            captured audio to an outside speech recognition service. Audio is never
            uploaded silently.
          </span>
        </label>
      )}

      <div className="chat-log" aria-live="polite">
        {messages.length === 0 ? (
          <p className="muted small" style={{ margin: '0.5rem' }}>
            Ask a question below by typing or (if supported &amp; opted in) push-to-talk.
          </p>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`chat-msg ${msg.role === 'user' ? 'chat-msg-user' : 'chat-msg-bot'}`}
            >
              <div>{msg.text}</div>
              {msg.role === 'bot' && synthesisSupported && (
                <div className="btn-row" style={{ marginTop: '0.4rem' }}>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => readPublicTextAloud(msg.text, msg.contentLang)}
                  >
                    <Volume2 size={14} aria-hidden="true" />
                    {ui.readAloud}
                  </button>
                </div>
              )}
              {msg.notice && <div className="small muted">{msg.notice}</div>}
            </div>
          ))
        )}
      </div>

      {speaking && synthesisSupported && (
        <div className="btn-row" style={{ marginBottom: '0.65rem' }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              if (paused) {
                window.speechSynthesis.resume();
                setPaused(false);
              } else {
                window.speechSynthesis.pause();
                setPaused(true);
              }
            }}
          >
            {paused ? <Play size={14} aria-hidden="true" /> : <Pause size={14} aria-hidden="true" />}
            {paused ? ui.resumeSpeech : ui.pauseSpeech}
          </button>
          <button
            type="button"
            className="btn btn-sm btn-danger"
            onClick={() => {
              window.speechSynthesis.cancel();
              setSpeaking(false);
              setPaused(false);
            }}
          >
            <Square size={14} aria-hidden="true" />
            {ui.stopSpeech}
          </button>
        </div>
      )}

      {transcriptPreview && (
        <div className="card" style={{ marginBottom: '0.65rem', background: 'var(--teal-50)' }}>
          <div className="field">
            <label htmlFor="voice-transcript-edit">
              Review &amp; edit transcript before submitting
            </label>
            <input
              id="voice-transcript-edit"
              type="text"
              value={transcriptPreview}
              onChange={(e) => setTranscriptPreview(e.target.value)}
            />
          </div>
          <div className="btn-row" style={{ marginTop: '0.5rem' }}>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={busy || !transcriptPreview.trim()}
              onClick={() => sendQuestion(transcriptPreview)}
            >
              Confirm &amp; send
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setTranscriptPreview('')}
            >
              Discard transcript
            </button>
          </div>
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(draft);
        }}
        className="btn-row"
        style={{ alignItems: 'stretch' }}
      >
        <label htmlFor="chat-input" className="sr-only">
          Preparedness question
        </label>
        <input
          id="chat-input"
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Type a preparedness question…"
          style={{
            flex: '1 1 240px',
            padding: '0.5rem 0.65rem',
            border: '1px solid var(--border-strong)',
            borderRadius: 'var(--radius-sm)',
            fontSize: '0.95rem',
          }}
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={busy || !draft.trim()}
        >
          <Send size={16} aria-hidden="true" />
          Send
        </button>
        {recognitionSupported && (
          <button
            type="button"
            className={`btn ${listening ? 'btn-danger' : ''}`}
            disabled={!voiceOptIn}
            onClick={listening ? stopListening : startListening}
          >
            {listening ? <MicOff size={16} aria-hidden="true" /> : <Mic size={16} aria-hidden="true" />}
            {listening ? 'Stop mic' : ui.pushToTalk}
          </button>
        )}
      </form>

      {voiceStatus && (
        <p className="small muted" role="status">
          {voiceStatus}
        </p>
      )}
      {errorMsg && (
        <div className="notice notice-danger small" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}
    </section>
  );
}
