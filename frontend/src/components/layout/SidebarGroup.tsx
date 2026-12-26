import { ChevronDown } from 'lucide-react';
import type { NavGroupConfig } from '../../config/navigation';
import { isNavItemActive, translateSidebarLabel } from '../../config/navigation';
import type { Lang } from '../../types/api';
import { SidebarItem } from './SidebarItem';

export function SidebarGroup({
  group,
  expanded,
  collapsed,
  pathname,
  search,
  lang,
  isAuthenticated,
  onToggle,
  onSelectItem,
}: {
  group: NavGroupConfig;
  expanded: boolean;
  collapsed: boolean;
  pathname: string;
  search: string;
  lang: Lang;
  isAuthenticated: boolean;
  onToggle: (groupId: string) => void;
  onSelectItem?: () => void;
}) {
  if (collapsed) {
    return (
      <div className="py-2 border-b border-[#ECEFE9] last:border-b-0 space-y-1">
        {group.items.map((item) => (
          <SidebarItem
            key={item.id}
            item={item}
            label={translateSidebarLabel(item, lang)}
            active={isNavItemActive(item, pathname, search)}
            collapsed
            isAuthenticated={isAuthenticated}
            onSelect={onSelectItem}
          />
        ))}
      </div>
    );
  }

  return (
    <div className="py-1.5">
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => onToggle(group.id)}
        className="w-full flex items-center justify-between px-3 py-1.5 text-[12px] font-semibold tracking-[0.04em] uppercase text-[#667873] hover:text-[#0C302A] transition-colors cursor-pointer rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A]"
      >
        <span>{group.label}</span>
        <ChevronDown
          size={14}
          className={`transition-transform duration-200 ${expanded ? 'rotate-0' : '-rotate-90'}`}
          aria-hidden="true"
        />
      </button>

      {expanded && (
        <div className="mt-1 space-y-0.5">
          {group.items.map((item) => (
            <SidebarItem
              key={item.id}
              item={item}
              label={translateSidebarLabel(item, lang)}
              active={isNavItemActive(item, pathname, search)}
              collapsed={false}
              isAuthenticated={isAuthenticated}
              onSelect={onSelectItem}
            />
          ))}
        </div>
      )}
    </div>
  );
}
