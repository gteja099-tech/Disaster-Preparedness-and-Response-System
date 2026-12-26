import { ArrowRight, CalendarClock, CheckSquare, ClipboardList } from 'lucide-react';
import { Link } from 'react-router-dom';
import { ProgressBar, StatusPill } from '../ui/SaathiUI';

export function ProgressCard({
  planTitle,
  locationLabel,
  doneCount,
  totalCount,
  savedPlanCount,
  nextTaskLabel,
}: {
  planTitle: string;
  locationLabel: string;
  doneCount: number;
  totalCount: number;
  savedPlanCount: number;
  nextTaskLabel?: string | null;
}) {
  const pendingCount = Math.max(0, totalCount - doneCount);

  return (
    <div className="bg-white border border-[#DCE2DC] rounded-[16px] p-6 shadow-[0_1px_3px_rgba(12,48,42,0.04)] space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <StatusPill tone="success">Active plan</StatusPill>
            <span className="text-[13px] text-[#526762]">{locationLabel}</span>
          </div>
          <h3 className="font-display font-bold text-[20px] text-[#0C302A]">{planTitle}</h3>
        </div>
        <Link to="/checklist" className="btn-teal text-[14px] py-2 px-4 min-h-[40px]">
          Open checklist
          <ArrowRight size={15} aria-hidden="true" />
        </Link>
      </div>

      <ProgressBar
        value={doneCount}
        max={totalCount}
        label="Checklist tasks completed"
      />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
        <div className="rounded-xl bg-[#F8F8F6] border border-[#E6EAE5] px-4 py-3 flex items-center gap-3">
          <CheckSquare size={18} className="text-[#0E4F4A] shrink-0" aria-hidden="true" />
          <div>
            <p className="font-display font-bold text-[19px] text-[#0C302A] tabular-nums leading-none">
              {pendingCount}
            </p>
            <p className="text-[12.5px] text-[#526762] mt-1">Pending items</p>
          </div>
        </div>
        <div className="rounded-xl bg-[#F8F8F6] border border-[#E6EAE5] px-4 py-3 flex items-center gap-3">
          <ClipboardList size={18} className="text-[#0E4F4A] shrink-0" aria-hidden="true" />
          <div>
            <p className="font-display font-bold text-[19px] text-[#0C302A] tabular-nums leading-none">
              {savedPlanCount}
            </p>
            <p className="text-[12.5px] text-[#526762] mt-1">
              Saved {savedPlanCount === 1 ? 'plan' : 'plans'}
            </p>
          </div>
        </div>
        <Link
          to="/tools/expiry"
          className="rounded-xl bg-[#F8F8F6] hover:bg-[#E6F2ED] border border-[#E6EAE5] hover:border-[#B8D8CA] px-4 py-3 flex items-center gap-3 transition-colors"
        >
          <CalendarClock size={18} className="text-[#0E4F4A] shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold text-[14px] text-[#0C302A] leading-tight">Expiry tracker</p>
            <p className="text-[12.5px] text-[#526762] mt-0.5">Review dates</p>
          </div>
        </Link>
      </div>

      {nextTaskLabel && (
        <p className="text-[14.5px] text-[#0C302A] bg-[#F8F8F6] border border-[#E6EAE5] rounded-xl px-4 py-3">
          <span className="font-semibold text-[#0E4F4A]">Next step: </span>
          {nextTaskLabel}
        </p>
      )}
    </div>
  );
}
