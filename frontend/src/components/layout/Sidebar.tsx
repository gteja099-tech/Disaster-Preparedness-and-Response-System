import { LogIn, LogOut } from 'lucide-react';
import { Link } from 'react-router-dom';
import { BrandMark } from '../BrandMark';
import {
  ACCOUNT_SETTINGS_ITEM,
  SIDEBAR_NAV_GROUPS,
  isNavItemActive,
  translateSidebarLabel,
} from '../../config/navigation';
import type { AuthUser, Lang } from '../../types/api';
import { SidebarGroup } from './SidebarGroup';
import { SidebarItem } from './SidebarItem';

export function Sidebar({
  collapsed,
  expandedGroups,
  pathname,
  search,
  lang,
  user,
  onToggleGroup,
  onSignOut,
  onSelectItem,
  inDrawer = false,
}: {
  collapsed: boolean;
  expandedGroups: Record<string, boolean>;
  pathname: string;
  search: string;
  lang: Lang;
  user: AuthUser | null;
  onToggleGroup: (groupId: string) => void;
  onSignOut: () => void;
  onSelectItem?: () => void;
  inDrawer?: boolean;
}) {
  const isAuthenticated = Boolean(user);

  return (
    <div className="flex flex-col h-full bg-white text-[#0C302A]">
      {/* Brand header */}
      <div
        className={`h-[72px] shrink-0 flex items-center border-b border-[#E3E7E1] ${
          collapsed ? 'justify-center px-2' : 'px-5'
        }`}
      >
        <Link
          to="/"
          onClick={onSelectItem}
          aria-label="Saathi Home"
          className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A] rounded-lg"
        >
          <BrandMark compact={collapsed} />
        </Link>
      </div>

      {/* Independently scrollable navigation groups */}
      <nav
        aria-label={inDrawer ? 'Mobile sidebar navigation' : 'Primary sidebar navigation'}
        className={`flex-1 overflow-y-auto sidebar-scroll ${
          collapsed ? 'px-2 py-2' : 'px-3 py-3 space-y-1'
        }`}
      >
        {SIDEBAR_NAV_GROUPS.map((group) => (
          <SidebarGroup
            key={group.id}
            group={group}
            expanded={Boolean(expandedGroups[group.id])}
            collapsed={collapsed}
            pathname={pathname}
            search={search}
            lang={lang}
            isAuthenticated={isAuthenticated}
            onToggle={onToggleGroup}
            onSelectItem={onSelectItem}
          />
        ))}
      </nav>

      {/* Account section pinned at the bottom */}
      <div
        className={`shrink-0 border-t border-[#E3E7E1] bg-white ${
          collapsed ? 'px-2 py-3 space-y-1' : 'px-3 py-3 space-y-1'
        }`}
      >
        {!collapsed && (
          <p className="px-3 pb-1 text-[12px] font-semibold tracking-[0.04em] uppercase text-[#667873]">
            Account
          </p>
        )}
        <SidebarItem
          item={ACCOUNT_SETTINGS_ITEM}
          label={translateSidebarLabel(ACCOUNT_SETTINGS_ITEM, lang)}
          active={isNavItemActive(ACCOUNT_SETTINGS_ITEM, pathname, search)}
          collapsed={collapsed}
          isAuthenticated={isAuthenticated}
          onSelect={onSelectItem}
        />

        {user ? (
          <button
            type="button"
            onClick={onSignOut}
            aria-label={collapsed ? 'Sign out' : undefined}
            title={collapsed ? 'Sign out' : undefined}
            className={`w-full flex items-center rounded-xl text-[14.5px] font-medium text-[#B42318] hover:bg-[#FFF3F2] transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B42318] ${
              collapsed
                ? 'justify-center w-11 h-11 mx-auto'
                : 'gap-3 px-3 py-2.5 min-h-[40px]'
            }`}
          >
            <LogOut size={18} strokeWidth={1.85} aria-hidden="true" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        ) : (
          <Link
            to="/login"
            onClick={onSelectItem}
            aria-label={collapsed ? 'Sign in' : undefined}
            title={collapsed ? 'Sign in' : undefined}
            className={`w-full flex items-center rounded-xl text-[14.5px] font-medium text-[#0E4F4A] hover:bg-[#E6F2ED] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A] ${
              collapsed
                ? 'justify-center w-11 h-11 mx-auto'
                : 'gap-3 px-3 py-2.5 min-h-[40px]'
            }`}
          >
            <LogIn size={18} strokeWidth={1.85} aria-hidden="true" />
            {!collapsed && <span>Sign In</span>}
          </Link>
        )}
      </div>
    </div>
  );
}
