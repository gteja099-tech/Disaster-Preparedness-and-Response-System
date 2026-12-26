import { Lock } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { NavItemConfig } from '../../config/navigation';

export function SidebarItem({
  item,
  label,
  active,
  collapsed,
  isAuthenticated,
  onSelect,
}: {
  item: NavItemConfig;
  label: string;
  active: boolean;
  collapsed: boolean;
  isAuthenticated: boolean;
  onSelect?: () => void;
}) {
  const Icon = item.icon;
  const showLock = Boolean(item.requiresAuth && !isAuthenticated);

  return (
    <Link
      to={item.to}
      onClick={onSelect}
      aria-current={active ? 'page' : undefined}
      aria-label={collapsed ? label : undefined}
      title={collapsed ? (showLock ? `${label} (sign in required)` : label) : undefined}
      className={`group flex items-center rounded-xl transition-colors text-[14px] leading-snug focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A] focus-visible:ring-offset-1 ${
        collapsed
          ? 'justify-center w-11 h-11 mx-auto'
          : 'gap-2.5 px-2.5 py-2.5 min-h-[40px]'
      } ${
        active
          ? 'bg-[#E6F2ED] text-[#0E4F4A] font-semibold'
          : 'text-[#3F534E] hover:bg-[#F3F1EC] hover:text-[#0C302A] font-medium'
      }`}
    >
      <Icon
        size={18}
        strokeWidth={active ? 2.1 : 1.75}
        className={`shrink-0 transition-colors ${
          active ? 'text-[#0E4F4A]' : 'text-[#526762] group-hover:text-[#0C302A]'
        }`}
        aria-hidden="true"
      />
      {!collapsed && (
        <>
          <span className="truncate flex-1">{label}</span>
          {showLock && (
            <Lock
              size={13}
              className="text-[#879893] shrink-0"
              aria-label="Sign in required"
            />
          )}
        </>
      )}
    </Link>
  );
}
