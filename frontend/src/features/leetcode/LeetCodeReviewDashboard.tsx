import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  ArrowLeft,
  BarChart3,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  Code2,
  Flame,
  Link2,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  Target,
  Trophy,
  X,
} from "lucide-react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { ErrorBlock, LoadingBlock } from "../../components/StateBlock";
import type { LeetCodeReview } from "../../types";

type ReviewTab = "overview" | "patterns" | "improve" | "progress" | "sheets" | "recent";

const TABS: Array<{ id: ReviewTab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "patterns", label: "Patterns" },
  { id: "improve", label: "Improve" },
  { id: "progress", label: "Progress" },
  { id: "sheets", label: "Sheets" },
  { id: "recent", label: "Recent" },
];

export function LeetCodeReviewDashboard({ onBack }: { onBack: () => void }) {
  const { token } = useAuth();
  const [dashboard, setDashboard] = useState<LeetCodeReview | null>(null);
  const [usernameOrUrl, setUsernameOrUrl] = useState("");
  const [verificationCode, setVerificationCode] = useState("");
  const [tab, setTab] = useState<ReviewTab>("overview");
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState<"connect" | "verify" | "refresh" | "disconnect" | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!token) return;
    let active = true;
    api.leetCodeReview(token)
      .then((result) => {
        if (!active) return;
        setDashboard(result);
        if (result.connection?.username) setUsernameOrUrl(result.connection.username);
      })
      .catch((reason) => active && setError(reason instanceof Error ? reason.message : "Could not load LeetCode Review."))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [token]);

  async function connect() {
    if (!token || !usernameOrUrl.trim()) return;
    setWorking("connect");
    setError("");
    setNotice("");
    try {
      const result = await api.connectLeetCode(token, usernameOrUrl);
      setDashboard(result.review);
      setUsernameOrUrl(result.username);
      setVerificationCode(result.verification_code || "");
      setNotice(result.verification_code ? "Profile found. Add the code below to your public LeetCode bio to verify ownership." : "Your verified LeetCode profile is connected.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not connect that LeetCode profile.");
    } finally {
      setWorking(null);
    }
  }

  async function verify() {
    if (!token || !verificationCode.trim()) return;
    setWorking("verify");
    setError("");
    setNotice("");
    try {
      const result = await api.verifyLeetCode(token, verificationCode);
      setDashboard(result.review);
      setNotice(result.already_verified ? "This LeetCode profile was already verified." : "Ownership verified. LeetCode evidence now contributes to DSA and consistency readiness.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not verify that profile.");
    } finally {
      setWorking(null);
    }
  }

  async function refresh() {
    if (!token) return;
    setWorking("refresh");
    setError("");
    setNotice("");
    try {
      const result = await api.refreshLeetCode(token);
      setDashboard(result.review);
      setNotice(result.refresh_error || (result.refresh_deferred ? "Your review was synced recently, so the saved snapshot is still being used." : "Public profile data refreshed."));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not refresh LeetCode data.");
    } finally {
      setWorking(null);
    }
  }

  async function disconnect() {
    if (!token || !window.confirm("Disconnect this LeetCode profile and delete its saved review snapshots?")) return;
    setWorking("disconnect");
    setError("");
    try {
      await api.disconnectLeetCode(token);
      setDashboard({ connected: false, connection: null, review: null, source_note: "Connect a public LeetCode profile to review only its visible profile activity. No password, cookie, or private submission data is requested." });
      setVerificationCode("");
      setNotice("LeetCode profile disconnected.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not disconnect LeetCode.");
    } finally {
      setWorking(null);
    }
  }

  if (loading) return <section className="page-grid leetcode-review-page"><LoadingBlock label="Loading LeetCode Review..." /></section>;

  const connection = dashboard?.connection;
  const review = dashboard?.review;
  return (
    <section className="page-grid leetcode-review-page">
      <header className="leetcode-page-heading">
        <button className="circle-back" onClick={onBack}><ArrowLeft size={15} /> Career</button>
        <div className="leetcode-heading-row">
          <div><p className="eyebrow">Career dashboard</p><h1>LeetCode Review</h1><p>Turn public LeetCode activity into an evidence-led view of coverage, consistency, and what to practise next.</p></div>
          {connection && <div className="leetcode-heading-actions"><button className="ghost-button" onClick={refresh} disabled={working !== null}><RefreshCw size={16} className={working === "refresh" ? "spin" : ""} /> Refresh</button><button className="icon-button leetcode-disconnect" title="Disconnect LeetCode" aria-label="Disconnect LeetCode" onClick={disconnect} disabled={working !== null}><X size={18} /></button></div>}
        </div>
      </header>

      {error && <ErrorBlock message={error} />}
      {notice && <p className="leetcode-notice"><CheckCircle2 size={16} /> {notice}</p>}

      {!dashboard?.connected && <ConnectPanel usernameOrUrl={usernameOrUrl} onUsernameChange={setUsernameOrUrl} onConnect={connect} working={working === "connect"} />}

      {dashboard?.connected && connection && <>
        <ProfileHeader connection={connection} review={review || null} />
        {!connection.verified && <VerificationPanel
          username={connection.username}
          verificationCode={verificationCode}
          onCodeChange={setVerificationCode}
          onVerify={verify}
          onRegenerate={connect}
          working={working}
        />}
        {review ? <>
          <nav className="leetcode-tabs" aria-label="LeetCode review views">
            {TABS.map((item) => <button key={item.id} className={tab === item.id ? "selected" : ""} onClick={() => setTab(item.id)}>{item.label}</button>)}
          </nav>
          <ReviewContent tab={tab} review={review} />
          <p className="leetcode-source-note"><CircleAlert size={15} /> {dashboard.source_note}</p>
        </> : <LoadingBlock label="Preparing the first saved review..." />}
      </>}
    </section>
  );
}

function ConnectPanel({ usernameOrUrl, onUsernameChange, onConnect, working }: { usernameOrUrl: string; onUsernameChange: (value: string) => void; onConnect: () => void; working: boolean }) {
  return <section className="leetcode-connect-panel panel">
    <div className="leetcode-connect-mark"><Link2 size={27} /></div>
    <div><p className="eyebrow">Public profile connection</p><h2>Start with your LeetCode profile</h2><p>Paste a username or a public <code>leetcode.com/u/...</code> link. We read visible profile data only, then ask you to prove ownership before Readiness can use it.</p></div>
    <form onSubmit={(event) => { event.preventDefault(); onConnect(); }}>
      <label>LeetCode username or profile link<input value={usernameOrUrl} onChange={(event) => onUsernameChange(event.target.value)} placeholder="e.g. jackivv or leetcode.com/u/jackivv" autoComplete="off" /></label>
      <button className="dark-button" disabled={working || !usernameOrUrl.trim()}>{working ? <><LoaderCircle size={16} className="spin" /> Connecting</> : <><Link2 size={16} /> Connect profile</>}</button>
    </form>
    <small>Do not share your LeetCode password or browser cookies here.</small>
  </section>;
}

function ProfileHeader({ connection, review }: { connection: NonNullable<LeetCodeReview["connection"]>; review: LeetCodeReview["review"] }) {
  const profile = review?.profile;
  const label = profile?.real_name || connection.username;
  return <section className="leetcode-profile-header panel">
    <div className="leetcode-avatar">{profile?.avatar_url ? <img src={profile.avatar_url} alt="" referrerPolicy="no-referrer" /> : <span>{label.slice(0, 1).toUpperCase()}</span>}</div>
    <div className="leetcode-profile-copy"><div><p className="eyebrow">Public LeetCode profile</p><h2>{label}</h2></div><a href={`https://leetcode.com/u/${encodeURIComponent(connection.username)}/`} target="_blank" rel="noreferrer">@{connection.username} <ChevronRight size={14} /></a><p>{connection.verified ? "Verified profile evidence can inform your DSA and consistency readiness." : "Preview is available. Verify ownership to let Readiness use this evidence."}</p></div>
    <div className="leetcode-profile-meta"><span className={connection.verified ? "verified" : "preview"}>{connection.verified ? <ShieldCheck size={15} /> : <CircleAlert size={15} />}{connection.verified ? "Verified" : "Preview only"}</span>{profile?.rank && <small>Global rank <strong>#{profile.rank.toLocaleString()}</strong></small>}{profile?.primary_language && <small>Primary language <strong>{profile.primary_language}</strong></small>}</div>
  </section>;
}

function VerificationPanel({ username, verificationCode, onCodeChange, onVerify, onRegenerate, working }: { username: string; verificationCode: string; onCodeChange: (value: string) => void; onVerify: () => void; onRegenerate: () => void; working: string | null }) {
  return <section className="leetcode-verification panel">
    <ShieldCheck size={24} />
    <div><p className="eyebrow">One-time profile verification</p><h2>Confirm this public account is yours.</h2><ol><li>Open your LeetCode profile and add the code to your public bio.</li><li>Save it, then return here and verify. You may remove it after verification.</li></ol></div>
    <div className="leetcode-verification-actions"><label>Bio code<input value={verificationCode} onChange={(event) => onCodeChange(event.target.value.toUpperCase())} placeholder="VERIFY-..." autoComplete="off" /></label><button className="dark-button" onClick={onVerify} disabled={working !== null || !verificationCode.trim()}>{working === "verify" ? <LoaderCircle size={16} className="spin" /> : <CheckCircle2 size={16} />} Verify</button><button className="link-button" onClick={onRegenerate} disabled={working !== null}>New code</button><small>Connected as @{username}</small></div>
  </section>;
}

function ReviewContent({ tab, review }: { tab: ReviewTab; review: NonNullable<LeetCodeReview["review"]> }) {
  if (tab === "patterns") return <PatternGrid patterns={review.patterns} detailed />;
  if (tab === "improve") return <ImprovePanel review={review} />;
  if (tab === "progress") return <ProgressPanel review={review} />;
  if (tab === "sheets") return <SheetPanel review={review} />;
  if (tab === "recent") return <RecentPanel review={review} />;
  return <>
    <section className="leetcode-stat-grid">
      <Stat icon={<Code2 />} label="Problems solved" value={review.stats.total_solved.toLocaleString()} detail="Public profile total" />
      <Stat icon={<Target />} label="Coding profile" value={`${Math.round(review.profile_score)}/100`} detail={`${review.score_confidence} confidence`} />
      <Stat icon={<Flame />} label="Current streak" value={`${review.stats.current_streak} days`} detail={`Best: ${review.stats.longest_streak} days`} />
      <Stat icon={<CalendarDays />} label="Active this month" value={`${review.stats.active_last_28_days} days`} detail={`${review.stats.active_days} tracked days`} />
    </section>
    <section className="leetcode-overview-grid">
      <DifficultyPanel difficulty={review.difficulty} />
      <ProfileScorePanel review={review} />
      <ActivityCalendar calendar={review.calendar} />
      <PatternGrid patterns={review.patterns.slice(0, 6)} />
      <ImprovePanel review={review} compact />
      <MilestonePanel review={review} />
    </section>
  </>;
}

function Stat({ icon, label, value, detail }: { icon: ReactNode; label: string; value: string; detail: string }) {
  return <article><span>{icon}</span><small>{label}</small><strong>{value}</strong><em>{detail}</em></article>;
}

function DifficultyPanel({ difficulty }: { difficulty: NonNullable<LeetCodeReview["review"]>["difficulty"] }) {
  const maximum = Math.max(1, ...difficulty.map((item) => item.solved));
  return <section className="leetcode-panel leetcode-difficulty-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Coverage</p><h2>Difficulty split</h2></div><BarChart3 size={19} /></div>{difficulty.map((item) => <div className={`leetcode-difficulty-row ${item.difficulty.toLowerCase()}`} key={item.difficulty}><span>{item.difficulty}</span><div><i style={{ width: `${(item.solved / maximum) * 100}%` }} /></div><strong>{item.solved}</strong></div>)}<small>Counts are solved problems from the visible profile, not a private skill assessment.</small></section>;
}

function ProfileScorePanel({ review }: { review: NonNullable<LeetCodeReview["review"]> }) {
  return <section className="leetcode-panel leetcode-score-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Deterministic profile score</p><h2>What it reflects</h2></div><Target size={19} /></div><div className="leetcode-score-number"><strong>{Math.round(review.profile_score)}</strong><span>/100</span></div><div className="leetcode-component-list">{review.components.map((item) => <div key={item.key}><span>{item.label}<small>{item.weight}%</small></span><div><i style={{ width: `${item.score || 0}%` }} /></div><strong>{item.score === null ? "-" : Math.round(item.score)}</strong></div>)}</div></section>;
}

function ActivityCalendar({ calendar }: { calendar: NonNullable<LeetCodeReview["review"]>["calendar"] }) {
  const days = useMemo(() => buildCalendar(calendar), [calendar]);
  return <section className="leetcode-panel leetcode-calendar-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Activity</p><h2>Last 12 weeks</h2></div><CalendarDays size={19} /></div><div className="leetcode-calendar" aria-label="LeetCode activity over the last 12 weeks">{days.map((day) => <span key={day.date} className={`level-${day.level}`} title={`${day.date}: ${day.count} submissions`} />)}</div><div className="leetcode-calendar-legend"><span>Less</span>{[0, 1, 2, 3, 4].map((level) => <i key={level} className={`level-${level}`} />)}<span>More</span></div><small>{calendar.length ? "Each cell reflects public submission activity." : "No public calendar activity was returned."}</small></section>;
}

function PatternGrid({ patterns, detailed = false }: { patterns: NonNullable<LeetCodeReview["review"]>["patterns"]; detailed?: boolean }) {
  return <section className={`leetcode-panel leetcode-pattern-panel ${detailed ? "detailed" : ""}`}><div className="leetcode-panel-heading"><div><p className="eyebrow">Pattern coverage</p><h2>{detailed ? "Patterns from solved public-profile problems" : "Pattern signals"}</h2></div><BookOpen size={19} /></div><div className="leetcode-pattern-grid">{patterns.map((pattern) => <article key={pattern.key}><div><strong>{pattern.label}</strong><span className={`leetcode-pattern-status ${pattern.status}`}>{pattern.status}</span></div><p>{pattern.explanation}</p><div className="leetcode-pattern-meter"><i style={{ width: `${pattern.score}%` }} /></div><small>{pattern.evidence_count} solved problem{pattern.evidence_count === 1 ? "" : "s"} tagged in this area</small></article>)}</div></section>;
}

function ImprovePanel({ review, compact = false }: { review: NonNullable<LeetCodeReview["review"]>; compact?: boolean }) {
  const recommendations = compact ? review.recommendations.slice(0, 2) : review.recommendations;
  return <section className={`leetcode-panel leetcode-improve-panel ${compact ? "compact" : ""}`}><div className="leetcode-panel-heading"><div><p className="eyebrow">Next practice</p><h2>{compact ? "Suggested next moves" : "A focused practice ladder"}</h2></div><Target size={19} /></div><div>{recommendations.map((item) => <article key={item.position}><span>{item.position}</span><div><strong>{item.title}</strong><small>{item.difficulty || "Practice"}</small><p>{compact ? item.reason : item.action}</p></div></article>)}</div></section>;
}

function ProgressPanel({ review }: { review: NonNullable<LeetCodeReview["review"]> }) {
  return <section className="leetcode-progress-layout"><ActivityCalendar calendar={review.calendar} /><MilestonePanel review={review} /><section className="leetcode-panel leetcode-language-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Languages</p><h2>Visible problem usage</h2></div><Code2 size={19} /></div>{review.languages.length ? review.languages.map((item) => <div key={item.name}><span>{item.name}</span><strong>{item.solved}</strong></div>) : <p className="muted">No language breakdown was returned by the public profile.</p>}</section></section>;
}

function MilestonePanel({ review }: { review: NonNullable<LeetCodeReview["review"]> }) {
  return <section className="leetcode-panel leetcode-milestone-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Milestones</p><h2>Problem-solving path</h2></div><Trophy size={19} /></div><div>{review.milestones.map((item) => <article className={item.reached ? "reached" : ""} key={item.target}>{item.reached ? <CheckCircle2 size={16} /> : <span /> }<strong>{item.target}</strong><small>solved</small></article>)}</div></section>;
}

function SheetPanel({ review }: { review: NonNullable<LeetCodeReview["review"]> }) {
  return <section className="leetcode-sheet-grid">{review.sheets.map((sheet) => <article className="leetcode-panel" key={sheet.key}><p className="eyebrow">Optional sheet</p><h2>{sheet.title}</h2><strong>0 / 0</strong><p>Question matching is intentionally empty until the platform imports the approved sheet catalog and LeetCode question IDs.</p><span>Catalog not configured</span></article>)}</section>;
}

function RecentPanel({ review }: { review: NonNullable<LeetCodeReview["review"]> }) {
  return <section className="leetcode-panel leetcode-recent-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Recent submissions</p><h2>Latest public activity</h2></div><Code2 size={19} /></div>{review.recent_submissions.length ? <div className="leetcode-submission-table"><div className="leetcode-submission-head"><span>Problem</span><span>Status</span><span>Language</span><span>When</span></div>{review.recent_submissions.map((item, index) => <a key={`${item.slug}-${index}`} href={item.slug ? `https://leetcode.com/problems/${encodeURIComponent(item.slug)}/` : undefined} target="_blank" rel="noreferrer"><strong>{item.title}</strong><span className={item.status.toLowerCase() === "accepted" ? "accepted" : "other"}>{item.status}</span><span>{item.language}</span><time>{formatDate(item.submitted_at)}</time></a>)}</div> : <p className="muted">No recent submissions were returned from this public profile.</p>}</section>;
}

function buildCalendar(calendar: Array<{ date: string; count: number }>) {
  const byDate = new Map(calendar.map((item) => [item.date, item.count]));
  const end = new Date();
  end.setHours(0, 0, 0, 0);
  const days: Array<{ date: string; count: number; level: number }> = [];
  for (let offset = 83; offset >= 0; offset -= 1) {
    const date = new Date(end);
    date.setDate(end.getDate() - offset);
    const key = date.toISOString().slice(0, 10);
    const count = byDate.get(key) || 0;
    const level = count === 0 ? 0 : count === 1 ? 1 : count <= 3 ? 2 : count <= 6 ? 3 : 4;
    days.push({ date: key, count, level });
  }
  return days;
}

function formatDate(value: string | null) {
  if (!value) return "Recently";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Recently" : date.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}
