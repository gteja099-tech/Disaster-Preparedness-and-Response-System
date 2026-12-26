import type { ReactNode } from 'react';

export function PageHeader({
  eyebrow,
  title,
  accent,
  subtitle,
  actions,
}: {
  eyebrow?: string;
  title: string;
  accent?: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <header className="max-w-[1200px] w-full mx-auto px-4 sm:px-6 lg:px-8 pt-6 lg:pt-8 pb-2">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 pb-5 border-b border-[#DCE2DC]">
        <div className="max-w-2xl">
          {eyebrow && (
            <p className="text-[13px] font-semibold text-[#0E4F4A] mb-1">{eyebrow}</p>
          )}
          <h1 className="font-display font-bold text-[26px] sm:text-[32px] leading-[1.18] tracking-[-0.02em] text-[#0C302A]">
            {title}
            {accent ? (
              <>
                {' '}
                <span className="text-[#0E4F4A]">{accent}</span>
              </>
            ) : null}
          </h1>
          {subtitle && (
            <p className="mt-1.5 text-[#526762] text-[15.5px] sm:text-[16px] leading-[1.58]">
              {subtitle}
            </p>
          )}
        </div>
        {actions && (
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>
        )}
      </div>
    </header>
  );
}
