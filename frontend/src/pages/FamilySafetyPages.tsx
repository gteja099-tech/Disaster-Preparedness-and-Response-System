import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCopy,
  List,
  LogOut,
  Map as MapIcon,
  Phone,
  Plus,
  QrCode,
  RefreshCw,
  ShieldAlert,
  Trash2,
  UserPlus,
  Users,
} from 'lucide-react';
import QRCode from 'qrcode';
import { Link } from 'react-router-dom';
import {
  openFamilyWebSocket,
  safetyApi,
  type CheckinItem,
  type DisasterAlertDoc,
  type FamilyGroup,
  type FamilyInvite,
  type SharedMemberLocation,
  type SosEvent,
} from '../api/safetyClient';
import { PageContainer, PageTitle } from '../components/layout/PageContainer';
import { SafetyMap } from '../components/safety/SafetyMap';
import { EmptyState, NoticeBanner, StatusPill } from '../components/ui/SaathiUI';
import { useApp } from '../services/appContext';

function SignInRequired({ title }: { title: string }) {
  return (
    <PageContainer size="md">
      <EmptyState
        icon={<Users size={24} />}
        title={title}
        description="Sign in with your individual account to access private family groups, check-ins, and location sharing. Emergency numbers (112) remain available without signing in."
        action={
          <>
            <Link to="/login" className="btn-teal">Sign in</Link>
            <Link to="/alerts" className="btn-outline">Emergency help (112)</Link>
          </>
        }
      />
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 1. My Family Circle (/family)
// ------------------------------------------------------------------ #
export function FamilyCirclePage() {
  const { user } = useApp();
  const [families, setFamilies] = useState<FamilyGroup[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<FamilyGroup | null>(null);
  const [newName, setNewName] = useState('');
  const [joinToken, setJoinToken] = useState('');
  const [invite, setInvite] = useState<FamilyInvite | null>(null);
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadFamilies = useCallback(async () => {
    if (!user) return;
    try {
      const res = await safetyApi.listFamilies();
      setFamilies(res.items);
      if (res.items.length > 0) {
        setSelectedId((prev) => prev && res.items.some((f) => f.id === prev) ? prev : res.items[0].id);
      } else {
        setSelectedId(null);
        setDetail(null);
      }
    } catch (e: any) {
      setErr(e.message);
    }
  }, [user]);

  useEffect(() => {
    void loadFamilies();
  }, [loadFamilies]);

  useEffect(() => {
    if (!selectedId || !user) return;
    safetyApi.getFamily(selectedId).then(setDetail).catch((e) => setErr(e.message));
  }, [selectedId, user]);

  if (!user) return <SignInRequired title="Sign in to open your Family Circle" />;

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setMsg(null);
    try {
      const created = await safetyApi.createFamily({ name: newName.trim() });
      setNewName('');
      setMsg(`Created "${created.name}".`);
      await loadFamilies();
      setSelectedId(created.id);
    } catch (e: any) {
      setErr(e.message);
    }
  }

  async function handleJoin(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setMsg(null);
    try {
      const res = await safetyApi.joinFamily(joinToken.trim());
      setJoinToken('');
      setMsg(`Joined "${res.family.name}".`);
      await loadFamilies();
      setSelectedId(res.family.id);
    } catch (e: any) {
      setErr(e.message);
    }
  }

  async function handleCreateInvite() {
    if (!detail) return;
    setErr(null);
    try {
      const inv = await safetyApi.createInvite(detail.id, { role: 'member', expiresInHours: 24, singleUse: true });
      setInvite(inv);
      const joinLink = `${window.location.origin}/family?invite=${encodeURIComponent(inv.token || '')}`;
      const qr = await QRCode.toDataURL(joinLink, { width: 180, margin: 1 });
      setQrUrl(qr);
      const fresh = await safetyApi.getFamily(detail.id);
      setDetail(fresh);
    } catch (e: any) {
      setErr(e.message);
    }
  }

  async function handleRemoveMember(userId: string) {
    if (!detail) return;
    try {
      await safetyApi.removeMember(detail.id, userId);
      setDetail(await safetyApi.getFamily(detail.id));
      await loadFamilies();
    } catch (e: any) {
      setErr(e.message);
    }
  }

  async function handleDeleteGroup() {
    if (!detail || !window.confirm(`Delete "${detail.name}" and remove all memberships?`)) return;
    try {
      await safetyApi.deleteFamily(detail.id);
      setInvite(null);
      setQrUrl(null);
      await loadFamilies();
    } catch (e: any) {
      setErr(e.message);
    }
  }

  return (
    <PageContainer size="xl" className="space-y-6">
      <PageTitle
        eyebrow="Family Safety"
        title="My Family Circle"
        description="Create a private group so consenting family members can coordinate check-ins, share locations on their own terms, and send SOS alerts."
        actions={
          <div className="flex flex-wrap gap-2">
            <Link to="/family/map" className="btn-outline"><MapIcon size={15} /> Live Family Map</Link>
            <Link to="/family/sos" className="btn-emergency"><ShieldAlert size={15} /> SOS</Link>
          </div>
        }
      />

      {err && <NoticeBanner tone="danger">{err}</NoticeBanner>}
      {msg && <NoticeBanner tone="success">{msg}</NoticeBanner>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Create / Join */}
        <div className="lg:col-span-5 space-y-5">
          <form onSubmit={handleCreate} className="bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-3">
            <h2 className="font-display font-bold text-[18px] text-[#0C302A] flex items-center gap-2">
              <Plus size={18} className="text-[#0E4F4A]" /> Create a family group
            </h2>
            <div className="field">
              <label htmlFor="fam-name">Group name</label>
              <input id="fam-name" required minLength={2} placeholder="e.g. Sharma Family" value={newName} onChange={(e) => setNewName(e.target.value)} />
            </div>
            <button type="submit" className="btn-teal w-full">Create group</button>
          </form>

          <form onSubmit={handleJoin} className="bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-3">
            <h2 className="font-display font-bold text-[18px] text-[#0C302A] flex items-center gap-2">
              <UserPlus size={18} className="text-[#0E4F4A]" /> Join with an invite code
            </h2>
            <div className="field">
              <label htmlFor="join-tok">Invitation token</label>
              <input id="join-tok" required placeholder="Paste single-use invite token" value={joinToken} onChange={(e) => setJoinToken(e.target.value)} />
            </div>
            <button type="submit" className="btn-outline w-full">Join group</button>
          </form>

          {families.length > 0 && (
            <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-2.5">
              <h2 className="font-display font-bold text-[16px] text-[#0C302A]">Your groups</h2>
              {families.map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => { setSelectedId(f.id); setInvite(null); setQrUrl(null); }}
                  className={`w-full text-left px-4 py-3 rounded-xl border transition-colors cursor-pointer flex items-center justify-between ${
                    f.id === selectedId
                      ? 'bg-[#E6F2ED] border-[#0E4F4A] text-[#0E4F4A]'
                      : 'bg-[#F8F8F6] border-[#DCE2DC] text-[#0C302A] hover:border-[#0E4F4A]'
                  }`}
                >
                  <div>
                    <p className="font-semibold text-[15px]">{f.name}</p>
                    <p className="text-[12.5px] text-[#526762] capitalize">{f.role} · {f.memberCount ?? 1} member(s)</p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Selected group detail */}
        <div className="lg:col-span-7 space-y-5">
          {!detail ? (
            <EmptyState
              icon={<Users size={24} />}
              title="No family group selected"
              description="Create your first private family circle or join one with a secure single-use invitation code."
            />
          ) : (
            <div className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <StatusPill tone="success">{detail.role}</StatusPill>
                  <h2 className="font-display font-bold text-[22px] text-[#0C302A] mt-2">{detail.name}</h2>
                  <p className="text-[13.5px] text-[#526762] mt-0.5">
                    Admins cannot turn on another member&apos;s location sharing. Every person chooses independently.
                  </p>
                </div>
                {detail.role === 'owner' && (
                  <button type="button" onClick={handleDeleteGroup} className="btn-outline text-[#B42318] border-[#F0B4AE] text-[13.5px]">
                    <Trash2 size={14} /> Delete group
                  </button>
                )}
              </div>

              {(detail.role === 'owner' || detail.role === 'admin') && (
                <div className="p-4 rounded-xl bg-[#F8F8F6] border border-[#DCE2DC] space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold text-[15px] text-[#0C302A]">Invite a family member</p>
                    <button type="button" onClick={handleCreateInvite} className="btn-teal text-[13.5px] py-1.5 px-3.5 min-h-[38px]">
                      <QrCode size={15} /> Generate single-use invite
                    </button>
                  </div>
                  {invite?.token && (
                    <div className="flex flex-col sm:flex-row gap-4 items-start pt-2">
                      {qrUrl && <img src={qrUrl} alt="Family group join QR code" className="w-[140px] h-[140px] rounded-xl border border-[#DCE2DC] bg-white p-1.5" />}
                      <div className="space-y-2 min-w-0 flex-1">
                        <p className="text-[13px] text-[#526762]">Single-use invite token (shown once — stored hashed only):</p>
                        <code className="block text-[12px] bg-white border border-[#DCE2DC] rounded-lg p-2.5 break-all">{invite.token}</code>
                        <button
                          type="button"
                          onClick={() => navigator.clipboard?.writeText(invite.token || '')}
                          className="btn-outline text-[13px] py-1 px-3 min-h-[36px]"
                        >
                          <ClipboardCopy size={13} /> Copy token
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}

              <div>
                <h3 className="font-display font-bold text-[17px] text-[#0C302A] mb-3">
                  Members ({detail.members?.length ?? 0})
                </h3>
                <ul className="divide-y divide-[#ECEFE9]">
                  {(detail.members || []).map((m) => (
                    <li key={m.userId} className="py-3 flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="font-semibold text-[15px] text-[#0C302A]">
                          {m.displayName} {m.userId === user.id && <span className="text-[12.5px] text-[#526762]">(You)</span>}
                        </p>
                        <p className="text-[13px] text-[#526762] capitalize">{m.role} · {m.status}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {m.userId !== user.id && m.role !== 'owner' && (detail.role === 'owner' || detail.role === 'admin') && (
                          <button type="button" onClick={() => handleRemoveMember(m.userId)} className="btn-outline text-[13px] py-1 px-3 min-h-[34px] text-[#B42318] border-[#F0B4AE]">
                            Remove
                          </button>
                        )}
                        {m.userId === user.id && m.role !== 'owner' && (
                          <button type="button" onClick={() => handleRemoveMember(m.userId)} className="btn-outline text-[13px] py-1 px-3 min-h-[34px]">
                            <LogOut size={13} /> Leave
                          </button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 2. Live Family Map (/family/map)
// ------------------------------------------------------------------ #
export function LiveFamilyMapPage() {
  const { user } = useApp();
  const [families, setFamilies] = useState<FamilyGroup[]>([]);
  const [familyId, setFamilyId] = useState<string | null>(null);
  const [members, setMembers] = useState<SharedMemberLocation[]>([]);
  const [alerts, setAlerts] = useState<DisasterAlertDoc[]>([]);
  const [selected, setSelected] = useState<SharedMemberLocation | null>(null);
  const [focus, setFocus] = useState<[number, number] | null>(null);
  const [viewMode, setViewMode] = useState<'map' | 'list'>('map');
  const [showWarnings, setShowWarnings] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);

  const loadData = useCallback(async (fid: string) => {
    const [locRes, alRes] = await Promise.all([
      safetyApi.getFamilyLocations(fid),
      safetyApi.getCurrentAlerts(false),
    ]);
    setMembers(locRes.items);
    setAlerts(alRes.items);
  }, []);

  useEffect(() => {
    if (!user) return;
    safetyApi.listFamilies().then((r) => {
      setFamilies(r.items);
      if (r.items[0]) setFamilyId(r.items[0].id);
    }).catch(() => undefined);
  }, [user]);

  useEffect(() => {
    if (!familyId || !user) return;
    void loadData(familyId);
    const closeWs = openFamilyWebSocket(familyId, () => {
      void loadData(familyId);
    });
    const poll = window.setInterval(() => void loadData(familyId), 30000);
    return () => {
      closeWs();
      window.clearInterval(poll);
    };
  }, [familyId, user, loadData]);

  if (!user) return <SignInRequired title="Sign in to view the Live Family Map" />;

  return (
    <PageContainer size="full" className="space-y-5">
      <PageTitle
        eyebrow="Family Safety"
        title="Live Family Map"
        description="Displays only consenting family members sharing their location. Being outside a warning area never guarantees safety."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {families.length > 0 && (
              <select
                aria-label="Family group"
                value={familyId ?? ''}
                onChange={(e) => setFamilyId(e.target.value)}
                className="bg-white border border-[#C9D0C8] rounded-full px-3.5 h-[40px] text-[14px] font-medium"
              >
                {families.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
              </select>
            )}
            <button type="button" onClick={() => setShowWarnings((v) => !v)} className="btn-outline text-[13.5px] py-1.5 px-3.5 min-h-[40px]">
              {showWarnings ? 'Hide warnings' : 'Show warnings'}
            </button>
            <button type="button" onClick={() => setViewMode((v) => (v === 'map' ? 'list' : 'map'))} className="btn-outline text-[13.5px] py-1.5 px-3.5 min-h-[40px]">
              {viewMode === 'map' ? <><List size={15} /> List view</> : <><MapIcon size={15} /> Map view</>}
            </button>
            <button type="button" onClick={() => familyId && void loadData(familyId)} className="btn-outline text-[13.5px] py-1.5 px-3 min-h-[40px]">
              <RefreshCw size={14} /> Refresh
            </button>
          </div>
        }
      />

      {msg && <NoticeBanner tone="success">{msg}</NoticeBanner>}

      {families.length === 0 ? (
        <EmptyState
          icon={<MapIcon size={24} />}
          title="No family circle yet"
          description="Create a family group first, then share your own location from My Location with explicit consent."
          action={<Link to="/family" className="btn-teal">Open Family Circle</Link>}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <div className="lg:col-span-8">
            {viewMode === 'map' ? (
              <SafetyMap
                members={members}
                alerts={alerts}
                showWarnings={showWarnings}
                focusPoint={focus}
                onMemberClick={(m) => {
                  setSelected(m);
                  if (m.lat != null && m.lon != null) setFocus([m.lat, m.lon]);
                }}
              />
            ) : (
              <div className="bg-white border border-[#DCE2DC] rounded-2xl p-5">
                <ul className="divide-y divide-[#ECEFE9]">
                  {members.map((m) => (
                    <li key={m.userId} className="py-3 flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="font-semibold text-[#0C302A]">{m.displayName}</p>
                        <p className="text-[13px] text-[#526762]">
                          {m.sharingEnabled
                            ? m.isStale
                              ? 'Location update stale'
                              : `Sharing (${m.precision})`
                            : 'Location sharing disabled'}
                        </p>
                      </div>
                      <StatusPill tone={m.sosActive ? 'danger' : m.safetyStatus === 'safe' ? 'success' : 'neutral'}>
                        {m.sosActive ? 'SOS active' : m.safetyStatus?.replace('_', ' ') || 'Awaiting'}
                      </StatusPill>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <p className="text-[12.5px] text-[#526762] mt-2">
              Browser location updates pause when a tab is hidden, suspended, or closed.
            </p>
          </div>

          <aside className="lg:col-span-4 bg-white border border-[#DCE2DC] rounded-2xl p-5 space-y-4">
            <h2 className="font-display font-bold text-[18px] text-[#0C302A]">Family members ({members.length})</h2>
            <ul className="space-y-2.5">
              {members.map((m) => (
                <li
                  key={m.userId}
                  onClick={() => {
                    setSelected(m);
                    if (m.lat != null && m.lon != null) setFocus([m.lat, m.lon]);
                  }}
                  className={`p-3.5 rounded-xl border cursor-pointer transition-colors ${
                    selected?.userId === m.userId ? 'border-[#0E4F4A] bg-[#E6F2ED]' : 'border-[#DCE2DC] bg-[#F8F8F6] hover:border-[#0E4F4A]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold text-[15px] text-[#0C302A]">{m.displayName}</p>
                    <StatusPill tone={m.sosActive ? 'danger' : m.safetyStatus === 'safe' ? 'success' : m.isStale ? 'warning' : 'neutral'}>
                      {m.sosActive ? 'SOS' : m.safetyStatus ? m.safetyStatus.replace('_', ' ') : m.sharingEnabled ? 'Sharing' : 'Off'}
                    </StatusPill>
                  </div>
                  <p className="text-[12.5px] text-[#526762] mt-1">
                    {m.sharingEnabled && m.accuracyMeters != null
                      ? `Accuracy ±${Math.round(m.accuracyMeters)}m${m.isStale ? ' · Stale' : ''}`
                      : m.paused
                      ? 'Sharing paused'
                      : 'Location sharing disabled'}
                  </p>
                </li>
              ))}
            </ul>

            {selected && familyId && selected.userId !== user.id && (
              <div className="pt-3 border-t border-[#ECEFE9] space-y-2">
                <button
                  type="button"
                  onClick={async () => {
                    await safetyApi.requestCheckin({ familyId, targetUserId: selected.userId });
                    setMsg(`Safety check-in requested from ${selected.displayName}.`);
                  }}
                  className="btn-teal w-full text-[14px]"
                >
                  Request safety update
                </button>
              </div>
            )}

            <Link to="/monitoring/location" className="btn-outline w-full text-[14px]">
              Manage my location sharing
            </Link>
          </aside>
        </div>
      )}
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 3. Smart Family Safety Check-In (/family/checkin)
// ------------------------------------------------------------------ #
export function SafetyCheckinPage() {
  const { user } = useApp();
  const [families, setFamilies] = useState<FamilyGroup[]>([]);
  const [familyId, setFamilyId] = useState<string | null>(null);
  const [items, setItems] = useState<CheckinItem[]>([]);
  const [summary, setSummary] = useState({ safe: 0, help_needed: 0, awaiting: 0, unavailable: 0 });
  const [note, setNote] = useState('');
  const [msg, setMsg] = useState<string | null>(null);

  const loadCheckins = useCallback(async (fid: string) => {
    const res = await safetyApi.listCheckins(fid);
    setItems(res.items);
    setSummary(res.summary);
  }, []);

  useEffect(() => {
    if (!user) return;
    safetyApi.listFamilies().then((r) => {
      setFamilies(r.items);
      if (r.items[0]) setFamilyId(r.items[0].id);
    }).catch(() => undefined);
  }, [user]);

  useEffect(() => {
    if (familyId) void loadCheckins(familyId);
  }, [familyId, loadCheckins]);

  if (!user) return <SignInRequired title="Sign in for Family Safety Check-In" />;

  async function respond(status: 'safe' | 'help_needed' | 'cannot_move' | 'contact_me') {
    if (!familyId) return;
    await safetyApi.respondCheckin({ familyId, status, note });
    setNote('');
    setMsg(`Your status (${status.replace('_', ' ')}) has been recorded with a timestamp.`);
    await loadCheckins(familyId);
  }

  return (
    <PageContainer size="lg" className="space-y-6">
      <PageTitle
        eyebrow="Family Safety"
        title="Safety Check-In"
        description="Confirm your own status clearly for your family, or request an update. No response never automatically means someone is unsafe."
      />

      {msg && <NoticeBanner tone="success">{msg}</NoticeBanner>}

      {families.length === 0 ? (
        <EmptyState icon={<CheckCircle2 size={24} />} title="Join or create a family group first" description="Check-ins are shared privately inside your family circle." action={<Link to="/family" className="btn-teal">Go to Family Circle</Link>} />
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              { label: 'Confirmed safe', count: summary.safe, cls: 'text-[#0E4F4A]' },
              { label: 'Help requested', count: summary.help_needed, cls: 'text-[#B42318]' },
              { label: 'Awaiting response', count: summary.awaiting, cls: 'text-[#854A0E]' },
              { label: 'No response received', count: summary.unavailable, cls: 'text-[#526762]' },
            ].map((b) => (
              <div key={b.label} className="bg-white border border-[#DCE2DC] rounded-2xl p-4">
                <p className={`font-display font-extrabold text-[28px] tabular-nums leading-none ${b.cls}`}>{b.count}</p>
                <p className="text-[13px] text-[#526762] mt-1.5">{b.label}</p>
              </div>
            ))}
          </div>

          <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-4">
            <h2 className="font-display font-bold text-[19px] text-[#0C302A]">Share my current status</h2>
            <div className="field">
              <label htmlFor="ci-note">Optional short note</label>
              <input id="ci-note" placeholder="e.g. At home with family, power out" value={note} onChange={(e) => setNote(e.target.value)} />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <button type="button" onClick={() => respond('safe')} className="btn-teal py-3.5 text-[16px]"><CheckCircle2 size={18} /> I&apos;m Safe</button>
              <button type="button" onClick={() => respond('help_needed')} className="btn-emergency py-3.5 text-[16px]"><AlertTriangle size={18} /> I Need Help</button>
              <button type="button" onClick={() => respond('cannot_move')} className="btn-outline py-3.5 text-[15.5px] border-[#F0B4AE] text-[#B42318]">I Cannot Move</button>
              <button type="button" onClick={() => respond('contact_me')} className="btn-outline py-3.5 text-[15.5px]">Contact Me</button>
            </div>
          </section>

          <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <h2 className="font-display font-bold text-[18px] text-[#0C302A]">Recent check-in history</h2>
              <button
                type="button"
                onClick={async () => {
                  if (!familyId) return;
                  await safetyApi.requestCheckin({ familyId });
                  setMsg('Safety check-in request sent to family members.');
                  await loadCheckins(familyId);
                }}
                className="btn-outline text-[13.5px] py-1.5 px-3.5 min-h-[38px]"
              >
                Request family update
              </button>
            </div>
            <ul className="divide-y divide-[#ECEFE9]">
              {items.length === 0 ? (
                <li className="py-4 text-[14.5px] text-[#526762]">No check-ins recorded yet.</li>
              ) : (
                items.map((c) => (
                  <li key={c.id} className="py-3 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-semibold text-[15px] text-[#0C302A]">{c.displayName}</p>
                      <p className="text-[13px] text-[#526762]">{c.note || 'No note'} · {c.respondedAt || c.createdAt}</p>
                    </div>
                    <StatusPill tone={c.status === 'safe' ? 'success' : c.status === 'awaiting' ? 'warning' : 'danger'}>
                      {c.status.replace('_', ' ')}
                    </StatusPill>
                  </li>
                ))
              )}
            </ul>
          </section>
        </>
      )}
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 4. One-Tap SOS Assistance (/family/sos)
// ------------------------------------------------------------------ #
export function SosPage() {
  const { user } = useApp();
  const [active, setActive] = useState<SosEvent[]>([]);
  const [message, setMessage] = useState('');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [includeLocation, setIncludeLocation] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const loadActive = useCallback(async () => {
    if (!user) return;
    const res = await safetyApi.listActiveSos();
    setActive(res.items);
  }, [user]);

  useEffect(() => {
    void loadActive();
  }, [loadActive]);

  async function handleConfirmSos() {
    setBusy(true);
    setNotice(null);
    let coords: { lon?: number; lat?: number; accuracyMeters?: number } = {};
    if (includeLocation && navigator.geolocation) {
      await new Promise<void>((resolve) => {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            coords = { lon: pos.coords.longitude, lat: pos.coords.latitude, accuracyMeters: pos.coords.accuracy };
            resolve();
          },
          () => resolve(),
          { enableHighAccuracy: true, timeout: 4000 }
        );
      });
    }
    try {
      const created = await safetyApi.triggerSos({ message: message.trim(), ...coords });
      setConfirmOpen(false);
      setMessage('');
      setNotice(created.disclaimer || 'SOS broadcast to your family circle.');
      await loadActive();
    } finally {
      setBusy(false);
    }
  }

  return (
    <PageContainer size="lg" className="space-y-6">
      <PageTitle
        eyebrow="Urgent family alert"
        title="SOS Assistance"
        description="Alert your family circle immediately. Always call 112 directly for police, fire, or medical emergencies."
      />

      {/* Direct emergency services always visible */}
      <div className="bg-[#FFF3F2] border border-[#F0B4AE] rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="font-display font-bold text-[19px] text-[#B42318]">
            Family SOS does NOT automatically contact 112, police, or ambulance.
          </p>
          <p className="text-[14px] text-[#8E2A22] mt-0.5">In immediate life-safety danger, dial official emergency services right now.</p>
        </div>
        <a href="tel:112" className="btn-emergency"><Phone size={16} /> Call 112 Now</a>
      </div>

      {!user ? (
        <SignInRequired title="Sign in to notify your family circle" />
      ) : (
        <>
          {notice && <NoticeBanner tone="warning">{notice}</NoticeBanner>}

          <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-4">
            <h2 className="font-display font-bold text-[20px] text-[#0C302A]">Request family assistance</h2>
            <div className="field">
              <label htmlFor="sos-msg">Optional message for your family</label>
              <input id="sos-msg" placeholder="e.g. Water entering ground floor, need help" value={message} onChange={(e) => setMessage(e.target.value)} />
            </div>
            <label className="flex items-center gap-2.5 text-[14.5px] cursor-pointer">
              <input type="checkbox" checked={includeLocation} onChange={(e) => setIncludeLocation(e.target.checked)} className="w-4 h-4 accent-[#B42318]" />
              <span>Attach my current location (if browser permission allows)</span>
            </label>

            {!confirmOpen ? (
              <button type="button" onClick={() => setConfirmOpen(true)} className="btn-emergency py-4 px-7 text-[17px]">
                <ShieldAlert size={20} /> Activate Family SOS
              </button>
            ) : (
              <div className="p-4 rounded-xl bg-[#FFF3F2] border border-[#F0B4AE] space-y-3">
                <p className="font-semibold text-[#B42318]">Confirm: Send an active SOS request to all members in your family groups?</p>
                <div className="flex flex-wrap gap-2.5">
                  <button type="button" disabled={busy} onClick={handleConfirmSos} className="btn-emergency">
                    {busy ? 'Sending…' : 'Yes, send SOS now'}
                  </button>
                  <button type="button" onClick={() => setConfirmOpen(false)} className="btn-outline">Cancel</button>
                </div>
              </div>
            )}
          </section>

          <section className="bg-white border border-[#DCE2DC] rounded-2xl p-6 space-y-3">
            <h2 className="font-display font-bold text-[18px] text-[#0C302A]">Active SOS events ({active.length})</h2>
            {active.length === 0 ? (
              <p className="text-[14.5px] text-[#526762]">No active SOS requests.</p>
            ) : (
              <ul className="space-y-3">
                {active.map((ev) => (
                  <li key={ev.id} className="p-4 rounded-xl border border-[#F0B4AE] bg-[#FFF3F2] space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-bold text-[#B42318]">{ev.requesterName} {ev.isDemo && '(SIMULATION)'}</p>
                      <StatusPill tone="danger">{ev.status}</StatusPill>
                    </div>
                    <p className="text-[14.5px] text-[#0C302A]">{ev.message || 'Assistance requested.'}</p>
                    <p className="text-[12.5px] text-[#526762]">
                      Created: {ev.createdAt} · Acknowledged by: {ev.acknowledgedBy.length > 0 ? ev.acknowledgedBy.map((a) => a.displayName).join(', ') : 'None yet'}
                    </p>
                    <div className="flex flex-wrap gap-2 pt-1">
                      <button type="button" onClick={async () => { await safetyApi.acknowledgeSos(ev.id); await loadActive(); }} className="btn-teal text-[13.5px] py-1.5 px-3.5 min-h-[36px]">
                        Acknowledge
                      </button>
                      {ev.requesterId === user.id && (
                        <>
                          <button type="button" onClick={async () => { await safetyApi.resolveSos(ev.id, 'resolved'); await loadActive(); }} className="btn-outline text-[13.5px] py-1.5 px-3.5 min-h-[36px]">
                            I am safe now
                          </button>
                          <button type="button" onClick={async () => { await safetyApi.resolveSos(ev.id, 'cancelled'); await loadActive(); }} className="btn-outline text-[13.5px] py-1.5 px-3.5 min-h-[36px]">
                            Cancel accidental request
                          </button>
                        </>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </PageContainer>
  );
}

// ------------------------------------------------------------------ #
// 5. Family Activity (/family/activity)
// ------------------------------------------------------------------ #
export function FamilyActivityPage() {
  const { user } = useApp();
  const [notifs, setNotifs] = useState<any[]>([]);

  useEffect(() => {
    if (!user) return;
    safetyApi.listNotifications().then((r) => setNotifs(r.items)).catch(() => undefined);
  }, [user]);

  if (!user) return <SignInRequired title="Sign in to view Family Activity" />;

  return (
    <PageContainer size="lg" className="space-y-6">
      <PageTitle
        eyebrow="Family Safety"
        title="Family Activity"
        description="Recent family check-ins, SOS events, and warning notices shared with your account."
      />
      <div className="bg-white border border-[#DCE2DC] rounded-2xl p-6">
        {notifs.length === 0 ? (
          <p className="text-[15px] text-[#526762]">No recent family activity recorded.</p>
        ) : (
          <ul className="divide-y divide-[#ECEFE9]">
            {notifs.map((n) => (
              <li key={n.id} className="py-3.5 flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-[15px] text-[#0C302A]">{n.title}</p>
                  <p className="text-[14px] text-[#526762] mt-0.5">{n.body}</p>
                </div>
                <span className="text-[12.5px] text-[#526762]">{n.createdAt}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </PageContainer>
  );
}
