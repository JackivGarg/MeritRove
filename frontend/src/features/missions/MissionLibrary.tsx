import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  BadgeCheck,
  CheckCircle2,
  CircleAlert,
  Clock3,
  Code2,
  Eye,
  FileCheck2,
  HeartHandshake,
  LoaderCircle,
  LockKeyhole,
  Send,
  ShieldCheck,
  UploadCloud
} from "lucide-react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { navigate } from "../../router";
import type {
  CareerMissionAssignment,
  CareerMissionCatalogItem,
  CareerMissionDashboard,
  CareerMissionSubmissionInput
} from "../../types";
import "./MissionLibrary.css";

type TaskCadence = "weekly" | "biweekly";
type TaskView = "catalog" | "detail" | "submit";

interface MissionLibraryProps {
  initialTask?: string | null;
  onAddToCard?: (id: number) => void;
  dashboard: CareerMissionDashboard | null;
  activeMission: CareerMissionAssignment | null;
  actionKey: string;
  onClaim: (missionKey: string) => Promise<boolean>;
  onSubmitted: () => Promise<void>;
  onOpenGallery: () => void;
}

function formatDate(value: string | null | undefined, includeTime = false) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not recorded";
  return date.toLocaleDateString(undefined, includeTime
    ? { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }
    : { day: "numeric", month: "short", year: "numeric" });
}

function deadlineLabel(value: string | null | undefined) {
  if (!value) return "Deadline unavailable";
  const days = Math.ceil((new Date(value).getTime() - Date.now()) / 86_400_000);
  if (days < 0) return `${Math.abs(days)} day${Math.abs(days) === 1 ? "" : "s"} late — revisions are still accepted`;
  if (days === 0) return "Due today";
  return `${days} day${days === 1 ? "" : "s"} remaining`;
}

function initialSubmission(task: CareerMissionAssignment): CareerMissionSubmissionInput {
  const current = task.submission;
  return {
    repository_url: current?.repository_url || "",
    commit_sha: current?.commit_sha || "",
    deployment_url: current?.deployment_url || "",
    demo_url: current?.demo_url || "",
    reflection: current?.reflection || "",
    declared_files: current?.declared_files || [],
    is_public: current?.is_public ?? true
  };
}

function cadenceFor(task: Pick<CareerMissionCatalogItem | CareerMissionAssignment, "duration_days"> & { cadence?: TaskCadence }) {
  return task.cadence || (task.duration_days >= 14 ? "biweekly" : "weekly");
}

function typeIcon(type: string) {
  if (type === "debugging") return <CircleAlert size={18} />;
  if (type.includes("api")) return <Code2 size={18} />;
  if (type === "project_clone") return <FileCheck2 size={18} />;
  return <BadgeCheck size={18} />;
}

export function MissionLibrary({ initialTask, onAddToCard, dashboard, activeMission, actionKey, onClaim, onSubmitted, onOpenGallery }: MissionLibraryProps) {
  const startingTask = dashboard?.mission_catalog.find((task) => task.key === initialTask);
  const [cadence, setCadence] = useState<TaskCadence>(() => startingTask ? cadenceFor(startingTask) : "weekly");
  const [view, setView] = useState<TaskView>(startingTask ? "detail" : "catalog");
  const [selectedTaskKey, setSelectedTaskKey] = useState(startingTask?.key || "");
  const [receipt, setReceipt] = useState<CareerMissionAssignment | null>(null);

  const tasks = useMemo(
    () => (dashboard?.mission_catalog || []).filter((task) => cadenceFor(task) === cadence),
    [cadence, dashboard?.mission_catalog]
  );
  const selectedTask = useMemo(
    () => (dashboard?.mission_catalog || []).find((task) => task.key === selectedTaskKey) || null,
    [dashboard?.mission_catalog, selectedTaskKey]
  );
  const selectedActiveTask = activeMission?.mission_key === selectedTaskKey ? activeMission : null;
  const submissionTask = receipt?.mission_key === selectedTaskKey ? receipt : selectedActiveTask;
  const weeklyCount = (dashboard?.mission_catalog || []).filter((task) => cadenceFor(task) === "weekly").length;
  const biweeklyCount = (dashboard?.mission_catalog || []).filter((task) => cadenceFor(task) === "biweekly").length;

  useEffect(() => {
    if (view === "submit" && !submissionTask) setView("catalog");
  }, [submissionTask, view]);

  if (!dashboard) return null;

  function openTask(task: CareerMissionCatalogItem) {
    setCadence(cadenceFor(task));
    setSelectedTaskKey(task.key);
    setView("detail");
  }

  async function joinTask(task: CareerMissionCatalogItem) {
    const joined = await onClaim(task.key);
    if (joined) {
      setSelectedTaskKey(task.key);
      setView("detail");
    }
  }

  if (view === "detail" && selectedTask) {
    return <TaskDetail
      task={selectedTask}
      activeTask={selectedActiveTask}
      otherActiveTask={selectedActiveTask ? null : activeMission}
      actionKey={actionKey}
      reviewRemaining={dashboard.review_requirement.remaining}
      onBack={() => setView("catalog")}
      onJoin={joinTask}
      onOpenSubmission={() => { setReceipt(null); setView("submit"); }}
    />;
  }

  if (view === "submit" && submissionTask) {
    return <TaskSubmissionPage task={submissionTask} onBack={() => setView("detail")} onAddToCard={onAddToCard} onSubmitted={async (assignment) => {
      setReceipt(assignment);
      await onSubmitted();
    }} />;
  }

  return <section className="task-library" aria-label="Task library">
    <div className="task-library-toolbar">
      <nav className="task-cadence-switch" aria-label="Task duration">
        <button className={cadence === "weekly" ? "selected" : ""} aria-pressed={cadence === "weekly"} onClick={() => setCadence("weekly")}><strong>Weekly</strong><span>{weeklyCount} tasks · 7 days</span></button>
        <button className={cadence === "biweekly" ? "selected" : ""} aria-pressed={cadence === "biweekly"} onClick={() => setCadence("biweekly")}><strong>Biweekly</strong><span>{biweeklyCount} tasks · 14 days</span></button>
      </nav>
      <span className="task-completed-count"><BadgeCheck size={15} />{dashboard.proof_summary.completed_missions} completed</span>
    </div>

    {activeMission && <section className="task-active-strip"><Clock3 size={18} /><div><strong>Task in progress: {activeMission.title}</strong><span>{deadlineLabel(activeMission.due_at)}. Open it when you are ready to submit.</span></div><button className="ghost-button" onClick={() => { setSelectedTaskKey(activeMission.mission_key); setCadence(cadenceFor(activeMission)); setView("detail"); }}>Open task</button></section>}

    {!activeMission && !dashboard.review_requirement.unlocked && <section className="task-review-strip"><HeartHandshake size={19} /><div><strong>{dashboard.review_requirement.remaining} thoughtful review{dashboard.review_requirement.remaining === 1 ? "" : "s"} unlock your next task.</strong><span>{dashboard.review_requirement.message}</span></div><button className="ghost-button" onClick={onOpenGallery}>Review work</button></section>}

    <ol className="task-card-grid">
      {tasks.map((task) => {
        const isActive = activeMission?.mission_key === task.key;
        return <li key={task.key}><article className={`task-card${isActive ? " active" : ""}`}>
          <div className="task-card-type"><span>{typeIcon(task.mission_type)}</span><small>{task.mission_type_label}</small><em>{task.duration_days} days</em></div>
          <h3>{task.title}</h3>
          <p>{task.summary}</p>
          <footer><span>{isActive ? "Joined · ready for your work" : "Available to join"}</span><button className={isActive ? "dark-button" : "ghost-button"} onClick={() => openTask(task)}>{isActive ? "Continue" : "View task"}<ArrowUpRight size={15} /></button></footer>
        </article></li>;
      })}
      {!tasks.length && <li className="task-empty"><FileCheck2 size={22} /><span>No {cadence} tasks are available for this path yet.</span></li>}
    </ol>

    {!dashboard.plan_id && <section className="task-plan-note"><CircleAlert size={17} /><span>These starter tasks use your profile. A Direction Plan will make upcoming tasks more specific to your role and timeline.</span><button className="link-button" onClick={() => navigate("career-direction")}>Create direction plan</button></section>}
  </section>;
}

function TaskDetail({
  task,
  activeTask,
  otherActiveTask,
  actionKey,
  reviewRemaining,
  onBack,
  onJoin,
  onOpenSubmission
}: {
  task: CareerMissionCatalogItem;
  activeTask: CareerMissionAssignment | null;
  otherActiveTask: CareerMissionAssignment | null;
  actionKey: string;
  reviewRemaining: number;
  onBack: () => void;
  onJoin: (task: CareerMissionCatalogItem) => Promise<void>;
  onOpenSubmission: () => void;
}) {
  const contract = activeTask?.contract || task.contract;
  const instructions = activeTask?.instructions.steps || task.instructions;
  const locked = task.claim_locked;
  const canJoin = !activeTask && !otherActiveTask && !locked && !actionKey;

  return <section className="task-detail">
    <button className="circle-back" onClick={onBack}><ArrowLeft size={15} />All tasks</button>
    <header className="task-detail-header">
      <div><span>{cadenceFor(task) === "biweekly" ? "Biweekly task" : "Weekly task"} · {task.duration_days} days</span><h2>{task.title}</h2><p>{activeTask?.instructions.summary || task.summary}</p></div>
      <div className="task-detail-icon">{typeIcon(task.mission_type)}</div>
    </header>

    {activeTask && <div className="task-detail-progress"><Clock3 size={17} /><span><strong>{deadlineLabel(activeTask.due_at)}</strong>Started {formatDate(activeTask.started_at)} · due {formatDate(activeTask.due_at, true)}</span></div>}

    <div className="task-detail-grid">
      <section><p className="eyebrow">What to do</p><ol>{instructions.map((step) => <li key={step}>{step}</li>)}</ol></section>
      <aside><p className="eyebrow">What to submit</p><ul>{contract.required_artifacts.map((item) => <li key={item}><CheckCircle2 size={14} />{item}</li>)}</ul><div><strong>Required paths</strong><code>{contract.required_paths.join(" · ")}</code><small>Declare at least {contract.minimum_declared_files} project files in your submission.</small></div></aside>
    </div>

    <div className="career-mission-link-row">
      <button className="ghost-button" onClick={() => navigate("community", { view: "circles", query: task.competency })}>Find a Circle for feedback</button>
      <button className="link-button" onClick={() => navigate("community", { space: "bennett-careers" })}>Campus discussions</button>
    </div>
    {activeTask ? <footer className="task-detail-action"><div><strong>{activeTask.submission ? "Your submission can be updated" : "Ready when your work is ready"}</strong><span>Use the submission page to link your repository, exact commit, demo, and file manifest.</span></div><button className="dark-button" onClick={onOpenSubmission}>{activeTask.submission ? "Update submission" : "Submit work"}<UploadCloud size={16} /></button></footer> : <footer className="task-detail-action"><div><strong>{otherActiveTask ? "Finish your active task first" : locked ? "Peer review unlock required" : "Ready to join?"}</strong><span>{otherActiveTask ? "You can only work on one practical task at a time." : locked ? `${reviewRemaining} thoughtful review${reviewRemaining === 1 ? "" : "s"} unlock your next task.` : "The deadline starts only when you join this task."}</span></div>{otherActiveTask ? <button className="dark-button" onClick={() => navigate("missions", { task: otherActiveTask.mission_key })}>Continue active task <ArrowUpRight size={16} /></button> : <button className="dark-button" disabled={!canJoin} onClick={() => void onJoin(task)}>{actionKey === `claim:${task.key}` ? <><LoaderCircle className="inline-spinner" size={15} />Joining…</> : locked ? <><LockKeyhole size={15} />Unavailable</> : <>Join task <ArrowUpRight size={16} /></>}</button>}</footer>}
  </section>;
}

function TaskSubmissionPage({ task, onBack, onSubmitted, onAddToCard }: {
  task: CareerMissionAssignment;
  onBack: () => void;
  onSubmitted: (assignment: CareerMissionAssignment) => Promise<void>;
  onAddToCard?: (id: number) => void;
}) {
  const [revising, setRevising] = useState(false);
  return <section className="task-submission-page"><button className="circle-back" onClick={onBack}><ArrowLeft size={15} />Task details</button><header><p className="eyebrow">Submit work</p><h2>{task.title}</h2><p>Share the exact commit and evidence that represent your finished work. We check the delivery contract; your repository code does not run on the application server.</p></header>{task.submission?.verification_state === "evidence_ready" && !revising ? <section className="task-submission-card" aria-label="Submission receipt">
    <p role="status"><BadgeCheck size={18} /> Submitted. Your delivery record is ready for your Career Card.</p>
    {onAddToCard && <button className="dark-button" onClick={() => onAddToCard(task.id)}>Add to Career Card</button>}
    <button className="link-button" onClick={() => setRevising(true)}>Revise submission</button>
  </section> : <ActiveTaskSubmission task={task} onSubmitted={async (assignment) => { setRevising(false); await onSubmitted(assignment); }} />}</section>;
}

function ActiveTaskSubmission({ task, onSubmitted }: { task: CareerMissionAssignment; onSubmitted: (assignment: CareerMissionAssignment) => Promise<void> }) {
  const { token } = useAuth();
  const [form, setForm] = useState<CareerMissionSubmissionInput>(() => initialSubmission(task));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [manifest, setManifest] = useState(() => initialSubmission(task).declared_files.join("\n"));

  useEffect(() => {
    const current = initialSubmission(task);
    setForm(current);
    setManifest(current.declared_files.join("\n"));
  }, [task.id, task.submission?.id]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setSubmitting(true);
    setError("");
    try {
      const { mission } = await api.submitCareerMission(token, task.id, { ...form, declared_files: manifest.split(/\r?\n/).map((line) => line.trim()).filter(Boolean) });
      await onSubmitted(mission);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not submit task evidence.");
    } finally {
      setSubmitting(false);
    }
  }

  const verification = task.submission?.verification;
  return <section className="task-submission-card">
    {verification && <section className={`task-verification ${task.submission?.verification_state === "evidence_ready" ? "ready" : "attention"}`}><div><ShieldCheck size={20} /><span><strong>{task.submission?.verification_state === "evidence_ready" ? "Delivery contract complete" : "A few delivery details need attention"}</strong><small>{verification.execution.detail}</small></span></div><ul>{verification.checks.map((check) => <li key={check.key} className={check.passed ? "pass" : "fail"}>{check.passed ? <CheckCircle2 size={14} /> : <CircleAlert size={14} />}<span><strong>{check.label}</strong>{!check.passed && <small>{check.detail}</small>}</span></li>)}</ul></section>}
    <form className="task-submit-form" onSubmit={submit}>
      <label>Public GitHub repository<input required value={form.repository_url} placeholder="https://github.com/you/project" onChange={(event) => setForm((current) => ({ ...current, repository_url: event.target.value }))} /></label>
      <label>Pinned commit SHA<input required value={form.commit_sha} placeholder="e.g. a1b2c3d4" onChange={(event) => setForm((current) => ({ ...current, commit_sha: event.target.value }))} /></label>
      <label>Deployment or report URL<input value={form.deployment_url} placeholder="https://your-project.vercel.app" onChange={(event) => setForm((current) => ({ ...current, deployment_url: event.target.value }))} /></label>
      <label>Demo video URL<input value={form.demo_url} placeholder="YouTube, Loom, or Vimeo link" onChange={(event) => setForm((current) => ({ ...current, demo_url: event.target.value }))} /></label>
      <label className="task-field-wide">File manifest — one relative path per line<textarea required rows={5} value={manifest} placeholder={task.contract.required_paths.join("\n")} onChange={(event) => setManifest(event.target.value)} /></label>
      <label className="task-field-wide">What did you build or fix, what was difficult, and what would you improve?<textarea required rows={4} minLength={24} value={form.reflection} onChange={(event) => setForm((current) => ({ ...current, reflection: event.target.value }))} /></label>
      <label className="task-public-toggle task-field-wide"><input type="checkbox" checked={form.is_public} onChange={(event) => setForm((current) => ({ ...current, is_public: event.target.checked }))} /><span><Eye size={16} /><strong>Show this evidence in the task gallery</strong><small>Only public, delivery-complete submissions are visible for peer review.</small></span></label>
      {error && <p className="form-error task-field-wide">{error}</p>}
      <div className="task-submit-actions task-field-wide"><small>Submitting again updates this task’s evidence record. Your selected commit remains the reference for this delivery.</small><button className="dark-button" disabled={submitting}>{submitting ? <><LoaderCircle className="inline-spinner" size={15} />Checking…</> : <><Send size={15} />Check delivery contract</>}</button></div>
    </form>
  </section>;
}
