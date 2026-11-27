import { useEffect, useState } from "react";
import { EyeOff, RefreshCw, X } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/client";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "../components/StateBlock";
import { AdminDashboardSection, DashboardBars, DashboardMetric } from "../components/AdminDashboardSection";
import { CareerMarketOperations } from "../features/career/CareerMarketOperations";
import { CareerLearningOperations } from "../features/career/CareerLearningOperations";

interface AdminUser {
  id: number;
  username: string;
  role: string;
  candidate_name?: string;
  behavior_summary?: string;
  stats?: Record<string, number>;
  sessions?: Array<Record<string, unknown>>;
}

interface ModerationReport {
  id: number;
  post_id?: number | null;
  comment_id?: number | null;
  reason: string;
  status: string;
  content_excerpt: string;
  created_at: string;
}

interface PlannerQuality {
  rubric_version?: string;
  rubrics?: Array<{ key: string; label: string; criteria_count: number; task_count: number; review_status: string }>;
  sample_limit: number;
  active_plans_sampled: number;
  role_counts: Record<string, number>;
  criterion_state_counts: Record<string, number>;
  market_unavailable_plans: number;
  legacy_plans: number;
  connected_evidence_plans: number;
  limitations: string;
}

export function AdminPage() {
  const { token } = useAuth();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [reports, setReports] = useState<ModerationReport[]>([]);
  const [plannerQuality, setPlannerQuality] = useState<PlannerQuality | null>(null);
  const [isLoading, setLoading] = useState(true);
  const [isSummarizing, setSummarizing] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loadErrors, setLoadErrors] = useState<Record<string, string>>({});

  async function load() {
    if (!token) return;
    setLoading(true);
    const [userResult, moderationResult, qualityResult] = await Promise.allSettled([
      api.adminUsers(token), api.communityModerationReports(token), api.plannerQuality(token)
    ]);
    const errors: Record<string, string> = {};
    if (userResult.status === "fulfilled") setUsers(userResult.value.users as AdminUser[]);
    else errors.users = userResult.reason instanceof Error ? userResult.reason.message : "Could not load candidate activity";
    if (moderationResult.status === "fulfilled") setReports(moderationResult.value.reports);
    else errors.moderation = moderationResult.reason instanceof Error ? moderationResult.reason.message : "Could not load reports";
    if (qualityResult.status === "fulfilled") setPlannerQuality(qualityResult.value);
    else errors.quality = qualityResult.reason instanceof Error ? qualityResult.reason.message : "Could not load roadmap quality";
    setLoadErrors(errors);
    setLoading(false);
  }

  useEffect(() => {
    load();
  }, [token]);

  async function summarize() {
    if (!token) return;
    setSummarizing(true);
    setMessage("");
    try {
      const result = await api.summarizeBehavior(token);
      setMessage(`Processed ${result.processed_rows} raw rows for ${result.processed_users} users.`);
      await load();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not summarize behavior");
    } finally {
      setSummarizing(false);
    }
  }

  async function resolveReport(report: ModerationReport, action: "hide" | "dismiss") {
    if (!token) return;
    setError("");
    try {
      if (action === "hide") {
        const contentType = report.post_id ? "post" : "comment";
        const contentId = report.post_id || report.comment_id;
        if (contentId) await api.moderateCommunityContent(token, contentType, contentId, "hidden");
        await api.resolveCommunityReport(token, report.id, "reviewed");
      } else {
        await api.resolveCommunityReport(token, report.id, "dismissed");
      }
      setReports((current) => current.map((row) => row.id === report.id ? { ...row, status: action === "hide" ? "reviewed" : "dismissed" } : row));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not resolve community report");
    }
  }

  const candidates = users.filter((user) => user.role === "candidate");
  const pendingReports = reports.filter((report) => report.status === "pending");
  const evidenceStates = plannerQuality ? Object.entries(plannerQuality.criterion_state_counts).map(([label, value]) => ({ label: label.replaceAll("_", " "), value })) : [];
  const roleMix = plannerQuality ? Object.entries(plannerQuality.role_counts).map(([label, value]) => ({ label, value })) : [];
  const jumpTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

  return (
    <section className="page-grid">
      <div className="page-hero slim">
        <p className="eyebrow">Admin</p>
        <h1>Career roadmap dashboards</h1>
        <p>Inspect the inputs behind roadmaps, the health of the data pipeline, and what is still unavailable. Counts here are operational observations, not claims about the whole job market.</p>
      </div>

      <nav className="panel admin-dashboard-index" aria-label="Admin dashboards">
        <h2>Dashboards on this page</h2>
        <p>Open any section to see its purpose, source, current data and next action.</p>
        <div>
          <button onClick={() => jumpTo("admin-rubrics")}>Role rubrics</button><button onClick={() => jumpTo("admin-evidence")}>Student evidence</button>
          <button onClick={() => jumpTo("admin-pathways")}>Hiring pathways</button><button onClick={() => jumpTo("admin-observatory")}>Roles & skills</button>
          <button onClick={() => jumpTo("admin-pay")}>Posting pay</button><button onClick={() => jumpTo("admin-programme-pay")}>Programme pay</button><button onClick={() => jumpTo("admin-source-health")}>Collector health</button><button onClick={() => jumpTo("admin-sources")}>Source registry</button>
          <button onClick={() => jumpTo("admin-roadmap-quality")}>Roadmap quality</button><button onClick={() => jumpTo("admin-impact")}>Product impact</button>
          <button onClick={() => jumpTo("admin-weekly-learning")}>Weekly learning</button>
        </div>
      </nav>

      <AdminDashboardSection id="admin-rubrics" title="Role and rubric studio" status={plannerQuality ? "Prototype data" : "Loading / unavailable"}
        purpose="Shows which roles the planner supports and how much preparation guidance is defined for each."
        method="Reads the planner's current role catalog and rubric version. Criteria and tasks are templates until a career reviewer signs them off.">
        {loadErrors.quality && <ErrorBlock message={loadErrors.quality} />}
        {plannerQuality && <>
          <div className="admin-dashboard-metrics"><DashboardMetric label="Supported roles" value={plannerQuality.rubrics?.length ?? "Unavailable"} /><DashboardMetric label="Rubric version" value={plannerQuality.rubric_version || "Reload API"} /></div>
          <div className="admin-dashboard-table-wrap"><table className="admin-dashboard-table"><thead><tr><th>Role</th><th>Criteria</th><th>Tasks</th><th>Review status</th></tr></thead><tbody>
            {plannerQuality.rubrics?.map((rubric) => <tr key={rubric.key}><td>{rubric.label}</td><td>{rubric.criteria_count}</td><td>{rubric.task_count}</td><td>{rubric.review_status}</td></tr>)}
          </tbody></table></div>
        </>}
      </AdminDashboardSection>

      <AdminDashboardSection id="admin-evidence" title="Student evidence quality" status={plannerQuality ? "Live sample" : "Loading / unavailable"}
        purpose="Shows whether roadmaps can cite connected Career activity and how each plan criterion is labelled."
        method="Aggregates up to 200 recently updated active plans. Evidence states count criteria, while connected activity counts plans; neither number proves student skill.">
        {loadErrors.quality && <ErrorBlock message={loadErrors.quality} />}
        {plannerQuality && <>
          <div className="admin-dashboard-metrics"><DashboardMetric label="Active plans sampled" value={plannerQuality.active_plans_sampled} note={`Latest ${plannerQuality.sample_limit} maximum`} /><DashboardMetric label="Plans with connected activity" value={plannerQuality.connected_evidence_plans} /></div>
          <h3>Criterion evidence labels</h3><DashboardBars items={evidenceStates} empty="No criterion evidence has been recorded in the sample." />
          <small>{plannerQuality.limitations}</small>
        </>}
      </AdminDashboardSection>

      <CareerMarketOperations />
      <CareerLearningOperations />

      <AdminDashboardSection id="admin-roadmap-quality" title="Roadmap quality and coverage" status={plannerQuality ? "Live sample" : "Loading / unavailable"}
        purpose="Finds missing market context, legacy plans and the role mix that needs human review."
        method="Reads up to 200 recent active plans. These are coverage checks; reviewer scores for correctness and usefulness have not been collected yet.">
        {loadErrors.quality && <ErrorBlock message={loadErrors.quality} />}
        {plannerQuality && <>
          <div className="admin-dashboard-metrics"><DashboardMetric label="Plans sampled" value={plannerQuality.active_plans_sampled} /><DashboardMetric label="Without a published market claim" value={plannerQuality.market_unavailable_plans} /><DashboardMetric label="Legacy plans" value={plannerQuality.legacy_plans} /></div>
          <h3>Target roles in sampled plans</h3><DashboardBars items={roleMix} empty="No active roadmaps yet." />
          <p className="muted">Next review: sample plans for relevance, feasibility, evidence honesty and unsupported claims. No quality score is inferred from these counts.</p>
        </>}
      </AdminDashboardSection>

      <AdminDashboardSection id="admin-impact" title="Product impact" status="Measurement not started"
        purpose="Will test whether personalized roadmaps help students complete relevant work and reach real application or interview steps."
        method="Requires a reviewed-checklist comparison group, independent assessment and follow-up. Product usage alone cannot show that the roadmap improved outcomes.">
        <div className="admin-dashboard-empty"><strong>No impact cohort has been instrumented.</strong><p>There are no assignment, follow-up, interview or offer measures to display yet. Set up the comparison before interpreting roadmap usage as an outcome.</p></div>
      </AdminDashboardSection>

      <AdminDashboardSection id="admin-candidates" title="Candidate activity" status={loadErrors.users ? "Unavailable" : isLoading ? "Loading" : "Live"}
        purpose="Shows account activity, interview sessions and pending behavior summaries for platform support."
        method="Reads the admin user overview. Session totals are all stored interview sessions; event counts cover only the 25 most recent sessions per user.">
        <div className="admin-dashboard-toolbar"><button className="dark-button" onClick={summarize} disabled={isSummarizing}><RefreshCw size={16} /> Summarize pending insights</button>{message && <span className="saving-note">{message}</span>}</div>
        {loadErrors.users && <ErrorBlock message={loadErrors.users} />}
        {isLoading && <LoadingBlock label="Loading users..." />}
        {!isLoading && !loadErrors.users && <>
          <div className="admin-dashboard-metrics"><DashboardMetric label="Candidate accounts" value={candidates.length} /><DashboardMetric label="Interview sessions" value={candidates.reduce((sum, user) => sum + (user.stats?.interview_sessions || 0), 0)} /><DashboardMetric label="Pending behavior rows" value={candidates.reduce((sum, user) => sum + (user.stats?.pending_behavior_rows || 0), 0)} /></div>
          {users.length === 0 && <EmptyBlock title="No users found" />}
          <div className="admin-grid">{users.map((user) => <article className="admin-card" key={user.id}>
            <div className="panel-header compact"><div><p className="eyebrow">{user.role}</p><h2>{user.candidate_name || user.username}</h2></div><span className="user-badge">{(user.username || "U").charAt(0).toUpperCase()}</span></div>
            <div className="score-row"><Stat label="Sessions" value={user.stats?.interview_sessions} /><Stat label="Recent events" value={user.stats?.recent_event_count} /><Stat label="Pending" value={user.stats?.pending_behavior_rows} /></div>
            <p className="memory-preview">{user.behavior_summary || "No behavior summary yet."}</p>
          </article>)}</div>
        </>}
      </AdminDashboardSection>

      <AdminDashboardSection id="admin-moderation" title="Community moderation" status={loadErrors.moderation ? "Unavailable" : isLoading ? "Loading" : "Live"}
        purpose="Shows reports that need a moderator decision."
        method="Reads community report records; hiding content marks a report reviewed, while dismissal closes it without hiding the content.">
        {loadErrors.moderation && <ErrorBlock message={loadErrors.moderation} />}
        {!loadErrors.moderation && <div className="admin-dashboard-metrics"><DashboardMetric label="Pending reports" value={pendingReports.length} /></div>}
        {!isLoading && !loadErrors.moderation && pendingReports.length === 0 && <p className="muted">No pending community reports.</p>}
        <div className="moderation-list">
          {pendingReports.map((report) => <article key={report.id}>
            <div><strong>{report.post_id ? "Reported post" : "Reported comment"}</strong><p>{report.content_excerpt}</p><small>{report.reason}</small></div>
            <div><button className="danger-button" onClick={() => resolveReport(report, "hide")}><EyeOff size={15} /> Hide</button><button className="ghost-button" onClick={() => resolveReport(report, "dismiss")}><X size={15} /> Dismiss</button></div>
          </article>)}
        </div>
      </AdminDashboardSection>
      {error && <ErrorBlock message={error} />}
    </section>
  );
}

function Stat({ label, value }: { label: string; value?: number }) {
  return (
    <div className="score-card">
      <span>{label}</span>
      <strong>{value ?? 0}</strong>
    </div>
  );
}
