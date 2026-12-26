import { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  ClipboardList,
  HardDriveDownload,
  History,
  LayoutDashboard,
  LogOut,
  Settings,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { NAV_COPY } from '../../i18n/messages';
import type { AuthUser, Lang } from '../../types/api';

export function ProfileDropdown({
  user,
  lang,
  onSignOut,
}: {
  user: AuthUser | null;
  lang: Lang;
  onSignOut: () => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    function onDown(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setOpen(false);
    }
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  if (!user) {
    return (
      <Link
        to="/login"
        className="inline-flex items-center justify-center rounded-full bg-[#0E4F4A] hover:bg-[#0B403C] text-white text-[13.5px] font-semibold px-3.5 sm:px-4 h-[38px] whitespace-nowrap shrink-0 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A] focus-visible:ring-offset-1"
      >
        {NAV_COPY[lang].signIn}
      </Link>
    );
  }

  const displayName = user.name || user.email || 'Account';
  const firstName = displayName.split(' ')[0];
  const initial = firstName.charAt(0).toUpperCase() || 'S';

  return (
    <div className="relative shrink-0" ref={ref}>
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={`Account menu for ${displayName}`}
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-2 rounded-full bg-white hover:bg-[#F6F5F1] border border-[#C9D0C8] pl-1.5 pr-2.5 h-[38px] text-[13.5px] font-semibold text-[#0C302A] whitespace-nowrap transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A]"
      >
        <span className="w-[26px] h-[26px] rounded-full bg-[#0E4F4A] text-white text-[12px] font-bold inline-flex items-center justify-center shrink-0">
          {initial}
        </span>
        <span className="hidden lg:inline max-w-[110px] truncate">{firstName}</span>
        <ChevronDown size={14} className="text-[#526762] hidden sm:inline" aria-hidden="true" />
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 top-full mt-2 w-[248px] bg-white border border-[#DCE2DC] rounded-2xl shadow-[0_12px_32px_rgba(12,48,42,0.12)] p-2 z-50"
        >
          <div className="px-3 py-2 border-b border-[#ECEFE9] mb-1">
            <p className="font-semibold text-[14.5px] text-[#0C302A] truncate">{displayName}</p>
            <p className="text-[12.5px] text-[#526762] truncate">{user.email}</p>
          </div>
          <Link to="/dashboard" role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-[#E6F2ED] text-[14px] font-medium text-[#0C302A]">
            <LayoutDashboard size={16} className="text-[#0E4F4A]" /> My Dashboard
          </Link>
          <Link to="/plan" role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-[#E6F2ED] text-[14px] font-medium text-[#0C302A]">
            <ClipboardList size={16} className="text-[#0E4F4A]" /> My Family Plan
          </Link>
          <Link to="/history" role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-[#E6F2ED] text-[14px] font-medium text-[#0C302A]">
            <History size={16} className="text-[#0E4F4A]" /> Plan History
          </Link>
          <Link to="/offline" role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-[#E6F2ED] text-[14px] font-medium text-[#0C302A]">
            <HardDriveDownload size={16} className="text-[#0E4F4A]" /> Offline Resources
          </Link>
          <Link to="/settings" role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-[#E6F2ED] text-[14px] font-medium text-[#0C302A]">
            <Settings size={16} className="text-[#0E4F4A]" /> Profile &amp; Settings
          </Link>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false);
              onSignOut();
            }}
            className="w-full flex items-center gap-2.5 px-3 py-2 mt-1 border-t border-[#ECEFE9] rounded-b-xl hover:bg-[#FFF3F2] text-[14px] font-medium text-[#B42318] cursor-pointer"
          >
            <LogOut size={16} /> Sign Out
          </button>
        </div>
      )}
    </div>
  );
}
