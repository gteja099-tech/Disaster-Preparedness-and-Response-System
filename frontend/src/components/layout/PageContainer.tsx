import type { ReactNode } from 'react';

export function PageContainer({
  children,
  size = 'xl',
  className = '',
}: {
  children: ReactNode;
  size?: 'md' | 'lg' | 'xl' | 'full';
  className?: string;
}) {
  const maxCls = {
    md: 'max-w-[820px]',
    lg: 'max-w-[1040px]',
    xl: 'max-w-[1200px]',
    full: 'max-w-none',
  }[size];
  return (
    <div className={`${maxCls} w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8 ${className}`}>
      {children}
    </div>
  );
}

export function PageTitle({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 mb-6 lg:mb-7">
      <div className="max-w-2xl">
        {eyebrow && (
          <p className="text-[13px] font-semibold text-[#0E4F4A] mb-1">{eyebrow}</p>
        )}
        <h1 className="font-display font-bold text-[26px] sm:text-[32px] leading-[1.18] tracking-[-0.02em] text-[#0C302A]">
          {title}
        </h1>
        {description && (
          <p className="text-[15.5px] sm:text-[16px] text-[#526762] mt-1.5 leading-[1.58]">
            {description}
          </p>
        )}
      </div>
      {actions && (
        <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>
      )}
    </div>
  );
}
