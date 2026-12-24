import type { ReactNode } from 'react';

export function PageHeader({
  eyebrow,
  title,
  accent,
  subtitle,
  actions,
}: {
  eyebrow: string;
  title: string;
  accent?: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <header className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 pt-10 lg:pt-14 pb-9 border-b border-[#C9D0C8]">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-6">
        <div className="max-w-3xl">
          <p className="eyebrow mb-2.5">{eyebrow}</p>
          <h1 className="heading-xl text-[#0C302A]">
            {title}
            {accent ? (
              <>
                {' '}
                <span className="text-[#0E4F4A]">{accent}</span>
              </>
            ) : null}
          </h1>
          {subtitle && (
            <p className="mt-3.5 text-[#526762] text-[clamp(15px,1vw,17px)] leading-[1.6] prose-measure">
              {subtitle}
            </p>
          )}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-3 shrink-0">{actions}</div>}
      </div>
    </header>
  );
}
