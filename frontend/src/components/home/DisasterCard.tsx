import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { Hazard } from '../../types/api';
import { DisasterArtwork } from './DisasterArtwork';

export function DisasterCard({
  hazard,
  title,
  summary,
  tintBg,
  tintBorder,
}: {
  hazard: Hazard;
  title: string;
  summary: string;
  tintBg: string;
  tintBorder: string;
}) {
  return (
    <Link
      to={`/guides/${hazard}`}
      className="group h-full bg-white border border-[#DCE2DC] hover:border-[#0E4F4A] rounded-[16px] p-5 transition-all flex items-start gap-4 shadow-[0_1px_2px_rgba(12,48,42,0.04)] hover:shadow-[0_6px_18px_rgba(12,48,42,0.07)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A] focus-visible:ring-offset-2"
    >
      <div
        className="w-[58px] h-[58px] rounded-2xl border flex items-center justify-center shrink-0"
        style={{ backgroundColor: tintBg, borderColor: tintBorder }}
      >
        <DisasterArtwork hazard={hazard} size={42} />
      </div>
      <div className="min-w-0 flex-1 flex flex-col justify-between h-full">
        <div>
          <h3 className="font-display font-bold text-[17.5px] text-[#0C302A] group-hover:text-[#0E4F4A] transition-colors leading-snug">
            {title}
          </h3>
          <p className="text-[14px] text-[#526762] mt-1 leading-[1.45]">
            {summary}
          </p>
        </div>
        <span className="inline-flex items-center gap-1 text-[13px] font-semibold text-[#0E4F4A] mt-2.5">
          View guide
          <ArrowRight
            size={13}
            className="transition-transform group-hover:translate-x-0.5"
            aria-hidden="true"
          />
        </span>
      </div>
    </Link>
  );
}
