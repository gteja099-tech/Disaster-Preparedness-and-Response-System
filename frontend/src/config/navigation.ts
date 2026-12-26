import type { LucideIcon } from 'lucide-react';
import {
  Activity,
  Bell,
  BookOpen,
  Boxes,
  Brain,
  CalendarClock,
  CheckSquare,
  ClipboardList,
  Compass,
  FilePlus2,
  FileText,
  FlaskConical,
  HardDriveDownload,
  HeartPulse,
  HelpCircle,
  History,
  Home,
  LayoutDashboard,
  Lock,
  Map as MapIcon,
  MapPin,
  MessageSquare,
  MessageSquareWarning,
  Navigation,
  PhoneCall,
  QrCode,
  Radar,
  ScanLine,
  SearchCheck,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Users,
  Wallet,
} from 'lucide-react';
import type { Hazard, Lang } from '../types/api';
import { DISASTER_BY_HAZARD } from '../utils/disasterMeta';

export interface NavItemConfig {
  id: string;
  label: string;
  icon: LucideIcon;
  to: string;
  category: string;
  requiresAuth?: boolean;
  translationKey?: string;
  match?: (pathname: string, search: string) => boolean;
}

export interface NavGroupConfig {
  id: string;
  label: string;
  defaultOpen?: boolean;
  items: NavItemConfig[];
}

export const SIDEBAR_NAV_GROUPS: NavGroupConfig[] = [
  {
    id: 'overview',
    label: 'Overview',
    defaultOpen: true,
    items: [
      {
        id: 'home',
        label: 'Home',
        icon: Home,
        to: '/',
        category: 'overview',
        translationKey: 'home',
        match: (p) => p === '/',
      },
      {
        id: 'dashboard',
        label: 'My Dashboard',
        icon: LayoutDashboard,
        to: '/dashboard',
        category: 'overview',
        requiresAuth: true,
        translationKey: 'dashboard',
        match: (p) => p === '/dashboard',
      },
    ],
  },
  {
    id: 'family-safety',
    label: 'Family Safety',
    items: [
      { id: 'family-circle', label: 'My Family Circle', icon: Users, to: '/family', category: 'family-safety', requiresAuth: true, match: (p) => p === '/family' },
      { id: 'family-map', label: 'Live Family Map', icon: MapIcon, to: '/family/map', category: 'family-safety', requiresAuth: true, match: (p) => p === '/family/map' },
      { id: 'safety-checkin', label: 'Safety Check-In', icon: ShieldCheck, to: '/family/checkin', category: 'family-safety', requiresAuth: true, match: (p) => p === '/family/checkin' },
      { id: 'sos', label: 'SOS Assistance', icon: ShieldAlert, to: '/family/sos', category: 'family-safety', match: (p) => p === '/family/sos' },
      { id: 'family-activity', label: 'Family Activity', icon: Activity, to: '/family/activity', category: 'family-safety', requiresAuth: true, match: (p) => p === '/family/activity' },
    ],
  },
  {
    id: 'monitoring',
    label: 'Disaster Monitoring',
    items: [
      { id: 'disaster-map', label: 'Live Disaster Map', icon: Radar, to: '/monitoring/map', category: 'monitoring', match: (p) => p === '/monitoring/map' },
      { id: 'my-location', label: 'My Location', icon: Navigation, to: '/monitoring/location', category: 'monitoring', requiresAuth: true, match: (p) => p === '/monitoring/location' },
      { id: 'saved-locations', label: 'Saved Locations', icon: MapPin, to: '/monitoring/saved-locations', category: 'monitoring', requiresAuth: true, match: (p) => p === '/monitoring/saved-locations' },
      { id: 'nearby-help', label: 'Nearby Help', icon: Compass, to: '/monitoring/nearby', category: 'monitoring', match: (p) => p === '/monitoring/nearby' },
      { id: 'monitoring-alerts', label: 'Official Alerts', icon: ShieldAlert, to: '/alerts', category: 'monitoring', match: (p) => p === '/alerts' },
    ],
  },
  {
    id: 'notifications',
    label: 'Notifications',
    items: [
      { id: 'alert-history', label: 'Alert History', icon: Bell, to: '/notifications', category: 'notifications', requiresAuth: true, match: (p) => p === '/notifications' },
      { id: 'sms-prefs', label: 'SMS Preferences', icon: MessageSquareWarning, to: '/notifications/sms', category: 'notifications', requiresAuth: true, match: (p) => p === '/notifications/sms' },
      { id: 'loc-privacy', label: 'Location Privacy', icon: Lock, to: '/notifications/privacy', category: 'notifications', requiresAuth: true, match: (p) => p === '/notifications/privacy' },
    ],
  },
  ...(import.meta.env.MODE !== 'production'
    ? [
        {
          id: 'demo',
          label: 'Simulation Demo',
          items: [
            { id: 'demo-sim', label: 'Evaluator Simulation', icon: FlaskConical, to: '/demo/simulation', category: 'demo', match: (p: string) => p === '/demo/simulation' },
          ],
        },
      ]
    : []),
  {
    id: 'preparedness',
    label: 'Preparedness',
    items: [
      {
        id: 'my-plan',
        label: 'My Family Plan',
        icon: ClipboardList,
        to: '/plan',
        category: 'preparedness',
        requiresAuth: true,
        match: (p) => p === '/plan' || (p.startsWith('/plans/') && !p.endsWith('/checklist')),
      },
      {
        id: 'create-plan',
        label: 'Create Family Plan',
        icon: FilePlus2,
        to: '/plan/new',
        category: 'preparedness',
        match: (p) => p === '/plan/new',
      },
      {
        id: 'checklist',
        label: 'Emergency Checklist',
        icon: CheckSquare,
        to: '/checklist',
        category: 'preparedness',
        requiresAuth: true,
        match: (p, s) =>
          (p === '/checklist' && !s.includes('tab=supplies') && !s.includes('tab=budget') && !s.includes('tab=expiry')) ||
          p.endsWith('/checklist'),
      },
      {
        id: 'contacts',
        label: 'Family Contacts',
        icon: Users,
        to: '/contacts',
        category: 'preparedness',
        requiresAuth: true,
        match: (p) => p === '/contacts',
      },
      {
        id: 'history',
        label: 'Plan History',
        icon: History,
        to: '/history',
        category: 'preparedness',
        requiresAuth: true,
        match: (p) => p === '/history',
      },
    ],
  },
  {
    id: 'safety',
    label: 'Safety Guidance',
    items: [
      {
        id: 'guides',
        label: 'Disaster Guides',
        icon: BookOpen,
        to: '/guides',
        category: 'safety',
        match: (p) => p === '/guides' || p.startsWith('/guides/'),
      },
      {
        id: 'first-aid',
        label: 'First Aid',
        icon: HeartPulse,
        to: '/first-aid',
        category: 'safety',
        match: (p) => p === '/first-aid',
      },
      {
        id: 'evacuation',
        label: 'Evacuation Guide',
        icon: Compass,
        to: '/evacuation',
        category: 'safety',
        match: (p) => p === '/evacuation',
      },
      {
        id: 'alerts',
        label: 'Official Alerts',
        icon: ShieldAlert,
        to: '/alerts',
        category: 'safety',
        match: (p) => p === '/alerts',
      },
    ],
  },
  {
    id: 'ai',
    label: 'AI Tools',
    items: [
      {
        id: 'ask-saathi',
        label: 'Ask Saathi',
        icon: MessageSquare,
        to: '/assistant',
        category: 'ai',
        translationKey: 'askSaathi',
        match: (p) => p === '/assistant',
      },
      {
        id: 'kit-scanner',
        label: 'Emergency Kit Scanner',
        icon: ScanLine,
        to: '/tools/kit-scanner',
        category: 'ai',
        requiresAuth: true,
        match: (p) => p === '/tools/kit-scanner',
      },
      {
        id: 'misinformation',
        label: 'Misinformation Checker',
        icon: SearchCheck,
        to: '/tools/misinformation',
        category: 'ai',
        match: (p) => p === '/tools/misinformation',
      },
      {
        id: 'document-simplifier',
        label: 'Document Simplifier',
        icon: FileText,
        to: '/tools/document-simplifier',
        category: 'ai',
        requiresAuth: true,
        match: (p) => p === '/tools/document-simplifier',
      },
    ],
  },
  {
    id: 'practice',
    label: 'Family Practice',
    items: [
      {
        id: 'simulation',
        label: 'Disaster Simulation',
        icon: Users,
        to: '/practice/simulation',
        category: 'practice',
        requiresAuth: true,
        match: (p) => p === '/practice' || p === '/practice/simulation',
      },
      {
        id: 'stress-test',
        label: 'Family Stress Test',
        icon: Activity,
        to: '/practice/stress-test',
        category: 'practice',
        requiresAuth: true,
        match: (p) => p === '/practice/stress-test',
      },
      {
        id: 'memory',
        label: 'Memory Challenge',
        icon: Brain,
        to: '/practice/memory',
        category: 'practice',
        requiresAuth: true,
        match: (p) => p === '/practice/memory',
      },
    ],
  },
  {
    id: 'supplies',
    label: 'Emergency Supplies',
    items: [
      {
        id: 'inventory',
        label: 'My Inventory',
        icon: Boxes,
        to: '/checklist?tab=supplies',
        category: 'supplies',
        requiresAuth: true,
        match: (p, s) => p === '/checklist' && s.includes('tab=supplies'),
      },
      {
        id: 'budget',
        label: 'Budget Planner',
        icon: Wallet,
        to: '/tools/budget',
        category: 'supplies',
        requiresAuth: true,
        match: (p, s) => p === '/tools/budget' || (p === '/checklist' && s.includes('tab=budget')),
      },
      {
        id: 'expiry',
        label: 'Expiry Tracker',
        icon: CalendarClock,
        to: '/tools/expiry',
        category: 'supplies',
        requiresAuth: true,
        match: (p, s) => p === '/tools/expiry' || (p === '/checklist' && s.includes('tab=expiry')),
      },
    ],
  },
  {
    id: 'resources',
    label: 'Resources',
    items: [
      {
        id: 'qr-card',
        label: 'Emergency QR Card',
        icon: QrCode,
        to: '/tools/qr-card',
        category: 'resources',
        match: (p) => p === '/tools/qr-card',
      },
      {
        id: 'offline',
        label: 'Offline Resources',
        icon: HardDriveDownload,
        to: '/offline',
        category: 'resources',
        match: (p) => p === '/offline' || p === '/offline-fallback',
      },
      {
        id: 'helplines',
        label: 'Emergency Helplines',
        icon: PhoneCall,
        to: '/alerts#helplines',
        category: 'resources',
        match: () => false,
      },
      {
        id: 'help',
        label: 'Help and Sources',
        icon: HelpCircle,
        to: '/help',
        category: 'resources',
        match: (p) => p === '/help',
      },
    ],
  },
];

export const ACCOUNT_SETTINGS_ITEM: NavItemConfig = {
  id: 'settings',
  label: 'Profile and Settings',
  icon: Settings,
  to: '/settings',
  category: 'account',
  match: (p) => p === '/settings',
};

export function isNavItemActive(item: NavItemConfig, pathname: string, search: string): boolean {
  if (item.match) return item.match(pathname, search);
  return pathname === item.to;
}

export function findActiveGroupId(pathname: string, search: string): string | null {
  for (const group of SIDEBAR_NAV_GROUPS) {
    if (group.items.some((item) => isNavItemActive(item, pathname, search))) {
      return group.id;
    }
  }
  if (pathname === '/tools') return 'ai';
  return null;
}

export function resolveRouteMeta(
  pathname: string,
  search: string,
  lang: Lang
): { title: string; breadcrumb?: string } {
  if (pathname.startsWith('/guides/')) {
    const hazard = pathname.replace('/guides/', '') as Hazard;
    const meta = DISASTER_BY_HAZARD[hazard];
    if (meta) {
      return { title: meta.guideTitle[lang], breadcrumb: 'Safety Guidance' };
    }
  }
  if (pathname === '/tools') {
    return { title: 'Preparedness Tools', breadcrumb: 'Resources' };
  }
  if (pathname === '/login') {
    return { title: 'Sign in', breadcrumb: 'Account' };
  }
  if (pathname === '/register') {
    return { title: 'Create account', breadcrumb: 'Account' };
  }
  if (isNavItemActive(ACCOUNT_SETTINGS_ITEM, pathname, search)) {
    return { title: 'Profile & Settings', breadcrumb: 'Account' };
  }
  for (const group of SIDEBAR_NAV_GROUPS) {
    for (const item of group.items) {
      if (isNavItemActive(item, pathname, search)) {
        return {
          title: item.label,
          breadcrumb: item.id === 'home' ? undefined : group.label,
        };
      }
    }
  }
  return { title: 'Saathi' };
}

export function translateSidebarLabel(item: NavItemConfig, lang: Lang): string {
  if (lang === 'en') return item.label;
  const map: Record<string, Record<Exclude<Lang, 'en'>, string>> = {
    home: { hi: 'होम', te: 'హోమ్' },
    dashboard: { hi: 'मेरा डैशबोर्ड', te: 'నా డ్యాష్‌బోర్డ్' },
    'ask-saathi': { hi: 'साथी से पूछें', te: 'సాథిని అడగండి' },
    guides: { hi: 'आपदा गाइड', te: 'విపత్తు గైడ్‌లు' },
    alerts: { hi: 'आधिकारिक अलर्ट', te: 'అధికారిక హెచ్చరికలు' },
    settings: { hi: 'प्रोफ़ाइल और सेटिंग्स', te: 'ప్రొఫైల్ & సెట్టింగ్‌లు' },
  };
  return map[item.id]?.[lang] ?? item.label;
}
