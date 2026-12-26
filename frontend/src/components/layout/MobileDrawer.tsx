import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';
import type { AuthUser, Lang } from '../../types/api';
import { Sidebar } from './Sidebar';

export function MobileDrawer({
  open,
  expandedGroups,
  pathname,
  search,
  lang,
  user,
  onClose,
  onToggleGroup,
  onSignOut,
}: {
  open: boolean;
  expandedGroups: Record<string, boolean>;
  pathname: string;
  search: string;
  lang: Lang;
  user: AuthUser | null;
  onClose: () => void;
  onToggleGroup: (groupId: string) => void;
  onSignOut: () => void;
}) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!open) return;
    closeBtnRef.current?.focus();
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[100] md:hidden"
      role="dialog"
      aria-modal="true"
      aria-label="Navigation menu"
    >
      {/* Dim backdrop */}
      <div
        className="fixed inset-0 bg-[#082F29]/45 backdrop-blur-[1px]"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Slide-out left panel */}
      <div className="fixed inset-y-0 left-0 w-[min(300px,86vw)] max-w-full bg-white shadow-[0_12px_40px_rgba(8,47,41,0.22)] flex flex-col">
        <button
          ref={closeBtnRef}
          type="button"
          onClick={onClose}
          aria-label="Close navigation menu"
          className="absolute top-4 right-3 z-10 w-10 h-10 rounded-full flex items-center justify-center text-[#526762] hover:text-[#0C302A] hover:bg-[#F1EEE8] transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A]"
        >
          <X size={20} aria-hidden="true" />
        </button>

        <Sidebar
          collapsed={false}
          expandedGroups={expandedGroups}
          pathname={pathname}
          search={search}
          lang={lang}
          user={user}
          onToggleGroup={onToggleGroup}
          onSignOut={() => {
            onSignOut();
            onClose();
          }}
          onSelectItem={onClose}
          inDrawer
        />
      </div>
    </div>
  );
}
