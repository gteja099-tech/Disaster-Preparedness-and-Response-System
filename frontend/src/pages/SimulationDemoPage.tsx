import { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  FlaskConical,
  MapPin,
  RotateCcw,
  ShieldAlert,
  Users,
  Wind,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { safetyApi } from '../api/safetyClient';
import { PageContainer, PageTitle } from '../components/layout/PageContainer';
import { SafetyMap } from '../components/safety/SafetyMap';
import { EmptyState, NoticeBanner, StatusPill } from '../components/ui/SaathiUI';
import { useApp } from '../services/appContext';

export function SimulationDemoPage() {
  const { user } = useApp();
  const [state, setState] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!user) return;
    try {
      setState(await safetyApi.demoState());
    } catch (e: any) {
      setErr(e.message);
    }
  }, [user]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  if (!user) {
    return (
      <PageContainer size="md">
        <EmptyState
          icon={<FlaskConical size={24} />}
          title="Sign in to run the evaluator simulation"
          description="Simulation mode uses isolated isDemo records inside MongoDB to demonstrate real Shapely geofencing, WebSockets, demo SMS generation, check-ins, and SOS."
          action={<Link to="/login" className="btn-teal">Sign in</Link>}
        />
      </PageContainer>
    );
  }

  async function runStep(label: string, fn: () => Promise<any>) {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      await fn();
      await refresh();
      setMsg(label);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  const demoMembers = (state?.locations || []).filter((m: any) => m.isDemo && m.userId.startsWith('demo-'));
  const arjun = demoMembers.find((m: any) => m.displayName.includes('Arjun'));

  return (
    <PageContainer size="full" className="space-y-5">
      {/* Permanent visible simulation label */}
      <div className="bg-[#FFF8E7] border-2 border-[#D97706] rounded-2xl px-5 py-3.5 flex flex-wrap items-center justify-between gap-2 text-[#854A0E]">
        <div className="flex items-center gap-2.5 font-display font-extrabold text-[15px] tracking-[0.02em]">
          <FlaskConical size={19} aria-hidden="true" />
          SIMULATION MODE — NO REAL EMERGENCY
        </div>
        <span className="text-[13px] font-medium">
          Synthetic records only · Never sends real SMS · Disabled in production
        </span>
      </div>

      <PageTitle
        eyebrow="Evaluator Demonstration"
        title="Family Safety Network Simulation"
        description="Demonstrates the real Shapely geofencing engine, notification deduplication, demo SMS inbox, safety check-in, and SOS workflow using isolated demo records."
        actions={
          <button
            type="button"
            disabled={busy}
            onClick={() => runStep('Reset completed — only demo records removed.', () => safetyApi.demoReset())}
            className="btn-outline"
          >
            <RotateCcw size={15} /> Reset demo data
          </button>
        }
      />

      {err && <NoticeBanner tone="danger">{err}</NoticeBanner>}
      {msg && <NoticeBanner tone="success">{msg}</NoticeBanner>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-4 bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-2.5">
          <h2 className="font-display font-bold text-[17px] text-[#0C302A] mb-2">Guided demo steps</h2>

          <button type="button" disabled={busy} onClick={() => runStep('Created fictional Rao Family Circle with 3 simulated members.', () => safetyApi.demoSetup())} className="btn-teal w-full justify-start text-[14px]">
            <Users size={16} /> 1. Create fictional family circle
          </button>

          <button type="button" disabled={busy || !state?.family} onClick={() => runStep('Created fictional cyclone warning polygon (Coastal Visakhapatnam).', () => safetyApi.demoTriggerCyclone())} className="btn-outline w-full justify-start text-[14px]">
            <Wind size={16} /> 2. Trigger fictional cyclone polygon
          </button>

          <button
            type="button"
            disabled={busy || !arjun}
            onClick={() =>
              runStep(
                'Moved Arjun Rao inside the cyclone polygon — real Shapely geofence matched & generated demo SMS!',
                () => safetyApi.demoMoveMember(arjun.userId, 83.31, 17.72)
              )
            }
            className="btn-outline w-full justify-start text-[14px]"
          >
            <MapPin size={16} /> 3. Move Arjun inside warning zone
          </button>

          <button
            type="button"
            disabled={busy || !arjun}
            onClick={() =>
              runStep(
                'Arjun Rao confirmed safety (I’m Safe).',
                () => safetyApi.demoCheckin(arjun.userId, 'safe', 'Reached relative house safely (SIMULATION)')
              )
            }
            className="btn-outline w-full justify-start text-[14px]"
          >
            <CheckCircle2 size={16} /> 4. Confirm Arjun is Safe
          </button>

          <button
            type="button"
            disabled={busy || !arjun}
            onClick={() =>
              runStep(
                'Simulated SOS event created and broadcast over WebSocket.',
                () => safetyApi.demoSos(arjun.userId, 'Simulated power outage assistance request')
              )
            }
            className="btn-emergency w-full justify-start text-[14px]"
          >
            <ShieldAlert size={16} /> 5. Trigger simulated SOS
          </button>

          {state?.sos?.length > 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                runStep(
                  'Acknowledged simulated SOS event.',
                  () => safetyApi.acknowledgeSos(state.sos[0].id)
                )
              }
              className="btn-teal w-full justify-start text-[14px]"
            >
              <CheckCircle2 size={16} /> 6. Acknowledge simulated SOS
            </button>
          )}
        </div>

        <div className="lg:col-span-8 space-y-4">
          <SafetyMap
            center={[17.72, 83.27]}
            zoom={11}
            members={state?.locations || []}
            alerts={state?.alerts || []}
            showWarnings
            showFacilities={false}
            heightClass="h-[380px]"
          />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white border border-[#DCE2DC] rounded-2xl p-4 space-y-2">
              <h3 className="font-display font-bold text-[15.5px] text-[#0C302A]">
                Simulated Notifications ({state?.notifications?.length ?? 0})
              </h3>
              {(state?.notifications || []).slice(0, 4).map((n: any) => (
                <div key={n.id} className="p-2.5 rounded-xl bg-[#F8F8F6] border border-[#ECEFE9] text-[13px]">
                  <p className="font-semibold text-[#0C302A]">{n.title}</p>
                  <p className="text-[#526762]">{n.body}</p>
                </div>
              ))}
            </div>

            <div className="bg-white border border-[#DCE2DC] rounded-2xl p-4 space-y-2">
              <h3 className="font-display font-bold text-[15.5px] text-[#0C302A]">
                Demo SMS Inbox ({state?.outbox?.length ?? 0})
              </h3>
              {(state?.outbox || []).slice(0, 4).map((o: any) => (
                <div key={o.id} className="p-2.5 rounded-xl bg-[#FFF8E7] border border-[#E7C983] text-[13px]">
                  <StatusPill tone="warning">{o.status}</StatusPill>
                  <p className="text-[#0C302A] mt-1">{o.message}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </PageContainer>
  );
}
