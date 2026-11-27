import { useEffect, useState, type ReactNode } from "react";
import {
  Activity,
  ArrowLeft,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  Code2,
  FolderGit2,
  Github,
  GitFork,
  Link2,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Star,
  Target,
  X,
} from "lucide-react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { ErrorBlock, LoadingBlock } from "../../components/StateBlock";
import type { GitHubReview } from "../../types";

type ReviewTab = "overview" | "projects" | "activity" | "languages" | "improve";

const TABS: Array<{ id: ReviewTab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "projects", label: "Public projects" },
  { id: "activity", label: "Public activity" },
  { id: "languages", label: "Languages" },
  { id: "improve", label: "Improve" },
];

export function GitHubReviewDashboard({ onBack }: { onBack: () => void }) {
  const { token } = useAuth();
  const [dashboard, setDashboard] = useState<GitHubReview | null>(null);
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
    api.gitHubReview(token)
      .then((result) => {
        if (!active) return;
        setDashboard(result);
        if (result.connection?.username) setUsernameOrUrl(result.connection.username);
      })
      .catch((reason) => active && setError(reason instanceof Error ? reason.message : "Could not load GitHub Review."))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [token]);

  async function connect() {
    if (!token || !usernameOrUrl.trim()) return;
    setWorking("connect");
    setError("");
    setNotice("");
    try {
      const result = await api.connectGitHub(token, usernameOrUrl);
      setDashboard(result.review);
      setUsernameOrUrl(result.username);
      setVerificationCode(result.verification_code || "");
      setNotice(result.verification_code ? "Public profile found. Add the code below to your GitHub bio to verify ownership." : "Your verified GitHub profile is connected.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not connect that GitHub profile.");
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
      const result = await api.verifyGitHub(token, verificationCode);
      setDashboard(result.review);
      setNotice(result.already_verified ? "This GitHub profile was already verified." : "Ownership verified. Your public project portfolio now contributes to Readiness.");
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
      const result = await api.refreshGitHub(token);
      setDashboard(result.review);
      setNotice(result.refresh_error || (result.refresh_deferred ? "Your saved review is still current, so GitHub was not queried again." : "Public GitHub data refreshed."));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not refresh GitHub data.");
    } finally {
      setWorking(null);
    }
  }

  async function disconnect() {
    if (!token || !window.confirm("Disconnect this GitHub profile and delete its saved public-portfolio snapshots?")) return;
    setWorking("disconnect");
    setError("");
    try {
      await api.disconnectGitHub(token);
      setDashboard({ connected: false, connection: null, review: null, source_note: "Connect a public GitHub profile to review public profile and repository metadata plus a bounded public activity sample. Private repositories, private activity, source code, and GitHub credentials are never requested." });
      setVerificationCode("");
      setNotice("GitHub profile disconnected.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not disconnect GitHub profile.");
    } finally {
      setWorking(null);
    }
  }

  if (loading) return <section className="github-review-page leetcode-review-page"><LoadingBlock label="Loading GitHub Review..." /></section>;

  const connection = dashboard?.connection;
  const review = dashboard?.review;
  return (
    <section className="github-review-page leetcode-review-page">
      <header className="github-page-heading leetcode-page-heading">
        <button className="circle-back" onClick={onBack}><ArrowLeft size={15} /> Career</button>
        <div className="github-heading-row leetcode-heading-row">
          <div><p className="eyebrow">Career dashboard</p><h1>GitHub Review</h1><p>Turn public GitHub evidence into a practical portfolio health view: what is current, what is easy to evaluate, and what to strengthen next. It is deterministic—no LLM calls, private-repository access, or source-code analysis.</p></div>
          {connection && <div className="github-heading-actions leetcode-heading-actions"><button className="ghost-button" onClick={refresh} disabled={working !== null}><RefreshCw size={16} className={working === "refresh" ? "spin" : ""} /> Refresh</button><button className="github-disconnect leetcode-disconnect" title="Disconnect GitHub" aria-label="Disconnect GitHub" onClick={disconnect} disabled={working !== null}><X size={18} /></button></div>}
        </div>
      </header>

      {error && <ErrorBlock message={error} />}
      {notice && <p className="github-notice leetcode-notice"><CheckCircle2 size={16} /> {notice}</p>}

      {!dashboard?.connected && <ConnectPanel usernameOrUrl={usernameOrUrl} onUsernameChange={setUsernameOrUrl} onConnect={connect} working={working === "connect"} />}
      {dashboard?.connected && connection && <>
        <ProfileHeader connection={connection} review={review || null} />
        {!connection.verified && <VerificationPanel username={connection.username} verificationCode={verificationCode} onCodeChange={setVerificationCode} onVerify={verify} onRegenerate={connect} working={working} />}
        {review ? <>
          <nav className="github-tabs leetcode-tabs" aria-label="GitHub review views">
            {TABS.map((item) => <button key={item.id} className={tab === item.id ? "selected" : ""} onClick={() => setTab(item.id)}>{item.label}</button>)}
          </nav>
          <ReviewContent tab={tab} review={review} />
          <p className="github-source-note leetcode-source-note"><CircleAlert size={15} /> {dashboard.source_note}</p>
        </> : <LoadingBlock label="Preparing the first saved portfolio review..." />}
      </>}
    </section>
  );
}

function ConnectPanel({ usernameOrUrl, onUsernameChange, onConnect, working }: { usernameOrUrl: string; onUsernameChange: (value: string) => void; onConnect: () => void; working: boolean }) {
  return <section className="github-connect-panel leetcode-connect-panel panel">
    <div className="github-connect-mark leetcode-connect-mark"><Github size={27} /></div>
    <div><p className="eyebrow">Public profile connection</p><h2>Start with your GitHub profile</h2><p>Paste a username or a public <code>github.com/...</code> link. We read public profile and public repository metadata only, then ask you to prove ownership before Readiness can use it.</p></div>
    <form onSubmit={(event) => { event.preventDefault(); onConnect(); }}>
      <label>GitHub username or profile link<input value={usernameOrUrl} onChange={(event) => onUsernameChange(event.target.value)} placeholder="e.g. octocat or github.com/octocat" autoComplete="off" /></label>
      <button className="dark-button" disabled={working || !usernameOrUrl.trim()}>{working ? <><LoaderCircle size={16} className="spin" /> Connecting</> : <><Link2 size={16} /> Connect profile</>}</button>
    </form>
    <small>Do not share a GitHub password, personal access token, or browser cookie here.</small>
  </section>;
}

function ProfileHeader({ connection, review }: { connection: NonNullable<GitHubReview["connection"]>; review: GitHubReview["review"] }) {
  const profile = review?.profile;
  const label = profile?.name || connection.username;
  const profileUrl = safeUrl(profile?.profile_url) || `https://github.com/${encodeURIComponent(connection.username)}`;
  return <section className="github-profile-header leetcode-profile-header panel">
    <div className="github-avatar leetcode-avatar">{profile?.avatar_url ? <img src={profile.avatar_url} alt="" referrerPolicy="no-referrer" /> : <span>{label.slice(0, 1).toUpperCase()}</span>}</div>
    <div className="github-profile-copy leetcode-profile-copy"><div><p className="eyebrow">Public GitHub profile</p><h2>{label}</h2></div><a href={profileUrl} target="_blank" rel="noreferrer">@{connection.username} <ChevronRight size={14} /></a><p>{connection.verified ? "Verified public portfolio evidence contributes only to the separate project-portfolio dimension in Readiness." : "Preview is available. Verify ownership before Readiness can use this public portfolio evidence."}</p></div>
    <div className="github-profile-meta leetcode-profile-meta"><span className={connection.verified ? "verified" : "preview"}>{connection.verified ? <ShieldCheck size={15} /> : <CircleAlert size={15} />}{connection.verified ? "Verified" : "Preview only"}</span>{review && <small>{review.stats.public_repositories.toLocaleString()} public repos</small>}{profile?.created_at && <small>Joined <strong>{formatMonthYear(profile.created_at)}</strong></small>}</div>
  </section>;
}

function VerificationPanel({ username, verificationCode, onCodeChange, onVerify, onRegenerate, working }: { username: string; verificationCode: string; onCodeChange: (value: string) => void; onVerify: () => void; onRegenerate: () => void; working: string | null }) {
  return <section className="github-verification leetcode-verification panel">
    <ShieldCheck size={24} />
    <div><p className="eyebrow">One-time profile verification</p><h2>Confirm this public account is yours.</h2><ol><li>Open your GitHub profile and add the code to your public bio.</li><li>Save it, then return here and verify. You may remove it after verification.</li></ol></div>
    <div className="github-verification-actions leetcode-verification-actions"><label>Bio code<input value={verificationCode} onChange={(event) => onCodeChange(event.target.value.toUpperCase())} placeholder="GITHUB-VERIFY-..." autoComplete="off" /></label><button className="dark-button" onClick={onVerify} disabled={working !== null || !verificationCode.trim()}>{working === "verify" ? <LoaderCircle size={16} className="spin" /> : <CheckCircle2 size={16} />} Verify</button><button className="link-button" onClick={onRegenerate} disabled={working !== null}>New code</button><small>Connected as @{username}</small></div>
  </section>;
}

function ReviewContent({ tab, review }: { tab: ReviewTab; review: NonNullable<GitHubReview["review"]> }) {
  if (tab === "projects") return <ProjectsPanel repositories={review.top_repositories} stats={review.stats} detailed />;
  if (tab === "activity") return <ActivityPanel activity={review.public_activity} detailed />;
  if (tab === "languages") return <LanguagesPanel languages={review.languages} />;
  if (tab === "improve") return <ImprovePanel review={review} />;
  return <>
    <section className="github-stat-grid leetcode-stat-grid">
      <Stat icon={<Target />} label="Portfolio stage" value={review.portfolio_stage} detail="A public-evidence reading, not a skill rating" />
      <Stat icon={<FolderGit2 />} label="Projects ready to show" value={`${review.stats.showcase_ready_projects || 0}`} detail="Description, topics, plus a link or license" />
      <Stat icon={<Activity />} label="Current original projects" value={`${review.stats.active_repositories_90_days}`} detail="Repository updates in the last 90 days" />
      <Stat icon={<Github />} label="Public activity sample" value={review.public_activity ? `${review.public_activity.active_days_observed} days` : "Repo-only"} detail={review.public_activity ? `${review.public_activity.events_observed} recent public events observed` : "GitHub event feed was unavailable"} />
    </section>
    <section className="github-overview-grid leetcode-overview-grid">
      <ScorePanel review={review} />
      <PortfolioPanel review={review} />
      <SignalsPanel review={review} />
      <ProjectsPanel repositories={review.top_repositories} stats={review.stats} />
      <ImprovePanel review={review} compact />
      <ActivityPanel activity={review.public_activity} />
    </section>
  </>;
}

function Stat({ icon, label, value, detail }: { icon: ReactNode; label: string; value: string; detail: string }) {
  return <article><span>{icon}</span><small>{label}</small><strong>{value}</strong><em>{detail}</em></article>;
}

function ScorePanel({ review }: { review: NonNullable<GitHubReview["review"]> }) {
  return <section className="github-score-panel leetcode-score-panel leetcode-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Portfolio health</p><h2>Evidence, not a skill rating</h2></div><Target size={19} /></div><div className="leetcode-score-number"><strong>{Math.round(review.profile_score)}</strong><span>/100</span></div><p className="github-score-summary">{review.portfolio_summary}</p><div className="leetcode-component-list">{review.components.map((item) => <div key={item.key} title={item.evidence}><span>{item.label}<small>{item.weight}%</small></span><div><i style={{ width: `${item.score}%` }} /></div><strong>{Math.round(item.score)}</strong></div>)}</div></section>;
}

function PortfolioPanel({ review }: { review: NonNullable<GitHubReview["review"]> }) {
  const { stats, profile } = review;
  return <section className="github-portfolio-panel leetcode-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Portfolio coverage</p><h2>What a reviewer can see</h2></div><Github size={19} /></div><dl><div><dt>Maintained originals</dt><dd>{stats.maintained_repositories}</dd></div><div><dt>Current this year</dt><dd>{stats.active_repositories_365_days}</dd></div><div><dt>Visible project links</dt><dd>{review.project_signals.find((item) => item.key === "demos")?.completed || 0}</dd></div><div><dt>Profile context</dt><dd>{[profile.has_bio, profile.website_url, profile.company, profile.location].filter(Boolean).length}/4</dd></div></dl><small>Repository pushes show project currency, not authorship. Source code, private activity, followers, and issue counts are not used.</small></section>;
}

function SignalsPanel({ review }: { review: NonNullable<GitHubReview["review"]> }) {
  return <section className="github-signals-panel leetcode-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Project completeness</p><h2>Signals a reviewer can verify</h2></div><CheckCircle2 size={19} /></div><div className="github-signal-grid">{review.project_signals.map((signal) => <article key={signal.key} title={signal.detail}><span>{signal.label}</span><strong>{signal.completed}/{signal.total}</strong><div><i style={{ width: `${signal.total ? (signal.completed / signal.total) * 100 : 0}%` }} /></div></article>)}</div>{review.focus_projects.length > 0 && <div className="github-focus-list"><small>Best first fixes</small>{review.focus_projects.map((project) => <a key={project.url} href={safeUrl(project.url) || undefined} target="_blank" rel="noreferrer"><strong>{project.name}</strong><span>Add {project.missing.join(", ")}</span></a>)}</div>}</section>;
}

function LanguagesPanel({ languages, compact = false }: { languages: NonNullable<GitHubReview["review"]>["languages"]; compact?: boolean }) {
  return <section className={`github-language-panel leetcode-panel ${compact ? "compact" : ""}`}><div className="leetcode-panel-heading"><div><p className="eyebrow">Languages</p><h2>{compact ? "Public project mix" : "Primary language mix"}</h2></div><Code2 size={19} /></div>{languages.length ? <div className="github-language-list">{languages.map((language) => <div key={language.name}><span>{language.name}</span><div><i style={{ width: `${language.percent}%` }} /></div><strong>{language.repositories}</strong></div>)}</div> : <p className="muted">No primary-language metadata was returned from public repositories.</p>}<small>Counts use each public repository’s declared primary language; they are not byte-level code analysis.</small></section>;
}

function ProjectsPanel({ repositories, stats, detailed = false }: { repositories: NonNullable<GitHubReview["review"]>["top_repositories"]; stats: NonNullable<GitHubReview["review"]>["stats"]; detailed?: boolean }) {
  return <section className={`github-projects-panel leetcode-panel ${detailed ? "detailed" : ""}`}><div className="leetcode-panel-heading"><div><p className="eyebrow">Public projects</p><h2>{detailed ? "Best evidence to show a reviewer" : "Project highlights"}</h2></div><FolderGit2 size={19} /></div>{stats.repository_sample_truncated && <p className="github-sample-note">The reading used the {stats.repositories_analyzed.toLocaleString()} most recently updated public repositories out of {stats.public_repositories.toLocaleString()} total.</p>}{repositories.length ? <div className="github-project-grid">{repositories.map((repository) => { const signals = repository.portfolio_signals || []; return <a key={repository.url} href={safeUrl(repository.url) || undefined} target="_blank" rel="noreferrer"><div><strong>{repository.name}</strong><span>{repository.primary_language || "No language"}</span></div><p>{repository.description || "No public description added."}</p><small><Star size={13} /> {repository.stars.toLocaleString()} <GitFork size={13} /> {repository.forks.toLocaleString()} {repository.pushed_at ? <>· updated {formatDate(repository.pushed_at)}</> : null}</small>{signals.length > 0 && <em>{signals.map((signal) => <i key={signal}>{signal === "demo" ? "live link" : signal}</i>)}</em>}{repository.topics.length > 0 && <em>{repository.topics.slice(0, 3).map((topic) => <i key={topic}>#{topic}</i>)}</em>}</a>; })}</div> : <p className="muted">No maintained original public repositories with visible project metadata were returned.</p>}</section>;
}

function ActivityPanel({ activity, detailed = false }: { activity: NonNullable<GitHubReview["review"]>["public_activity"]; detailed?: boolean }) {
  if (!activity) return <section className="github-activity-panel leetcode-panel"><div className="leetcode-panel-heading"><div><p className="eyebrow">Public activity</p><h2>Repository evidence is still available</h2></div><Activity size={19} /></div><p className="muted">GitHub's bounded public event feed was unavailable for this refresh. It never affects the portfolio-health score.</p></section>;
  return <section className={`github-activity-panel leetcode-panel ${detailed ? "detailed" : ""}`}><div className="leetcode-panel-heading"><div><p className="eyebrow">Recent public activity</p><h2>{activity.active_days_observed} active public day{activity.active_days_observed === 1 ? "" : "s"} observed</h2></div><Activity size={19} /></div><div className="github-activity-metrics"><span>{activity.events_observed} events sampled</span><span>{activity.repositories_touched} repositories touched</span>{activity.window_start && <span>{formatDate(activity.window_start)} – {formatDate(activity.window_end || activity.window_start)}</span>}</div><div className="github-activity-body"><div className="github-activity-types">{activity.by_type.map((item) => <div key={item.key}><strong>{item.count}</strong><span>{item.label}</span></div>)}</div><div className="github-event-list">{activity.recent_events.map((event, index) => <article key={`${event.created_at}-${event.repository}-${index}`}><strong>{event.label}</strong><span>{event.repository || "Public GitHub activity"}{event.action ? ` · ${event.action}` : ""}</span><time>{formatDate(event.created_at)}</time></article>)}</div></div><small>GitHub public events are a recent, capped activity sample—not a complete contribution history—and do not change the score.</small></section>;
}

function ImprovePanel({ review, compact = false }: { review: NonNullable<GitHubReview["review"]>; compact?: boolean }) {
  const recommendations = compact ? review.recommendations.slice(0, 2) : review.recommendations;
  return <section className={`github-improve-panel leetcode-improve-panel leetcode-panel ${compact ? "compact" : ""}`}><div className="leetcode-panel-heading"><div><p className="eyebrow">Next portfolio moves</p><h2>{compact ? "Suggested next moves" : "A practical project ladder"}</h2></div><Sparkles size={19} /></div><div>{recommendations.map((item) => <article key={item.position}><span>{item.position}</span><div><strong>{item.title}</strong><small>{labelForComponent(item.component_key)}</small><p>{compact ? item.reason : item.action}</p></div></article>)}</div></section>;
}

function labelForComponent(value: string) {
  return ({ project_foundation: "Foundation", maintenance_signal: "Maintenance", delivery_evidence: "Delivery", public_impact: "Impact" } as Record<string, string>)[value] || "Portfolio";
}

function safeUrl(value: string | undefined) {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "recently" : date.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

function formatMonthYear(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "recently" : date.toLocaleDateString(undefined, { month: "short", year: "numeric" });
}
