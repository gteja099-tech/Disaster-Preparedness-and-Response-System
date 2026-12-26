import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { api, ApiError, describeApiError } from '../api/client';
import {
  createSyntheticPlanA,
  createSyntheticPlanB,
  SYNTHETIC_ALERTS,
  SYNTHETIC_DEMO_USER,
  SYNTHETIC_DEMO_USER_B,
} from '../fixtures/demoFixtures';
import type {
  AuthUser,
  CreatePlanPayload,
  Hazard,
  Lang,
  LocationId,
  OfficialAlert,
  Plan,
  PlanInput,
} from '../types/api';

interface AppContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  locationId: LocationId;
  setLocationId: (loc: LocationId) => void;
  selectedHazard: Hazard;
  setSelectedHazard: (h: Hazard) => void;
  online: boolean;
  user: AuthUser | null;
  authChecked: boolean;
  plansLoaded: boolean;
  demoMode: boolean;
  plans: Plan[];
  activePlan: Plan | null;
  setActivePlanId: (id: string) => void;
  alerts: OfficialAlert[];
  alertsStatus: string | null;
  alertsNotice: string | null;
  alertsError: string | null;
  backendReachable: boolean | null;
  lastError: string | null;
  clearLastError: () => void;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  loadDevPreview: (account: 'A' | 'B') => void;
  createPlan: (payload: CreatePlanPayload) => Promise<Plan>;
  updatePlan: (id: string, version: number, input: PlanInput, confirmReset?: boolean) => Promise<Plan>;
  deletePlan: (id: string) => Promise<void>;
  toggleChecklistItem: (planId: string, itemId: string, version: number, done: boolean) => Promise<Plan>;
  refreshPlan: (planId: string) => Promise<Plan | null>;
  refreshAlerts: (loc?: LocationId) => Promise<void>;
  replacePlanInState: (plan: Plan) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>('en');
  const [locationId, setLocationId] = useState<LocationId>('IN-AP-VSKP');
  const [selectedHazard, setSelectedHazard] = useState<Hazard>('flood');
  const [online, setOnline] = useState<boolean>(
    typeof navigator === 'undefined' ? true : navigator.onLine
  );
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [plansLoaded, setPlansLoaded] = useState(false);
  const [demoMode, setDemoMode] = useState(false);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [activePlanId, setActivePlanId] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<OfficialAlert[]>([]);
  const [alertsStatus, setAlertsStatus] = useState<string | null>(null);
  const [alertsNotice, setAlertsNotice] = useState<string | null>(null);
  const [alertsError, setAlertsError] = useState<string | null>(null);
  const [backendReachable, setBackendReachable] = useState<boolean | null>(null);
  const [lastError, setLastError] = useState<string | null>(null);

  useEffect(() => {
    const onOnline = () => setOnline(true);
    const onOffline = () => setOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    api
      .getHealth(controller.signal)
      .then(() => setBackendReachable(true))
      .catch(() => setBackendReachable(false));

    api
      .getMe(controller.signal)
      .then(async (me) => {
        try {
          const res = await api.listPlans(controller.signal);
          setPlans(res.items);
          if (res.items[0]) setActivePlanId(res.items[0].id);
        } catch {
          setPlans([]);
        }
        setUser(me);
        setPlansLoaded(true);
      })
      .catch(() => {
        setUser(null);
        setPlansLoaded(true);
      })
      .finally(() => setAuthChecked(true));

    return () => controller.abort();
  }, []);

  const refreshAlerts = useCallback(
    async (loc?: LocationId) => {
      const target = loc ?? locationId;
      if (demoMode) {
        setAlerts(SYNTHETIC_ALERTS);
        setAlertsStatus('demo');
        setAlertsNotice('Showing synthetic preview alerts.');
        setAlertsError(null);
        return;
      }
      try {
        const res = await api.getAlerts(target);
        setAlerts(res.items);
        setAlertsStatus(res.status ?? null);
        setAlertsNotice(res.notice ?? null);
        setAlertsError(null);
      } catch (err) {
        setAlerts([]);
        setAlertsStatus('unavailable');
        setAlertsNotice(null);
        setAlertsError(describeApiError(err));
      }
    },
    [locationId, demoMode]
  );

  const login = useCallback(async (email: string, password: string) => {
    setLastError(null);
    const me = await api.login(email, password);
    setDemoMode(false);
    setUser(me);
    setBackendReachable(true);
    const res = await api.listPlans();
    setPlans(res.items);
    setActivePlanId(res.items[0]?.id ?? null);
    setPlansLoaded(true);
  }, []);

  const register = useCallback(async (name: string, email: string, password: string) => {
    setLastError(null);
    const me = await api.register({ name, email, password });
    setDemoMode(false);
    setUser(me);
    setBackendReachable(true);
    setPlans([]);
    setActivePlanId(null);
    setPlansLoaded(true);
  }, []);

  const logout = useCallback(async () => {
    if (!demoMode) {
      await api.logout().catch(() => undefined);
    }
    setUser(null);
    setDemoMode(false);
    setPlans([]);
    setActivePlanId(null);
    setAlerts([]);
    setLastError(null);
  }, [demoMode]);

  const loadDevPreview = useCallback((account: 'A' | 'B') => {
    const nextUser = account === 'A' ? SYNTHETIC_DEMO_USER : SYNTHETIC_DEMO_USER_B;
    const nextPlan = account === 'A' ? createSyntheticPlanA() : createSyntheticPlanB();
    setDemoMode(true);
    setUser(nextUser);
    setLocationId(nextPlan.input.locationId);
    setSelectedHazard(nextPlan.input.hazard);
    setPlans([nextPlan]);
    setActivePlanId(nextPlan.id);
    setPlansLoaded(true);
    setAlerts(SYNTHETIC_ALERTS);
    setLastError(null);
  }, []);

  const replacePlanInState = useCallback((updated: Plan) => {
    setPlans((prev) => {
      const exists = prev.some((p) => p.id === updated.id);
      if (exists) return prev.map((p) => (p.id === updated.id ? updated : p));
      return [updated, ...prev];
    });
  }, []);

  const createPlan = useCallback(
    async (payload: CreatePlanPayload): Promise<Plan> => {
      if (demoMode) {
        const base = createSyntheticPlanA();
        const created: Plan = {
          ...base,
          id: `plan-demo-${Date.now()}`,
          title: payload.title,
          version: 1,
          input: { ...payload },
          createdAt: new Date().toISOString(),
          updatedAt: new Date().toISOString(),
        };
        setPlans((prev) => [created, ...prev]);
        setActivePlanId(created.id);
        return created;
      }
      const created = await api.createPlan(payload);
      setPlans((prev) => [created, ...prev]);
      setActivePlanId(created.id);
      return created;
    },
    [demoMode]
  );

  const updatePlan = useCallback(
    async (id: string, version: number, input: PlanInput, confirmReset = false): Promise<Plan> => {
      if (demoMode) {
        const current = plans.find((p) => p.id === id);
        if (!current) throw new ApiError(404, { code: 'NOT_FOUND' }, 'Plan not found');
        const updated: Plan = {
          ...current,
          version: current.version + 1,
          title: typeof input.title === 'string' ? input.title : current.title,
          input: structuredClone(input),
          updatedAt: new Date().toISOString(),
        };
        replacePlanInState(updated);
        return updated;
      }
      const updated = await api.updatePlan(id, version, input, confirmReset);
      replacePlanInState(updated);
      return updated;
    },
    [demoMode, plans, replacePlanInState]
  );

  const deletePlan = useCallback(
    async (id: string): Promise<void> => {
      if (!demoMode) {
        await api.deletePlan(id);
      }
      setPlans((prev) => {
        const next = prev.filter((p) => p.id !== id);
        if (activePlanId === id) {
          setActivePlanId(next[0]?.id ?? null);
        }
        return next;
      });
    },
    [demoMode, activePlanId]
  );

  const toggleChecklistItem = useCallback(
    async (planId: string, itemId: string, version: number, done: boolean): Promise<Plan> => {
      if (demoMode) {
        const current = plans.find((p) => p.id === planId);
        if (!current) throw new ApiError(404, { code: 'NOT_FOUND' }, 'Plan not found');
        const nextChecklist = current.checklist.map((c) =>
          c.id === itemId ? { ...c, done } : c
        );
        const updated: Plan = {
          ...current,
          version: current.version + 1,
          checklist: nextChecklist,
          doneCount: nextChecklist.filter((c) => c.done).length,
          updatedAt: new Date().toISOString(),
        };
        replacePlanInState(updated);
        return updated;
      }
      const updated = await api.patchChecklistItem(planId, itemId, version, done);
      replacePlanInState(updated);
      return updated;
    },
    [demoMode, plans, replacePlanInState]
  );

  const refreshPlan = useCallback(
    async (planId: string): Promise<Plan | null> => {
      if (demoMode) return plans.find((p) => p.id === planId) ?? null;
      try {
        const fresh = await api.getPlan(planId);
        replacePlanInState(fresh);
        return fresh;
      } catch (err) {
        setLastError(describeApiError(err));
        return null;
      }
    },
    [demoMode, plans, replacePlanInState]
  );

  const activePlan = useMemo(
    () => plans.find((p) => p.id === activePlanId) ?? plans[0] ?? null,
    [plans, activePlanId]
  );

  const value: AppContextValue = {
    lang,
    setLang,
    locationId,
    setLocationId,
    selectedHazard,
    setSelectedHazard,
    online,
    user,
    authChecked,
    plansLoaded,
    demoMode,
    plans,
    activePlan,
    setActivePlanId,
    alerts,
    alertsStatus,
    alertsNotice,
    alertsError,
    backendReachable,
    lastError,
    clearLastError: () => setLastError(null),
    login,
    register,
    logout,
    loadDevPreview,
    createPlan,
    updatePlan,
    deletePlan,
    toggleChecklistItem,
    refreshPlan,
    refreshAlerts,
    replacePlanInState,
  };

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
