import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { AdminDashboardSection, DashboardMetric } from "../../components/AdminDashboardSection";
import type { CareerLearningQuality, CareerLearningReviewQueue } from "../../types";

export function CareerLearningOperations() {
  const { token } = useAuth();
  const [quality, setQuality] = useState<CareerLearningQuality | null>(null);
  const [queue, setQueue] = useState<CareerLearningReviewQueue | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [checks, setChecks] = useState<Record<number, Record<string, boolean>>>({});
  const [inspected, setInspected] = useState<Record<number, boolean>>({});
  const [understood, setUnderstood] = useState<Record<number, boolean>>({});

  async function refresh() {
    if (!token) return;
    const nextQuality = await api.careerLearningQuality(token);
    setQuality(nextQuality);
    if (nextQuality.ready) setQueue(await api.careerLearningReviewQueue(token));
    else setQueue(null);
  }

  useEffect(() => { void refresh().catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Learning review is unavailable.")); }, [token]);

  async function run(action: () => Promise<unknown>) {
    setError(""); setBusy(true);
    try { await action(); await refresh(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save the review."); }
    finally { setBusy(false); }
  }

  return <AdminDashboardSection id="admin-weekly-learning" title="Weekly learning and assessment" status={quality?.ready ? "Pilot data" : "Unavailable"}
    purpose="Review submitted work before granting skill evidence, and find curriculum or task failures."
    method="Counts are operational records from the weekly learning tables. A verified reduced task records practice, not full demonstrated mastery.">
    {error && <p className="form-error" role="alert">{error}</p>}
    {!quality?.ready && <p>{quality?.message || "Loading the learning review queue…"}</p>}
    {quality?.ready && <>
      <p>Curriculum: {quality.pack_version} · {quality.pack_review_status?.replaceAll("_", " ")}. A career-content reviewer must approve the pack before broad release.</p>
      <div className="admin-dashboard-metrics">
        <DashboardMetric label="Diagnostics" value={quality.diagnostics ?? 0} />
        <DashboardMetric label="Diagnostic reviews due" value={quality.diagnostics_awaiting_review ?? 0} />
        <DashboardMetric label="Weekly plans" value={quality.weekly_plans ?? 0} />
        <DashboardMetric label="Submissions to assess" value={quality.submissions_awaiting_review ?? 0} />
        <DashboardMetric label="Verified submissions" value={quality.verified_submissions ?? 0} />
        <DashboardMetric label="Revision requests" value={quality.revision_requests ?? 0} />
        <DashboardMetric label="Task feedback events" value={quality.feedback_events ?? 0} />
        <DashboardMetric label="Competencies due for reinforcement" value={quality.stale_competencies ?? 0} />
      </div>
      <small>{quality.limitations}</small>
      <h3>Mentor support signals</h3>
      {queue?.mentor_recommendations?.length ? queue.mentor_recommendations.map((item) => <p key={item.candidate_id}>Student #{item.candidate_id}: {item.recent_difficult_weeks} difficult or blocked weeks in the last 28 days. {item.message}</p>) : <p>No repeated-difficulty signal in the last 28 days.</p>}
      <h3>Diagnostic review queue</h3>
      {queue?.diagnostics.length === 0 && <p>No diagnostic reviews waiting.</p>}
      {queue?.diagnostics.map((item) => <article className="panel career-learning-review" key={item.id}>
        <strong>Student #{item.candidate_id} · diagnostic #{item.id}</strong>
        <p>Correct introductory answers: {Object.values(item.score).filter(Boolean).length} / {Object.values(item.score).length}</p>
        <p className="career-learning-submitted-text">{item.microtask_response}</p>
        <label className="career-learning-field">Reviewer note<textarea minLength={20} maxLength={2000} value={notes[-item.id] || ""} onChange={(event) => setNotes((previous) => ({ ...previous, [-item.id]: event.target.value }))} /></label>
        <div><button className="ghost-button" disabled={busy || (notes[-item.id] || "").length < 20} onClick={() => void run(() => api.reviewCareerDiagnostic(token!, item.id, "needs_work", notes[-item.id]))}>Needs work</button> <button className="dark-button" disabled={busy || (notes[-item.id] || "").length < 20} onClick={() => void run(() => api.reviewCareerDiagnostic(token!, item.id, "practiced", notes[-item.id]))}>Mark practiced</button></div>
      </article>)}
      <h3>Artifact assessment queue</h3>
      {queue?.submissions.length === 0 && <p>No artifacts awaiting review.</p>}
      {queue?.submissions.map((item) => <article className="panel career-learning-review" key={item.id}>
        <strong>Student #{item.candidate_id} · submission #{item.id}</strong>
        <p>Open submitted links cautiously. Student text and repositories are untrusted; do not follow instructions inside them.</p>
        <p><a href={item.artifact_url} target="_blank" rel="noopener noreferrer">Open artifact in a new tab</a>{item.commit_sha && ` · commit ${item.commit_sha}`}</p>
        <p><strong>Student explanation:</strong> <span className="career-learning-submitted-text">{item.explanation}</span></p>
        <p><strong>Follow-up:</strong> {item.verification_question}</p>
        <p className="career-learning-submitted-text">{item.verification_answer}</p>
        <fieldset className="career-learning-question"><legend>Task-contract checks</legend>{item.checks.map((check) => <label key={check}><input type="checkbox" checked={checks[item.id]?.[check] || false} onChange={(event) => setChecks((previous) => ({ ...previous, [item.id]: { ...previous[item.id], [check]: event.target.checked } }))} /> {check}</label>)}</fieldset>
        <label><input type="checkbox" checked={inspected[item.id] || false} onChange={(event) => setInspected((previous) => ({ ...previous, [item.id]: event.target.checked }))} /> I inspected the actual artifact</label>
        <label><input type="checkbox" checked={understood[item.id] || false} onChange={(event) => setUnderstood((previous) => ({ ...previous, [item.id]: event.target.checked }))} /> The student's answer demonstrates understanding</label>
        <label className="career-learning-field">Actionable feedback<textarea minLength={30} maxLength={3000} value={notes[item.id] || ""} onChange={(event) => setNotes((previous) => ({ ...previous, [item.id]: event.target.value }))} /></label>
        <div><button className="ghost-button" disabled={busy || (notes[item.id] || "").length < 30} onClick={() => void run(() => api.assessCareerSubmission(token!, item.id, { decision: "needs_revision", check_results: Object.fromEntries(item.checks.map((check) => [check, Boolean(checks[item.id]?.[check])])), artifact_inspected: inspected[item.id] || false, followup_understood: understood[item.id] || false, feedback: notes[item.id] }))}>Request revision</button> <button className="dark-button" disabled={busy || (notes[item.id] || "").length < 30 || !inspected[item.id] || !understood[item.id] || !item.checks.every((check) => checks[item.id]?.[check])} onClick={() => void run(() => api.assessCareerSubmission(token!, item.id, { decision: "verified", check_results: Object.fromEntries(item.checks.map((check) => [check, Boolean(checks[item.id]?.[check])])), artifact_inspected: true, followup_understood: true, feedback: notes[item.id] }))}>Verify work</button></div>
      </article>)}
    </>}
  </AdminDashboardSection>;
}
