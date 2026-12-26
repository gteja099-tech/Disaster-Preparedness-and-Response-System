import { useEffect, useState, type ReactNode } from 'react';
import { AlertTriangle, WifiOff } from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  SIDEBAR_NAV_GROUPS,
  findActiveGroupId,
  resolveRouteMeta,
} from '../../config/navigation';
import { TRANSLATION_STATUS } from '../../i18n/messages';
import { useApp } from '../../services/appContext';
import { MobileDrawer } from './MobileDrawer';
import { Sidebar } from './Sidebar';
import { TopHeader } from './TopHeader';

const COLLAPSE_KEY = 'saathi.sidebar.collapsed';

function readInitialCollapsed(): boolean {
  try {
    const saved = localStorage.getItem(COLLAPSE_KEY);
    if (saved === 'true') return true;
    if (saved === 'false') return false;
  } catch {
    // ignore storage errors
  }
  // Default collapsed icon-only on tablet widths, expanded on desktop
  if (typeof window !== 'undefined' && window.innerWidth >= 768 && window.innerWidth < 1024) {
    return true;
  }
  return false;
}

function buildInitialExpanded(pathname: string, search: string): Record<string, boolean> {
  const activeGroup = findActiveGroupId(pathname, search);
  const initial: Record<string, boolean> = {};
  for (const g of SIDEBAR_NAV_GROUPS) {
    initial[g.id] = Boolean(g.defaultOpen || g.id === activeGroup);
  }
  return initial;
}

export function AppShell({ children }: { children: ReactNode }) {
  const {
    lang,
    setLang,
    locationId,
    setLocationId,
    user,
    logout,
    online,
    demoMode,
  } = useApp();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState<boolean>(readInitialCollapsed);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [expandedGroups, setExpandedGroups] = useState<Record<string, boolean>>(() =>
    buildInitialExpanded(location.pathname, location.search)
  );

  // Sync <html lang>
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  // Auto-expand the group containing the active route & close drawer on route change
  useEffect(() => {
    const activeGroup = findActiveGroupId(location.pathname, location.search);
    if (activeGroup) {
      setExpandedGroups((prev) => (prev[activeGroup] ? prev : { ...prev, [activeGroup]: true }));
    }
    setDrawerOpen(false);
  }, [location.pathname, location.search]);

  function handleToggleSidebar() {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(COLLAPSE_KEY, String(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  }

  function handleToggleGroup(groupId: string) {
    setExpandedGroups((prev) => ({ ...prev, [groupId]: !prev[groupId] }));
  }

  async function handleSignOut() {
    await logout();
    navigate('/');
  }

  const routeMeta = resolveRouteMeta(location.pathname, location.search, lang);

  return (
    <div className="min-h-screen flex bg-[#F1EEE8] text-[#0C302A]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[200] focus:bg-[#082F29] focus:text-[#F1EEE8] focus:px-4 focus:py-2 focus:rounded-full"
      >
        Skip to main content
      </a>

      {/* Fixed/Sticky Left Navigation Sidebar (tablet & desktop) */}
      <aside
        className={`hidden md:block shrink-0 sticky top-0 h-[100dvh] border-r border-[#E3E7E1] bg-white transition-[width] duration-200 ease-out z-40 ${
          collapsed ? 'w-[76px]' : 'w-[270px]'
        }`}
      >
        <Sidebar
          collapsed={collapsed}
          expandedGroups={expandedGroups}
          pathname={location.pathname}
          search={location.search}
          lang={lang}
          user={user}
          onToggleGroup={handleToggleGroup}
          onSignOut={handleSignOut}
        />
      </aside>

      {/* Mobile Slide-out Drawer */}
      <MobileDrawer
        open={drawerOpen}
        expandedGroups={expandedGroups}
        pathname={location.pathname}
        search={location.search}
        lang={lang}
        user={user}
        onClose={() => setDrawerOpen(false)}
        onToggleGroup={handleToggleGroup}
        onSignOut={handleSignOut}
      />

      {/* Right Column: Minimal Top Header + Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col min-h-[100dvh]">
        <TopHeader
          title={routeMeta.title}
          breadcrumb={routeMeta.breadcrumb}
          sidebarCollapsed={collapsed}
          lang={lang}
          locationId={locationId}
          user={user}
          onToggleSidebar={handleToggleSidebar}
          onOpenMobileDrawer={() => setDrawerOpen(true)}
          onChangeLang={setLang}
          onChangeLocation={setLocationId}
          onSignOut={handleSignOut}
        />

        {/* Subtle status strip only when offline, sample preview, or draft language */}
        {(!online || demoMode || !TRANSLATION_STATUS[lang].reviewed) && (
          <div className="bg-[#FFF8E7] border-b border-[#E7C983] text-[#854A0E] text-[13.5px]">
            <div className="px-4 sm:px-6 lg:px-8 py-2 flex flex-wrap items-center gap-3">
              {!online && (
                <span className="inline-flex items-center gap-1.5 font-medium">
                  <WifiOff size={14} aria-hidden="true" />
                  You are offline.{' '}
                  <Link to="/offline" className="underline font-semibold">
                    Open saved guides
                  </Link>
                </span>
              )}
              {demoMode && (
                <span className="inline-flex items-center gap-1.5 font-medium">
                  <AlertTriangle size={14} aria-hidden="true" />
                  Preview mode — sample household data (not saved to an account).
                </span>
              )}
              {!TRANSLATION_STATUS[lang].reviewed && (
                <span>{TRANSLATION_STATUS[lang].label}</span>
              )}
            </div>
          </div>
        )}

        <main id="main-content" className="flex-1 min-w-0">
          {children}
        </main>

        {/* Minimal compact footer */}
        <footer className="border-t border-[#E3E7E1] bg-[#EAE6DE]/60 px-4 sm:px-6 lg:px-8 py-4 mt-8">
          <div className="max-w-[1200px] mx-auto flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-[13px] text-[#526762]">
            <p>
              Saathi does not replace official warnings or emergency services. In immediate danger, call{' '}
              <a href="tel:112" className="font-semibold text-[#B42318] hover:underline">
                112
              </a>
              .
            </p>
            <div className="flex flex-wrap items-center gap-4">
              <Link to="/help" className="hover:text-[#0C302A] hover:underline">
                Sources &amp; privacy
              </Link>
              <Link to="/offline" className="hover:text-[#0C302A] hover:underline">
                Offline guides
              </Link>
              <span className="whitespace-nowrap">© {new Date().getFullYear()} Saathi</span>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}
