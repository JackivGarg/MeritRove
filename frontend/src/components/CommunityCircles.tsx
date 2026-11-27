import { type FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import "./CommunityCircles.css";
import {
  ArrowLeft,
  BarChart3,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleAlert,
  Code2,
  Compass,
  Filter,
  Github,
  LockKeyhole,
  MessageCircle,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Target,
  Trash2,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "./StateBlock";
import type {
  CommunityCircle,
  CommunityCircleCatalog,
  CommunityCircleDetail,
  CommunityCircleInput,
  CommunityCircleRequirements,
} from "../types";

type CircleScope = "all" | "eligible" | "ineligible" | "joined" | "owned" | "invited";
type CircleVisibilityFilter = "all" | "public" | "private";
type CircleWorkspaceTab = "overview" | "discussion" | "people";

const EMPTY_REQUIREMENTS: CommunityCircleRequirements = {
  target_roles: [],
  skills: [],
  degrees: [],
  min_graduation_year: null,
  max_graduation_year: null,
  min_readiness_score: null,
  min_leetcode_score: null,
  min_leetcode_solved: null,
  min_github_score: null,
  min_github_repositories: null,
};

const EMPTY_DRAFT: CommunityCircleInput = { name: "", motto: "", description: "", visibility: "public", requirements: EMPTY_REQUIREMENTS };
const QUICK_SEARCHES = ["Build an ML portfolio", "Daily DSA consistency", "React project feedback", "Placement accountability"];

interface CircleMemory {
  token: string | null;
  catalogs: Map<string, CommunityCircleCatalog>;
  details: Map<number, CommunityCircleDetail>;
}

function createCircleMemory(token: string | null): CircleMemory {
  return { token, catalogs: new Map(), details: new Map() };
}

let circleMemory = createCircleMemory(null);

function memoryForCircles(token: string | null): CircleMemory {
  if (circleMemory.token !== token) circleMemory = createCircleMemory(token);
  return circleMemory;
}

function circleFilterKey(filters: { scope: CircleScope; visibility: CircleVisibilityFilter; query: string }) {
  return `${filters.scope}:${filters.visibility}:${filters.query.trim().toLowerCase()}`;
}

export function CommunityCircles({ initialCircleId = null, initialQuery = "" }: { initialCircleId?: number | null; initialQuery?: string }) {
  const { token } = useAuth();
  const memory = memoryForCircles(token);
  const [scope, setScope] = useState<CircleScope>("all");
  const [visibility, setVisibility] = useState<CircleVisibilityFilter>("all");
  const [searchDraft, setSearchDraft] = useState(initialQuery);
  const [search, setSearch] = useState(initialQuery);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<number | null>(initialCircleId);
  const [createOpen, setCreateOpen] = useState(false);
  const [draft, setDraft] = useState<CommunityCircleInput>(EMPTY_DRAFT);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const filters = useMemo(() => ({ scope, visibility, query: search }), [scope, visibility, search]);
  const filterKey = circleFilterKey(filters);
  const [catalog, setCatalog] = useState<CommunityCircleCatalog>(() => memory.catalogs.get(filterKey) || { circles: [], search: { mode: "browse", query: "" } });
  const [loading, setLoading] = useState(() => !memory.catalogs.has(filterKey));

  const loadCircles = useCallback(async () => {
    if (!token) return;
    const remembered = memory.catalogs.get(filterKey);
    setCatalog(remembered || { circles: [], search: { mode: "browse", query: filters.query } });
    setLoading(!remembered);
    const apply = (result: CommunityCircleCatalog) => {
      memory.catalogs.set(filterKey, result);
      setCatalog(result);
    };
    try {
      apply(await api.circles(token, filters, apply));
    } finally {
      setLoading(false);
    }
  }, [filterKey, filters, memory, token]);

  useEffect(() => {
    void loadCircles().catch((exc) => setError(message(exc)));
  }, [loadCircles]);

  useEffect(() => {
    if (!notice) return;
    const timeoutId = window.setTimeout(() => setNotice(""), 3600);
    return () => window.clearTimeout(timeoutId);
  }, [notice]);

  function updateRequirement<K extends keyof CommunityCircleRequirements>(key: K, value: CommunityCircleRequirements[K]) {
    setDraft((current) => ({ ...current, requirements: { ...current.requirements, [key]: value } }));
  }

  async function createCircle(event: FormEvent) {
    event.preventDefault();
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const created = await api.createCircle(token, {
        ...draft,
        requirements: draft.visibility === "public" ? draft.requirements : EMPTY_REQUIREMENTS,
      });
      memory.catalogs.clear();
      setDraft(EMPTY_DRAFT);
      setCreateOpen(false);
      setSelectedId(created.circle.id);
      setNotice("Your circle is live. You are its admin.");
    } catch (exc) {
      setError(message(exc));
    } finally {
      setBusy(false);
    }
  }

  async function joinCircle(circle: CommunityCircle) {
    if (!token || !circle.can_join) return;
    setBusy(true);
    setError("");
    try {
      await api.joinCircle(token, circle.id);
      memory.catalogs.clear();
      setSelectedId(circle.id);
      setNotice(`You joined ${circle.name}.`);
    } catch (exc) {
      setError(message(exc));
    } finally {
      setBusy(false);
    }
  }

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    setSearch(searchDraft.trim());
  }

  function useQuickSearch(value: string) {
    setSearchDraft(value);
    setSearch(value);
  }

  if (selectedId) {
    return <CircleWorkspace
      circleId={selectedId}
      memory={memory}
      onBack={() => { setSelectedId(null); void loadCircles(); }}
      onCatalogChange={() => { memory.catalogs.clear(); void loadCircles(); }}
      onError={setError}
      onNotice={setNotice}
    />;
  }

  const circles = catalog.circles;
  const readyCount = circles.filter((circle) => circle.can_join).length;
  const statusText = search
    ? catalog.search.mode === "semantic"
      ? "Semantic matches ranked by purpose, goals, and skills"
      : "Relevant matches ranked from circle goals and requirements"
    : "Explore public circles, invitations, and the groups you already own";

  return <section className="circles-area">
    <header className="circles-discovery-hero">
      <div className="circles-hero-copy">
        <span className="circles-kicker"><Sparkles size={15} /> Circle discovery</span>
        <h2>Find the right circle.</h2>
        <p>Search by outcome, check your fit, then join a focused group.</p>
      </div>
      <div className="circles-hero-actions"><span><Users size={15} /> {readyCount} ready to join</span><button className="dark-button" onClick={() => setCreateOpen(true)}><Plus size={16} /> Start a circle</button></div>
    </header>

    {error && <ErrorBlock message={error} />}
    {notice && <div className="success-banner" role="status">{notice}</div>}

    <form className="circle-discovery-search" onSubmit={submitSearch}>
      <label><Search size={19} /><input value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)} placeholder="What do you want to work on? e.g. build an ML portfolio" maxLength={80} /><span>Smart match</span></label>
      <button className="dark-button">Find circles <Target size={16} /></button>
      <div className="circle-quick-searches">{QUICK_SEARCHES.map((item) => <button type="button" key={item} onClick={() => useQuickSearch(item)}>{item}</button>)}</div>
    </form>

    <div className="circle-catalog-toolbar">
      <div className="circle-catalog-summary"><strong>{loading ? "Finding circles" : `${circles.length} ${circles.length === 1 ? "circle" : "circles"}`}</strong><span>{statusText}</span></div>
      <div className="circle-toolbar-actions"><button type="button" className={scope === "eligible" ? "circle-filter-chip active" : "circle-filter-chip"} onClick={() => setScope((current) => current === "eligible" ? "all" : "eligible")}><CheckCircle2 size={15} /> Ready to join</button><button type="button" className={filtersOpen ? "circle-filter-chip active" : "circle-filter-chip"} onClick={() => setFiltersOpen((current) => !current)}><Filter size={15} /> Filters <ChevronDown size={14} /></button></div>
    </div>

    {filtersOpen && <div className="circle-filter-drawer">
      <label>Show<select value={scope} onChange={(event) => setScope(event.target.value as CircleScope)}><option value="all">All accessible circles</option><option value="eligible">Ready to join</option><option value="ineligible">Growth path circles</option><option value="joined">My circles</option><option value="owned">Created by me</option><option value="invited">My invitations</option></select></label>
      <label>Access<select value={visibility} onChange={(event) => setVisibility(event.target.value as CircleVisibilityFilter)}><option value="all">Public + accessible private</option><option value="public">Public only</option><option value="private">Private I can access</option></select></label>
      {(scope !== "all" || visibility !== "all" || search) && <button type="button" className="link-button" onClick={() => { setScope("all"); setVisibility("all"); setSearch(""); setSearchDraft(""); }}>Clear filters</button>}
    </div>}

    {loading && !circles.length && <LoadingBlock label="Finding circles that fit your direction…" />}
    {!loading && !circles.length && <EmptyBlock title={search ? "No close circle matches yet" : "No circles match these filters"} body={search ? "Try a broader outcome, or create the focused group you wish existed." : "Try another filter, or create the focused group you wish existed."} />}
    <div className="circle-card-grid">{circles.map((circle) => <CircleCard key={circle.id} circle={circle} busy={busy} onOpen={() => setSelectedId(circle.id)} onJoin={() => void joinCircle(circle)} />)}</div>

    {createOpen && <div className="circle-modal-backdrop" role="presentation" onMouseDown={() => !busy && setCreateOpen(false)}><form className="circle-create-modal" role="dialog" aria-modal="true" aria-labelledby="circle-create-title" onMouseDown={(event) => event.stopPropagation()} onSubmit={createCircle}>
      <header><div><span className="circles-kicker"><Sparkles size={15} /> Create with intention</span><h3 id="circle-create-title">Start a circle people will want to return to.</h3><p>A memorable purpose makes discovery better. Public conditions are checked before a student can join; private circles stay invite-only.</p></div><button type="button" className="icon-button" aria-label="Close circle creator" onClick={() => setCreateOpen(false)}><X size={19} /></button></header>
      <div className="circle-create-basics">
        <label>Circle name<input value={draft.name} onChange={(event) => setDraft((current) => ({ ...current, name: event.target.value }))} minLength={3} maxLength={120} placeholder="e.g. Applied ML Builders" required /></label>
        <label>Access<select value={draft.visibility} onChange={(event) => setDraft((current) => ({ ...current, visibility: event.target.value as "public" | "private" }))}><option value="public">Public — students can check and join</option><option value="private">Private — invited students only</option></select></label>
        <label className="wide-field">Motto <small>this powers smart discovery</small><input value={draft.motto} onChange={(event) => setDraft((current) => ({ ...current, motto: event.target.value }))} minLength={3} maxLength={260} placeholder="The one-line reason this group should exist" required /></label>
        <label className="wide-field">What will members actually do?<textarea value={draft.description} onChange={(event) => setDraft((current) => ({ ...current, description: event.target.value }))} maxLength={2000} rows={3} placeholder="Set the pace, kind of collaboration, and output people can expect." /></label>
      </div>
      {draft.visibility === "public" ? <fieldset className="circle-requirements-builder"><legend><ShieldCheck size={17} /> Optional entry conditions</legend><p>Use conditions only when they protect the group’s purpose. Students see their match before joining, and every selected condition must be met.</p><div className="circle-requirement-grid">
        <label>Target role<input value={draft.requirements.target_roles.join(", ")} onChange={(event) => updateRequirement("target_roles", splitList(event.target.value))} placeholder="ML Engineer" /></label>
        <label>Skills<input value={draft.requirements.skills.join(", ")} onChange={(event) => updateRequirement("skills", splitList(event.target.value))} placeholder="Python, SQL" /></label>
        <label>Degree<input value={draft.requirements.degrees.join(", ")} onChange={(event) => updateRequirement("degrees", splitList(event.target.value))} placeholder="B.Tech CSE" /></label>
        <label>Readiness score<input type="number" min="0" max="100" value={draft.requirements.min_readiness_score ?? ""} onChange={(event) => updateRequirement("min_readiness_score", numberOrNull(event.target.value))} placeholder="60" /></label>
        <label>LeetCode score<input type="number" min="0" max="100" value={draft.requirements.min_leetcode_score ?? ""} onChange={(event) => updateRequirement("min_leetcode_score", numberOrNull(event.target.value))} placeholder="60" /></label>
        <label>LeetCode solved<input type="number" min="0" max="100000" value={draft.requirements.min_leetcode_solved ?? ""} onChange={(event) => updateRequirement("min_leetcode_solved", integerOrNull(event.target.value))} placeholder="100" /></label>
        <label>GitHub score<input type="number" min="0" max="100" value={draft.requirements.min_github_score ?? ""} onChange={(event) => updateRequirement("min_github_score", numberOrNull(event.target.value))} placeholder="50" /></label>
        <label>Public GitHub repos<input type="number" min="0" max="100000" value={draft.requirements.min_github_repositories ?? ""} onChange={(event) => updateRequirement("min_github_repositories", integerOrNull(event.target.value))} placeholder="2" /></label>
        <label>Graduation year from<input type="number" min="2000" max="2100" value={draft.requirements.min_graduation_year ?? ""} onChange={(event) => updateRequirement("min_graduation_year", integerOrNull(event.target.value))} placeholder="2026" /></label>
        <label>Graduation year through<input type="number" min="2000" max="2100" value={draft.requirements.max_graduation_year ?? ""} onChange={(event) => updateRequirement("max_graduation_year", integerOrNull(event.target.value))} placeholder="2028" /></label>
      </div></fieldset> : <div className="circle-private-note"><LockKeyhole size={17} /><div><strong>Private by design</strong><p>Only you, members, and people you invite can see this circle. You can invite or add people after it is created.</p></div></div>}
      <footer><button type="button" className="ghost-button" disabled={busy} onClick={() => setCreateOpen(false)}>Cancel</button><button className="dark-button" disabled={busy}>{busy ? "Creating your circle…" : "Create circle"} <Plus size={16} /></button></footer>
    </form></div>}
  </section>;
}

function CircleCard({ circle, busy, onOpen, onJoin }: { circle: CommunityCircle; busy: boolean; onOpen: () => void; onJoin: () => void }) {
  const status = circle.member_role ? (circle.is_owner ? "Your circle" : "Member") : circle.invited ? "Invited" : circle.eligibility.eligible ? "Ready to join" : "Requirements to meet";
  const primaryLabel = circle.can_join ? "Join circle" : circle.invited ? "Review invitation" : circle.member_role ? "Open circle" : "See your path";
  return <article className={`circle-card ${circle.member_role ? "member" : ""} ${circle.can_join ? "ready" : ""}`}>
    <div className="circle-card-summary"><div className="circle-card-top"><span className={`circle-visibility ${circle.visibility}`}><LockKeyhole size={13} /> {circle.visibility}</span><span className={`circle-status ${circle.eligibility.eligible ? "eligible" : "ineligible"}`}>{circle.eligibility.eligible ? <CheckCircle2 size={14} /> : <CircleAlert size={14} />}{status}</span></div><div className="circle-card-title"><h3>{circle.name}</h3><p className="circle-motto">“{circle.motto}”</p></div><p className="circle-description">{circle.description || "A focused student space with a clear shared goal."}</p></div>
    <div className="circle-card-fit"><div className="circle-match"><div><span>Your fit</span><strong>{circle.eligibility.match_percent}%</strong></div><div className="circle-match-track"><i style={{ width: `${circle.eligibility.match_percent}%` }} /></div><small>{circle.eligibility.total_conditions ? `${circle.eligibility.fulfilled_conditions}/${circle.eligibility.total_conditions} conditions met` : "Open to every student"}</small></div>{circle.requirement_labels.length > 0 ? <div className="circle-tags">{circle.requirement_labels.slice(0, 2).map((label) => <span key={label}>{label}</span>)}{circle.requirement_labels.length > 2 && <span>+{circle.requirement_labels.length - 2}</span>}</div> : <p className="circle-open-access"><ShieldCheck size={15} /> Open access</p>}{!circle.eligibility.eligible && !circle.member_role && !circle.invited && <p className="circle-eligibility-reason">{circle.eligibility.reasons[0] || "Complete your profile to check eligibility."}</p>}</div>
    <div className="circle-card-footer"><div className="circle-owner"><span>{circle.owner_name.charAt(0).toUpperCase()}</span><small>Led by {circle.owner_name}<b><Users size={13} /> {circle.member_count}</b></small></div><div className="circle-card-actions">{circle.can_join ? <button className="dark-button" disabled={busy} onClick={onJoin}>{primaryLabel} <Check size={15} /></button> : <button className="ghost-button" onClick={onOpen}>{primaryLabel}</button>}</div></div>
  </article>;
}

function CircleWorkspace({ circleId, memory, onBack, onCatalogChange, onError, onNotice }: { circleId: number; memory: CircleMemory; onBack: () => void; onCatalogChange: () => void; onError: (value: string) => void; onNotice: (value: string) => void }) {
  const { token } = useAuth();
  const [detail, setDetail] = useState<CommunityCircleDetail | null>(() => memory.details.get(circleId) || null);
  const [loading, setLoading] = useState(() => !memory.details.has(circleId));
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<CircleWorkspaceTab>("overview");
  const [messageBody, setMessageBody] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [addEmail, setAddEmail] = useState("");

  const loadDetail = useCallback(async () => {
    if (!token) return;
    const remembered = memory.details.get(circleId);
    if (remembered) setDetail(remembered);
    setLoading(!remembered);
    const apply = (result: { circle: CommunityCircleDetail }) => {
      memory.details.set(circleId, result.circle);
      setDetail(result.circle);
    };
    try {
      apply(await api.circle(token, circleId, apply));
    } finally {
      setLoading(false);
    }
  }, [circleId, memory, token]);

  useEffect(() => {
    void loadDetail().catch((exc) => onError(message(exc)));
  }, [loadDetail, onError]);

  async function execute(work: () => Promise<void>, options: { refreshDetail?: boolean; refreshCatalog?: boolean } = {}): Promise<boolean> {
    setBusy(true);
    onError("");
    try {
      await work();
      if (options.refreshDetail !== false) await loadDetail();
      if (options.refreshCatalog) onCatalogChange();
      return true;
    } catch (exc) {
      onError(message(exc));
      return false;
    } finally {
      setBusy(false);
    }
  }

  if (loading && !detail) return <LoadingBlock label="Opening your circle…" />;
  if (!detail) return <EmptyBlock title="Circle unavailable" body="It may have been removed, or this private circle is no longer shared with you." />;

  const memberCanSeeWorkspace = Boolean(detail.member_role);
  return <div className="circle-workspace">
    <button className="circle-back" onClick={onBack}><ArrowLeft size={16} /> Back to discovery</button>
    <header className="circle-workspace-head circle-workspace-hero"><div><span><Sparkles size={16} /> {detail.visibility === "private" ? "Invite-only circle" : "Public circle"}</span><h2>{detail.name}</h2><p>“{detail.motto}”</p><small>Created by {detail.owner_name} · {detail.member_count} members</small></div><div className="circle-workspace-actions">{detail.can_join && <button className="dark-button" disabled={busy} onClick={() => void execute(async () => { await api.joinCircle(token!, detail.id); onNotice(`You joined ${detail.name}.`); }, { refreshCatalog: true })}>Join circle <Check size={15} /></button>}{detail.invited && !detail.member_role && <button className="dark-button" disabled={busy} onClick={() => void execute(async () => { await api.acceptCircleInvitation(token!, detail.id); onNotice(`You joined ${detail.name}.`); }, { refreshCatalog: true })}>Accept invitation</button>}{detail.can_leave && <button className="ghost-button" disabled={busy} onClick={() => { void execute(async () => { await api.leaveCircle(token!, detail.id); onNotice(`You left ${detail.name}.`); }, { refreshDetail: false, refreshCatalog: true }).then((left) => { if (left) onBack(); }); }}>Leave circle</button>}</div></header>
    <div className="circle-workspace-tabs" role="tablist"><button type="button" role="tab" aria-selected={tab === "overview"} className={tab === "overview" ? "active" : ""} onClick={() => setTab("overview")}><Compass size={15} /> Overview</button><button type="button" role="tab" aria-selected={tab === "discussion"} className={tab === "discussion" ? "active" : ""} onClick={() => setTab("discussion")}><MessageCircle size={15} /> Discussion</button><button type="button" role="tab" aria-selected={tab === "people"} className={tab === "people" ? "active" : ""} onClick={() => setTab("people")}><Users size={15} /> People</button></div>

    {tab === "overview" && <CircleOverview detail={detail} />}
    {tab === "discussion" && (memberCanSeeWorkspace ? <section className="circle-message-panel circle-workspace-panel"><div className="circle-section-heading"><div><span>MEMBER SPACE</span><h3>Make the next useful move visible.</h3></div><small>{detail.messages.length} updates</small></div><div className="circle-message-list">{detail.messages.length ? detail.messages.map((item) => <article key={item.id}><div><span>{item.author_name.charAt(0).toUpperCase()}</span><strong>{item.author_name}</strong><small>{formatDate(item.created_at)}</small>{(item.is_owner || detail.can_manage_members) && <button className="icon-button" title="Remove message" aria-label="Remove message" disabled={busy} onClick={() => void execute(async () => { await api.deleteCircleMessage(token!, detail.id, item.id); }, { refreshDetail: false }).then((removed) => { if (removed) setDetail((current) => current ? { ...current, messages: current.messages.filter((message) => message.id !== item.id) } : current); })}><Trash2 size={14} /></button>}</div><p>{item.body}</p></article>) : <p className="circle-no-messages">Start with a clear update, question, or resource for the group.</p>}</div><form className="circle-message-composer" onSubmit={(event) => { event.preventDefault(); if (messageBody.trim()) void execute(async () => { const result = await api.createCircleMessage(token!, detail.id, messageBody.trim()); setDetail((current) => current ? { ...current, messages: [...current.messages, result.message] } : current); setMessageBody(""); }, { refreshDetail: false }); }}><input value={messageBody} onChange={(event) => setMessageBody(event.target.value)} maxLength={3000} placeholder="Share an update, a question, or a useful resource" /><button className="dark-button" disabled={busy || !messageBody.trim()} aria-label="Send message"><Send size={16} /></button></form></section> : <CirclePreviewLock detail={detail} kind="discussion" />)}
    {tab === "people" && (memberCanSeeWorkspace ? <div className="circle-people-layout"><section className="circle-members-panel circle-workspace-panel"><div className="circle-section-heading"><div><span>PEOPLE</span><h3>{detail.members.length} builders in this circle</h3></div></div><div className="circle-members-list">{detail.members.map((member) => <div key={member.candidate_id}><span>{member.name.charAt(0).toUpperCase()}</span><strong>{member.name}</strong><small>{member.member_role === "owner" ? "Creator" : "Member"}</small>{detail.can_manage_members && member.member_role !== "owner" && <button className="icon-button" title={`Remove ${member.name}`} aria-label={`Remove ${member.name}`} disabled={busy} onClick={() => { if (window.confirm(`Remove ${member.name} from this circle?`)) void execute(async () => { await api.removeCircleMember(token!, detail.id, member.candidate_id); onNotice(`${member.name} was removed from the circle.`); }, { refreshCatalog: true }); }}><X size={15} /></button>}</div>)}</div></section>{detail.can_manage_members && <CircleAdmin detail={detail} busy={busy} inviteEmail={inviteEmail} setInviteEmail={setInviteEmail} addEmail={addEmail} setAddEmail={setAddEmail} onWork={execute} token={token!} onNotice={onNotice} />}</div> : <CirclePreviewLock detail={detail} kind="members" />)}
  </div>;
}

function CircleOverview({ detail }: { detail: CommunityCircleDetail }) {
  return <div className="circle-overview-grid"><section className="circle-purpose-card circle-workspace-panel"><span className="circles-kicker"><Target size={15} /> Why this exists</span><h3>{detail.name} has one clear job.</h3><p>{detail.description || "A small collaboration space for students with a shared goal."}</p><div className="circle-requirement-list">{detail.requirement_labels.length ? detail.requirement_labels.map((label) => <span key={label}>{label}</span>) : <span><ShieldCheck size={14} /> Open access</span>}</div></section><section className="circle-fit-card circle-workspace-panel"><span className="circles-kicker"><BarChart3 size={15} /> Your fit</span><div className="circle-fit-score"><strong>{detail.eligibility.match_percent}%</strong><span>{detail.eligibility.eligible ? "You meet the current entry conditions." : detail.invited ? "You have a private invitation." : "Here is the shortest path to this room."}</span></div><div className="circle-match-track large"><i style={{ width: `${detail.eligibility.match_percent}%` }} /></div>{detail.member_role ? <p className="eligibility-pass"><CheckCircle2 size={16} /> You are already part of this circle.</p> : detail.invited ? <p className="eligibility-pass"><UserPlus size={16} /> Accept the invitation to collaborate.</p> : detail.eligibility.eligible ? <p className="eligibility-pass"><CheckCircle2 size={16} /> You can join whenever you are ready.</p> : <ul className="circle-growth-list">{detail.eligibility.reasons.slice(0, 3).map((reason) => <li key={reason}><CircleAlert size={15} /> {reason}</li>)}</ul>}</section><CircleSignals detail={detail} /></div>;
}

function CircleSignals({ detail }: { detail: CommunityCircleDetail }) {
  const requirements = detail.requirements;
  const signals: Array<{ label: string; value: string; icon: typeof BarChart3 }> = [];
  if (requirements.min_readiness_score !== null) signals.push({ label: "Readiness", value: detail.eligibility.readiness_score === null ? "Connect dashboard" : `${Math.round(detail.eligibility.readiness_score)}/100`, icon: BarChart3 });
  if (requirements.min_leetcode_score !== null || requirements.min_leetcode_solved !== null) signals.push({ label: "LeetCode", value: detail.eligibility.leetcode_total_solved === null ? "Verify profile" : `${detail.eligibility.leetcode_total_solved} solved`, icon: Code2 });
  if (requirements.min_github_score !== null || requirements.min_github_repositories !== null) signals.push({ label: "GitHub", value: detail.eligibility.github_profile_score === null ? "Verify profile" : `${Math.round(detail.eligibility.github_profile_score)}/100`, icon: Github });
  return <section className="circle-signals-card circle-workspace-panel"><span className="circles-kicker"><Sparkles size={15} /> Live eligibility signals</span>{signals.length ? <div>{signals.map((signal) => { const Icon = signal.icon; return <article key={signal.label}><Icon size={17} /><span>{signal.label}</span><strong>{signal.value}</strong></article>; })}</div> : <p><ShieldCheck size={17} /> This circle is open-access. Its purpose—not a score—sets the room.</p>}</section>;
}

function CirclePreviewLock({ detail, kind }: { detail: CommunityCircleDetail; kind: "discussion" | "members" }) {
  const invited = detail.invited && !detail.member_role;
  return <section className="circle-preview-lock"><LockKeyhole size={22} /><div><span className="circles-kicker">{invited ? "Invitation waiting" : "Member space"}</span><h3>{invited ? "Accept your invite to join the room." : `Join to see the ${kind} space.`}</h3><p>{invited ? "The creator has shared this private circle with you. Once you accept, you can see its people and conversation." : "Circle members can see the people, share useful updates, and keep the work moving together."}</p></div></section>;
}

function CircleAdmin({ detail, busy, inviteEmail, setInviteEmail, addEmail, setAddEmail, onWork, token, onNotice }: { detail: CommunityCircleDetail; busy: boolean; inviteEmail: string; setInviteEmail: (value: string) => void; addEmail: string; setAddEmail: (value: string) => void; onWork: (work: () => Promise<void>, options?: { refreshDetail?: boolean; refreshCatalog?: boolean }) => Promise<boolean>; token: string; onNotice: (value: string) => void }) {
  return <aside className="circle-admin-panel circle-workspace-panel"><div className="circle-section-heading"><div><span>CREATOR TOOLS</span><h3>Grow the right room.</h3></div><ShieldCheck size={18} /></div>{detail.visibility === "private" && <form onSubmit={(event) => { event.preventDefault(); if (inviteEmail.trim()) void onWork(async () => { const result = await api.inviteToCircle(token, detail.id, inviteEmail.trim()); setInviteEmail(""); onNotice(`${result.candidate_name} has a private invitation.`); }); }}><label>Invite by account email<input type="email" value={inviteEmail} onChange={(event) => setInviteEmail(event.target.value)} placeholder="student@example.com" required /></label><button className="ghost-button" disabled={busy}><UserPlus size={15} /> Send invite</button></form>}<form onSubmit={(event) => { event.preventDefault(); if (addEmail.trim()) void onWork(async () => { const result = await api.addCircleMember(token, detail.id, addEmail.trim()); setAddEmail(""); onNotice(`${result.candidate_name} was added to the circle.`); }, { refreshCatalog: true }); }}><label>{detail.visibility === "private" ? "Add immediately by account email" : "Add an eligible student by email"}<input type="email" value={addEmail} onChange={(event) => setAddEmail(event.target.value)} placeholder="student@example.com" required /></label><button className="ghost-button" disabled={busy}><UserPlus size={15} /> Add member</button></form></aside>;
}

function splitList(value: string) { return value.split(",").map((item) => item.trim()).filter(Boolean); }
function numberOrNull(value: string) { const number = Number(value); return value.trim() && Number.isFinite(number) ? number : null; }
function integerOrNull(value: string) { const number = Number(value); return value.trim() && Number.isInteger(number) ? number : null; }
function formatDate(value: string) { return new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "short" }); }
function message(exc: unknown) { return exc instanceof Error ? exc.message : "Something went wrong"; }
