import { Phone } from 'lucide-react';
import { Link } from 'react-router-dom';
import { NAV_COPY } from '../../i18n/messages';
import type { Lang } from '../../types/api';

export function EmergencyButton({ lang }: { lang: Lang }) {
  const label = NAV_COPY[lang].emergencyHelp;
  return (
    <Link
      to="/alerts"
      aria-label={`${label} (112)`}
      className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF3F2] hover:bg-[#FFE3E1] border border-[#F0B4AE] text-[#B42318] text-[13.5px] font-semibold px-3 sm:px-3.5 h-[38px] whitespace-nowrap shrink-0 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B42318] focus-visible:ring-offset-1"
    >
      <Phone size={14} strokeWidth={2.1} aria-hidden="true" />
      <span className="hidden sm:inline">{label}</span>
      <span className="sm:hidden tabular-nums">112</span>
    </Link>
  );
}
