import { useRef, type KeyboardEvent, type ReactNode } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Info,
  Minus,
  Phone,
  Plus,
  ShieldAlert,
} from 'lucide-react';

export function ProgressBar({
  value,
  max,
  label,
  className = '',
}: {
  value: number;
  max: number;
  label?: string;
  className?: string;
}) {
  const safeMax = Math.max(0, max);
  const safeVal = Math.max(0, Math.min(value, safeMax || value));
  const pct = safeMax > 0 ? Math.round((safeVal / safeMax) * 100) : 0;
  return (
    <div className={className}>
      {label && (
        <div className="flex items-center justify-between text-[14px] text-[#526762] mb-2">
          <span>{label}</span>
          <span className="font-medium text-[#0C302A] tabular-nums">
            {safeVal} of {safeMax}
          </span>
        </div>
      )}
      <div
        role="progressbar"
        aria-valuenow={safeVal}
        aria-valuemin={0}
        aria-valuemax={safeMax}
        aria-label={label ?? 'Progress'}
        className="h-2.5 w-full bg-[#E6ECE8] rounded-full overflow-hidden"
      >
        <div
          className="h-full bg-[#0E4F4A] rounded-full transition-all duration-300 ease-out"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function StatusPill({
  tone = 'neutral',
  children,
  icon,
}: {
  tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'brand';
  children: ReactNode;
  icon?: ReactNode;
}) {
  const styles: Record<string, string> = {
    neutral: 'bg-[#F0EFEA] text-[#415550] border-[#D6DCD6]',
    success: 'bg-[#E6F2ED] text-[#0E4F4A] border-[#B8D8CA]',
    warning: 'bg-[#FFF8E7] text-[#854A0E] border-[#E7C983]',
    danger: 'bg-[#FFF3F2] text-[#B42318] border-[#F0B4AE]',
    brand: 'bg-[#0E4F4A] text-[#FFFFFF] border-[#0E4F4A]',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-[13px] font-medium leading-none whitespace-nowrap ${styles[tone]}`}
    >
      {icon}
      <span>{children}</span>
    </span>
  );
}

export function NoticeBanner({
  tone = 'info',
  title,
  children,
  action,
}: {
  tone?: 'info' | 'warning' | 'danger' | 'success';
  title?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  const map = {
    info: {
      cls: 'bg-[#F8F8F6] border-[#C9D0C8] text-[#0C302A]',
      Icon: Info,
      iconCls: 'text-[#0E4F4A]',
      role: 'status' as const,
    },
    success: {
      cls: 'bg-[#E6F2ED] border-[#B8D8CA] text-[#0C302A]',
      Icon: CheckCircle2,
      iconCls: 'text-[#0E4F4A]',
      role: 'status' as const,
    },
    warning: {
      cls: 'bg-[#FFF8E7] border-[#E7C983] text-[#854A0E]',
      Icon: AlertTriangle,
      iconCls: 'text-[#854A0E]',
      role: 'note' as const,
    },
    danger: {
      cls: 'bg-[#FFF3F2] border-[#F0B4AE] text-[#B42318]',
      Icon: ShieldAlert,
      iconCls: 'text-[#B42318]',
      role: 'alert' as const,
    },
  }[tone];

  const IconComp = map.Icon;
  return (
    <div
      role={map.role}
      className={`flex flex-col sm:flex-row sm:items-start gap-3 p-4 rounded-xl border text-[15px] leading-[1.55] ${map.cls}`}
    >
      <IconComp size={18} className={`shrink-0 mt-0.5 ${map.iconCls}`} aria-hidden="true" />
      <div className="flex-1 min-w-0">
        {title && <p className="font-semibold mb-0.5">{title}</p>}
        <div>{children}</div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="bg-white border border-[#DCE2DC] rounded-2xl px-6 py-12 text-center max-w-xl mx-auto">
      <div className="w-12 h-12 rounded-2xl bg-[#E6F2ED] text-[#0E4F4A] flex items-center justify-center mx-auto mb-4">
        {icon}
      </div>
      <h2 className="font-display font-bold text-[20px] text-[#0C302A] mb-2">{title}</h2>
      <p className="text-[15.5px] text-[#526762] leading-[1.6] mb-6">{description}</p>
      {action && <div className="flex flex-wrap justify-center gap-3">{action}</div>}
    </div>
  );
}

export function LoadingState({ message = 'Loading…' }: { message?: string }) {
  return (
    <div className="space-y-4 py-8" aria-busy="true" aria-live="polite">
      <p className="text-[15px] text-[#526762]">{message}</p>
      <div className="h-24 rounded-2xl bg-[#E6E3DC] animate-pulse" />
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="h-20 rounded-2xl bg-[#E6E3DC] animate-pulse" />
        <div className="h-20 rounded-2xl bg-[#E6E3DC] animate-pulse" />
      </div>
    </div>
  );
}

export interface TabOption<T extends string> {
  id: T;
  label: string;
  count?: number;
  icon?: ReactNode;
}

export function SegmentedTabs<T extends string>({
  tabs,
  activeId,
  onChange,
  ariaLabel,
}: {
  tabs: TabOption<T>[];
  activeId: T;
  onChange: (id: T) => void;
  ariaLabel: string;
}) {
  const btnRefs = useRef<Array<HTMLButtonElement | null>>([]);

  function handleKeyDown(e: KeyboardEvent<HTMLButtonElement>, idx: number) {
    let next = -1;
    if (e.key === 'ArrowRight') next = (idx + 1) % tabs.length;
    else if (e.key === 'ArrowLeft') next = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = tabs.length - 1;
    if (next >= 0) {
      e.preventDefault();
      const target = tabs[next];
      onChange(target.id);
      btnRefs.current[next]?.focus();
    }
  }

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className="flex flex-wrap gap-1.5 p-1.5 bg-[#E7E3DA]/80 border border-[#D4DAD2] rounded-2xl w-fit max-w-full"
    >
      {tabs.map((tab, idx) => {
        const active = tab.id === activeId;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              btnRefs.current[idx] = el;
            }}
            role="tab"
            type="button"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={`inline-flex items-center gap-2 px-4 py-2.5 min-h-[42px] rounded-xl text-[14.5px] font-semibold transition-all cursor-pointer whitespace-nowrap ${
              active
                ? 'bg-white text-[#0C302A] shadow-[0_1px_2px_rgba(12,48,42,0.08)]'
                : 'text-[#526762] hover:text-[#0C302A]'
            }`}
          >
            {tab.icon}
            <span>{tab.label}</span>
            {typeof tab.count === 'number' && (
              <span
                className={`text-[12px] font-semibold px-2 py-0.5 rounded-full tabular-nums ${
                  active ? 'bg-[#E6F2ED] text-[#0E4F4A]' : 'bg-[#DAD6CC] text-[#526762]'
                }`}
              >
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function NumberStepper({
  id,
  label,
  hint,
  value,
  min = 0,
  max = 30,
  onChange,
}: {
  id: string;
  label: string;
  hint?: string;
  value: number;
  min?: number;
  max?: number;
  onChange: (next: number) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-4 py-4 px-5 bg-white border border-[#DCE2DC] rounded-xl">
      <div>
        <label htmlFor={id} className="block font-semibold text-[16px] text-[#0C302A]">
          {label}
        </label>
        {hint && <p className="text-[13.5px] text-[#526762] mt-0.5">{hint}</p>}
      </div>
      <div className="flex items-center gap-2.5 shrink-0">
        <button
          type="button"
          aria-label={`Decrease ${label}`}
          disabled={value <= min}
          onClick={() => onChange(Math.max(min, value - 1))}
          className="w-11 h-11 rounded-full border border-[#C9D0C8] bg-[#F8F8F6] hover:border-[#0E4F4A] text-[#0C302A] flex items-center justify-center disabled:opacity-35 cursor-pointer"
        >
          <Minus size={16} />
        </button>
        <input
          id={id}
          type="number"
          min={min}
          max={max}
          value={value}
          onChange={(e) => {
            const parsed = Number(e.target.value);
            if (!Number.isNaN(parsed)) {
              onChange(Math.min(max, Math.max(min, parsed)));
            }
          }}
          className="w-12 text-center font-display font-bold text-[19px] text-[#0C302A] tabular-nums bg-transparent border-0 focus:outline-none [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
        />
        <button
          type="button"
          aria-label={`Increase ${label}`}
          disabled={value >= max}
          onClick={() => onChange(Math.min(max, value + 1))}
          className="w-11 h-11 rounded-full border border-[#C9D0C8] bg-[#F8F8F6] hover:border-[#0E4F4A] text-[#0C302A] flex items-center justify-center disabled:opacity-35 cursor-pointer"
        >
          <Plus size={16} />
        </button>
      </div>
    </div>
  );
}

export function EmergencyStrip({ compact = false }: { compact?: boolean }) {
  return (
    <div
      className={`bg-[#FFF3F2] border border-[#F0B4AE] rounded-2xl flex flex-wrap items-center justify-between gap-4 ${
        compact ? 'px-5 py-3.5' : 'px-6 py-5'
      }`}
    >
      <div className="flex items-center gap-3 text-[#B42318]">
        <Phone size={compact ? 18 : 22} className="shrink-0" aria-hidden="true" />
        <div>
          <p className="font-semibold text-[15.5px] leading-snug">
            In immediate danger? Call <span className="tabular-nums font-bold">112</span> right now.
          </p>
          {!compact && (
            <p className="text-[13.5px] text-[#8E2A22]">
              Never wait for this app before contacting emergency services.
            </p>
          )}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <a
          href="tel:112"
          className="inline-flex items-center gap-1.5 rounded-full bg-[#B42318] hover:bg-[#912018] text-white text-[14.5px] font-semibold px-4 py-2 min-h-[40px] transition-colors"
        >
          <Phone size={14} aria-hidden="true" /> Call 112
        </a>
        <a
          href="tel:108"
          className="inline-flex items-center gap-1.5 rounded-full bg-white border border-[#E5A39E] text-[#B42318] hover:bg-[#FFE4E2] text-[14px] font-semibold px-3.5 py-2 min-h-[40px] transition-colors"
        >
          108 Ambulance
        </a>
      </div>
    </div>
  );
}
