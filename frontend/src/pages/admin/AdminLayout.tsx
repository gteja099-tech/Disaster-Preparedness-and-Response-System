import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Bell,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Crosshair,
  FileClock,
  History,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Menu,
  PlusCircle,
  Radio,
  Send,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import {
  adminApi,
  openAdminDashboardWebSocket,
  type AdminDashboardResponse,
} from '../../api/adminClient';
import { useApp } from '../../services/appContext';

interface AdminContextValue {
  dashboard: AdminDashboardResponse | null;
  loading: boolean;
  error: string | null;
  wsConnected: boolean;
  refresh: () => Promise<void>;
}

const AdminContext = createContext<AdminContextValue | null>(null);

export function useAdminData(): AdminContextValue {
  const ctx = useContext(AdminContext);
  if (!ctx) throw new Error('useAdminData must be used inside AdminLayout');
  return ctx;
}

interface NavGroup {
  heading: string;
  items: Array<{ label: string; to: string; icon: typeof LayoutDashboard; end?: boolean }>;
}

const ADMIN_NAV_GROUPS: NavGroup[] = [
  {
    heading: 'Overview',
    items: [
      { label: 'Admin Dashboard', to: '/admin/dashboard', icon: LayoutDashboard, end: true },
    ],
  },
  {
    heading: 'Disaster Management',
    items: [
      { label: 'Create Simulation', to: '/admin/simulations/new', icon: PlusCircle },
      { label: 'Interactive Disaster Map', to: '/admin/map', icon: MapIcon },
      { label: 'Active Simulations', to: '/admin/simulations?filter=active', icon: Radio },
      { label: 'Scheduled Simulations', to: '/admin/simulations?filter=scheduled', icon: CalendarClock },
      { label: 'Simulation History', to: '/admin/simulations?filter=history', icon: History },
    ],
  },
  {
    heading: 'Participant Monitoring',
    items: [
      { label: 'Demo Participants', to: '/admin/participants', icon: Users },
      { label: 'Affected Participants', to: '/admin/participants?filter=affected', icon: Crosshair },
      { label: 'Safety Check-Ins', to: '/admin/checkins', icon: CheckCircle2 },
      { label: 'Simulated SOS Requests', to: '/admin/sos', icon: ShieldAlert },
    ],
  },
  {
    heading: 'Notifications',
    items: [
      { label: 'Notification Centre', to: '/admin/notifications', icon: Bell },
      { label: 'Push Notification History', to: '/admin/push-history', icon: Send },
      { label: 'Delivery Status', to: '/admin/push-history?tab=delivery', icon: Activity },
    ],
  },
  {
    heading: 'System',
    items: [
      { label: 'Simulation Diagnostics', to: '/admin/diagnostics', icon: Crosshair },
      { label: 'Official Alert Feed Status', to: '/admin/feeds', icon: AlertTriangle },
      { label: 'System Health', to: '/admin/health', icon: ShieldCheck },
      { label: 'Audit History', to: '/admin/audit', icon: FileClock },
      { label: 'Settings', to: '/admin/settings', icon: Settings },
    ],
  },
];

export function AdminLayout({ children }: { children?: ReactNode }) {
  const { user, authChecked, logout } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dashboard, setDashboard] = useState<AdminDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const data = await adminApi.getDashboard();
      setDashboard(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load admin dashboard.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!authChecked || !user || user.role !== 'ADMIN') return;
    void refresh();
    let timer: number | undefined;
    const closeWs = openAdminDashboardWebSocket(
      () => {
        if (timer) window.clearTimeout(timer);
        timer = window.setTimeout(() => {
          void refresh();
        }, 600);
      },
      (connected) => setWsConnected(connected)
    );
    return () => {
      if (timer) window.clearTimeout(timer);
      closeWs();
    };
  }, [authChecked, user, refresh]);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname, location.search]);

  if (!authChecked) {
    return (
      <div className="min-h-screen bg-[#F1EEE8] flex items-center justify-center p-6 text-[#526762]">
        Checking administrator session…
      </div>
    );
  }

  if (!user || user.role !== 'ADMIN') {
    return <Navigate to="/admin/login" replace state={{ from: location.pathname }} />;
  }

  const handleLogout = async () => {
    await logout();
    navigate('/admin/login');
  };

  const isNavItemActive = (to: string, end?: boolean) => {
    const [targetPath, targetSearch] = to.split('?');
    if (targetSearch) {
      return location.pathname === targetPath && location.search === `?${targetSearch}`;
    }
    if (end) return location.pathname === targetPath && !location.search;
    return location.pathname === targetPath && !location.search;
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-white text-[#0C302A]">
      <div className="px-5 py-4 border-b border-[#E3E7E2] flex items-center justify-between gap-2">
        <Link to="/admin/dashboard" className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-xl bg-[#0E4F4A] text-white flex items-center justify-center shrink-0">
            <ClipboardList size={19} aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <div className="font-display font-extrabold text-[17px] leading-tight tracking-tight text-[#0C302A] truncate">
              Saathi Admin
            </div>
            <div className="text-[11px] font-medium text-[#526762] truncate">
              Disaster Control Panel
            </div>
          </div>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-lg hover:bg-[#F1EEE8] text-[#526762]"
          aria-label="Close navigation menu"
        >
          <X size={18} />
        </button>
      </div>

      <nav aria-label="Admin navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {ADMIN_NAV_GROUPS.map((group) => (
          <div key={group.heading} className="space-y-1">
            <div className="px-3 text-[11px] font-bold uppercase tracking-wider text-[#6B7E79]">
              {group.heading}
            </div>
            {group.items.map((item) => {
              const Icon = item.icon;
              const active = isNavItemActive(item.to, item.end);
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13.5px] font-medium transition-colors ${
                    active
                      ? 'bg-[#E6F2ED] text-[#0E4F4A] font-semibold'
                      : 'text-[#394E49] hover:bg-[#F6F5F1] hover:text-[#0C302A]'
                  }`}
                >
                  <Icon
                    size={17}
                    className={active ? 'text-[#0E4F4A]' : 'text-[#6B7E79]'}
                    aria-hidden="true"
                  />
                  <span className="truncate">{item.label}</span>
                </NavLink>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="border-t border-[#E3E7E2] p-3 space-y-1.5">
        <Link
          to="/"
          className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-medium text-[#526762] hover:bg-[#F6F5F1] hover:text-[#0C302A]"
        >
          <ArrowLeft size={15} aria-hidden="true" />
          Back to Saathi app
        </Link>
        <button
          type="button"
          onClick={() => void handleLogout()}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-medium text-[#B42318] hover:bg-[#FFF3F2]"
        >
          <LogOut size={15} aria-hidden="true" />
          Logout
        </button>
      </div>
    </div>
  );

  return (
    <AdminContext.Provider value={{ dashboard, loading, error, wsConnected, refresh }}>
      <div className="min-h-screen bg-[#F1EEE8] text-[#0C302A] flex">
        {/* Desktop Sidebar */}
        <aside className="hidden lg:block w-[262px] shrink-0 border-r border-[#D8DFD7] sticky top-0 h-[100dvh]">
          {sidebarContent}
        </aside>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex">
            <div
              className="fixed inset-0 bg-[#0C302A]/45"
              onClick={() => setMobileOpen(false)}
              aria-hidden="true"
            />
            <div className="relative z-10 w-[272px] max-w-[85vw] h-full shadow-2xl">
              {sidebarContent}
            </div>
          </div>
        )}

        {/* Main Column */}
        <div className="flex-1 min-w-0 flex flex-col">
          <header className="sticky top-0 z-30 h-[68px] bg-[#F8F6F2]/95 backdrop-blur border-b border-[#D8DFD7] px-4 sm:px-6 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="lg:hidden p-2 rounded-xl border border-[#C9D0C8] bg-white text-[#0C302A]"
                aria-label="Open admin navigation"
              >
                <Menu size={18} />
              </button>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF8E7] border border-[#E7C983] text-[#854A0E] px-2.5 sm:px-3 py-1 text-[11px] sm:text-[11.5px] font-bold tracking-wide min-w-0 truncate">
                <AlertTriangle size={13} className="shrink-0" aria-hidden="true" />
                <span className="sm:hidden truncate">SIMULATION — NO EMERGENCY</span>
                <span className="hidden sm:inline whitespace-nowrap">SIMULATION CONTROL — NO REAL EMERGENCIES</span>
              </span>
            </div>

            <div className="flex items-center gap-3 shrink-0">
              <span
                className={`hidden sm:inline-flex items-center gap-1.5 text-[12px] font-medium px-2.5 py-1 rounded-full border ${
                  wsConnected
                    ? 'bg-[#E6F2ED] border-[#B6D9CC] text-[#0E4F4A]'
                    : 'bg-white border-[#D8DFD7] text-[#526762]'
                }`}
              >
                <span
                  className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-[#0E4F4A]' : 'bg-[#8B9B96]'}`}
                />
                {wsConnected ? 'Live sync' : 'Reconnecting'}
              </span>
              <div className="hidden md:block text-right">
                <div className="text-[12.5px] font-semibold text-[#0C302A] leading-tight">
                  {user.name || 'Administrator'}
                </div>
                <div className="text-[11px] text-[#526762] leading-tight">Platform Admin</div>
              </div>
            </div>
          </header>

          <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1360px] w-full mx-auto">
            {children || <Outlet />}
          </main>
        </div>
      </div>
    </AdminContext.Provider>
  );
}
