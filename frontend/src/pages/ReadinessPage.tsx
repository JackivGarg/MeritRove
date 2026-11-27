import { useEffect, useState } from "react";
import { Code2, DatabaseZap, FileCheck2, Github, Link2, MessageSquareText, RefreshCw, ShieldCheck, TerminalSquare } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { ErrorBlock, LoadingBlock } from "../components/StateBlock";
import { ReadinessSnapshot } from "../features/readiness/ReadinessSnapshot";
import { ReadinessHistoryChart } from "../features/readiness/ReadinessHistoryChart";
import { navigate } from "../router";
import type { PlacementReadiness, ReadinessHistoryPoint } from "../types";

export function ReadinessPage() {
  const { token } = useAuth();
  const [readiness, setReadiness] = useState<PlacementReadiness | null>(null);
  const [error, setError] = useState("");
  const [history, setHistory] = useState<ReadinessHistoryPoint[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    if (!token) return;
    api.readiness(token)
      .then(async (snapshot) => { setReadiness(snapshot); setHistory((await api.readinessHistory(token)).history); })
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load readiness"));
  }, [token]);

  async function refresh() {
    if (!token) return;
    setRefreshing(true);
    setError("");
    try {
      const snapshot = await api.refreshReadiness(token);
      const trend = await api.readinessHistory(token);
      setReadiness(snapshot);
      setHistory(trend.history);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not refresh readiness");
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <section className="page-grid readiness-page">
      <div className="page-hero slim readiness-hero">
        <div><p className="eyebrow">Your preparation, at a glance</p><h1>Readiness</h1><p>See where you stand, what supports your score, and what to work on next.</p></div>
        <button className="ghost-button" onClick={refresh} disabled={refreshing}><RefreshCw size={16} className={refreshing ? "spin" : ""} /> {refreshing ? "Refreshing" : "Check new evidence"}</button>
      </div>
      {error && <ErrorBlock message={error} />}
      {!error && !readiness && <LoadingBlock label="Checking placement evidence..." />}
      {readiness && <>
        <ReadinessSnapshot readiness={readiness} />
        {readiness.recommendation.dimension === "portfolio" && <section className="home-next-task panel">
          <div><p className="eyebrow">Put your skills to work</p><h2>{readiness.recommendation.title}</h2><p>{readiness.recommendation.reason}</p></div>
          <button className="dark-button" onClick={() => navigate("missions")}>Find a practical task</button>
        </section>}
        <section className="readiness-evidence-section" aria-labelledby="readiness-evidence-title">
          <div className="readiness-section-heading"><div><p className="eyebrow">Behind your score</p><h2 id="readiness-evidence-title">Your evidence</h2></div><p>Completed work and verified profiles</p></div>
        <section className="evidence-grid" aria-label="Readiness evidence counts">
          <Evidence icon={<MessageSquareText size={19} />} label="Ready reports" value={readiness.evidence.ready_interview_reports} />
          <Evidence icon={<FileCheck2 size={19} />} label="Resume reviews" value={readiness.evidence.resume_reviews} />
          <Evidence icon={<TerminalSquare size={19} />} label="Submitted DSA" value={readiness.evidence.submitted_dsa_attempts} />
          <Evidence icon={<Code2 size={19} />} label="Verified LeetCode" value={readiness.evidence.verified_leetcode_profiles || 0} />
          <Evidence icon={<Github size={19} />} label="Verified GitHub" value={readiness.evidence.verified_github_profiles || 0} />
          <Evidence icon={<DatabaseZap size={19} />} label="Total evidence" value={readiness.evidence.total} />
        </section>
        </section>
        <ReadinessHistoryChart history={history} />
        {readiness.resume_insights && <section className="readiness-resume-insights panel"><div><p className="eyebrow">Resume readiness</p><h2>{Math.round(readiness.resume_insights.score || 0)}<span className="readiness-score-denominator"> / 100</span></h2><p>{readiness.resume_insights.fresher_project_path ? "Your projects support your experience signal." : "Based on your latest resume review."}</p><button className="ghost-button" onClick={() => navigate("resume")}>Review resume</button></div><div><strong>What's working</strong>{readiness.resume_insights.passed.length ? readiness.resume_insights.passed.map((item) => <span key={item}>✓ {item}</span>) : <span>Complete a review to see your strengths.</span>}</div>{readiness.resume_insights.missing.length > 0 && <div><strong>Next edits</strong>{readiness.resume_insights.missing.map((item) => <span key={item}>! {item}</span>)}</div>}</section>}
        <section className="readiness-profiles-section" aria-labelledby="readiness-profiles-title">
          <div className="readiness-section-heading"><div><p className="eyebrow">Supporting signals</p><h2 id="readiness-profiles-title">Coding &amp; projects</h2></div><p>Connect, verify, and review your public work</p></div>
          <div className="readiness-profile-grid"><LeetCodeReadinessEvidence readiness={readiness} /><GitHubReadinessEvidence readiness={readiness} /></div>
        </section>
      </>}
    </section>
  );
}

function LeetCodeReadinessEvidence({ readiness }: { readiness: PlacementReadiness }) {
  const profile = readiness.evidence.leetcode;
  if (!profile?.connected) {
    return <section className="readiness-leetcode-link panel"><Code2 size={24} /><div><p className="eyebrow">LeetCode</p><h2>Add your coding practice</h2><p>Connect and verify your public profile to include problem coverage and practice consistency.</p></div><button className="dark-button" onClick={() => navigate("career", { view: "leetcode" })}><Link2 size={16} /> Connect LeetCode</button></section>;
  }
  if (!profile.verified) {
    return <section className="readiness-leetcode-link panel preview"><Code2 size={24} /><div><p className="eyebrow">LeetCode preview</p><h2>@{profile.username} is connected, not verified</h2><p>Review public activity in Career, then confirm ownership before it becomes readiness evidence.</p></div><button className="dark-button" onClick={() => navigate("career", { view: "leetcode" })}><ShieldCheck size={16} /> Verify profile</button></section>;
  }
  return <section className="readiness-leetcode-link panel verified"><Code2 size={24} /><div><p className="eyebrow">Verified LeetCode evidence</p><h2>@{profile.username} · {Math.round(profile.profile_score || 0)}/100 coding profile</h2><p>{profile.total_solved || 0} public solved problems now inform DSA and practice consistency alongside completed platform attempts.</p></div><button className="ghost-button" onClick={() => navigate("career", { view: "leetcode" })}>Open review</button></section>;
}

function GitHubReadinessEvidence({ readiness }: { readiness: PlacementReadiness }) {
  const profile = readiness.evidence.github;
  if (!profile?.connected) {
    return <section className="readiness-leetcode-link readiness-github-link panel"><Github size={24} /><div><p className="eyebrow">GitHub</p><h2>Bring your projects into view</h2><p>Connect and verify your public profile to include owned repositories and project evidence.</p></div><button className="dark-button" onClick={() => navigate("career", { view: "github" })}><Link2 size={16} /> Connect GitHub</button></section>;
  }
  if (!profile.verified) {
    return <section className="readiness-leetcode-link readiness-github-link panel preview"><Github size={24} /><div><p className="eyebrow">GitHub preview</p><h2>@{profile.username} is connected, not verified</h2><p>Review visible repositories in Career, then confirm ownership before this public portfolio becomes readiness evidence.</p></div><button className="dark-button" onClick={() => navigate("career", { view: "github" })}><ShieldCheck size={16} /> Verify profile</button></section>;
  }
  return <section className="readiness-leetcode-link readiness-github-link panel verified"><Github size={24} /><div><p className="eyebrow">Verified GitHub evidence</p><h2>@{profile.username} · {Math.round(profile.profile_score || 0)}/100 public portfolio</h2><p>{profile.owned_public_repos ?? 0} owned public repositories now inform your project-portfolio readiness. Private repositories are never included.</p></div><button className="ghost-button" onClick={() => navigate("career", { view: "github" })}>Open review</button></section>;
}

function Evidence({ icon, label, value }: { icon: React.ReactNode; label: string; value: number }) {
  return <article><span className="readiness-evidence-icon">{icon}</span><strong>{value}</strong><span>{label}</span></article>;
}
