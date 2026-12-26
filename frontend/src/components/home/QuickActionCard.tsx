import type { LucideIcon } from 'lucide-react';
import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';

export function QuickActionCard({
  to,
  title,
  description,
  icon: Icon,
  iconBg = '#E6F2ED',
  iconColor = '#0E4F4A',
}: {
  to: string;
  title: string;
  description: string;
  icon: LucideIcon;
  iconBg?: string;
  iconColor?: string;
}) {
  return (
    <Link
      to={to}
      className="group h-full bg-white border border-[#DCE2DC] hover:border-[#0E4F4A] rounded-[16px] p-5 transition-all flex flex-col justify-between gap-4 shadow-[0_1px_2px_rgba(12,48,42,0.04)] hover:shadow-[0_6px_18px_rgba(12,48,42,0.07)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A] focus-visible:ring-offset-2"
    >
      <div className="space-y-3">
        <span
          className="w-11 h-11 rounded-xl flex items-center justify-center shrink-0"
          style={{ backgroundColor: iconBg, color: iconColor }}
        >
          <Icon size={20} strokeWidth={1.85} aria-hidden="true" />
        </span>
        <div>
          <h3 className="font-display font-bold text-[17px] text-[#0C302A] group-hover:text-[#0E4F4A] transition-colors leading-snug">
            {title}
          </h3>
          <p className="text-[14px] text-[#526762] mt-1 leading-[1.45]">
            {description}
          </p>
        </div>
      </div>
      <span className="inline-flex items-center gap-1 text-[13.5px] font-semibold text-[#0E4F4A]">
        Open
        <ArrowRight
          size={14}
          className="transition-transform group-hover:translate-x-0.5"
          aria-hidden="true"
        />
      </span>
    </Link>
  );
}
