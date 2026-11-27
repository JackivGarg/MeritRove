import { useEffect, useMemo, useState } from "react";
import { ArrowRight, BarChart3, Check, ChevronDown, CircleDot, Compass, FileText, Lightbulb, Map, RefreshCw, Route, Target, TrendingUp } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { navigate } from "../router";
import { WeeklyLearningPanel } from "../features/career/WeeklyLearningPanel";
import type { AppRouteId, CandidateProfile, CareerDirectionPlan, CareerEvidenceInput, CareerEvidenceType, CareerGoalMode, CareerMilestoneStatus, CareerPlanInput } from "../types";

interface PlannerProps {
  profile: CandidateProfile | null;
}

type EvidenceDraft = CareerEvidenceInput & { id: number };

const roles = [
  { value: "", label: "Choose a supported role" },
  { value: "Junior Backend Developer", label: "Junior Backend Developer" },
  { value: "Junior Data Analyst", label: "Junior Data Analyst" },
  { value: "Applied AI / ML Engineer", label: "Applied AI / ML Engineer" }
];

function supportedRoleChoice(value: string) {
  const normalized = value.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  if (["junior backend developer", "backend", "backend developer", "backend engineer"].includes(normalized)) return "Junior Backend Developer";
  if (["junior data analyst", "data analyst", "data analytics"].includes(normalized)) return "Junior Data Analyst";
  if (["applied ai ml engineer", "entry applied ai ml engineer", "ml engineer", "machine learning engineer", "ai engineer", "applied ai engineer"].includes(normalized)) return "Applied AI / ML Engineer";
  return value;
}

const milestoneTasks: Record<string, string> = {
  "api-foundation": "backend-api-sprint",
  "data-model": "backend-workflow-clone",
  "reliability": "backend-reliability-sprint",
  "data-question": "data-decision-brief",
  "sql-analysis": "data-decision-brief",
  "insight-story": "data-dashboard-clone",
  "problem-baseline": "ml-evaluation-demo",
  "reproducible-model": "ml-evaluation-demo",
  "deploy-model": "ml-inference-api",
};

const firstSteps: Record<string, string> = {
  "api-foundation": "Pick one campus workflow, such as booking a lab slot. Write down what one API request should take in and return.",
  "data-model": "List the data your feature needs to remember. Start with one table and write one query you would actually use.",
  "reliability": "Pick one input that should fail. Write a test for the expected error before changing the code.",
  "project-story": "Write three sentences: the problem, what you built, and one decision you can explain.",
  "project-defense": "Pick one design decision and explain aloud what you traded off and why.",
  "data-question": "Pick one decision someone on campus needs to make. Write one question and one metric that would help.",
  "sql-analysis": "Load a small sample of your dataset and check for missing values or duplicate rows.",
  "insight-story": "Sketch one chart that answers your question. Write its takeaway as the title.",
  "case-study": "Link the dataset and query, then write one finding and one caveat.",
  "analysis-defense": "Explain one assumption in your analysis and what would change if it were wrong.",
  "problem-baseline": "Write what the model should predict and choose one simple method to compare it against.",
  "reproducible-model": "Reserve a test set and record one baseline result before tuning anything.",
  "deploy-model": "Write down what one prediction request should take in and what the response should contain.",
  "ml-evidence": "Put your metric, baseline, and one failure example side by side in your project notes.",
  "ml-defense": "Choose one failed prediction and explain what it taught you about your model.",
};

function openMilestoneTask(milestone: CareerDirectionPlan["milestones"][number]) {
  navigate("missions", { task: milestoneTasks[milestone.key] });
}

const evidenceTypes: Array<{ value: CareerEvidenceType; label: string }> = [
  { value: "project", label: "Project" },
  { value: "course", label: "Course" },
  { value: "certificate", label: "Certificate" },
  { value: "experience", label: "Experience" },
  { value: "assessment", label: "Assessment" },
  { value: "other", label: "Other" }
];

const feasibilityLabels: Record<CareerDirectionPlan["preparation"]["preparation_band"], string> = {
  fits_with_buffer: "Fits with buffer",
  fits_with_adjustments: "Fits with adjustments",
  stretch: "Stretch path",
  does_not_fit: "Needs a change"
};

function asDateInput(value?: string) {
  if (value) return value.slice(0, 10);
  const nextYear = new Date();
  nextYear.setMonth(nextYear.getMonth() + 10);
  return nextYear.toISOString().slice(0, 10);
}

function formatPlanDate(value: string) {
  return new Date(`${value}T12:00:00`).toLocaleDateString(undefined, { month: "short", year: "numeric" });
}

function formatMoney(value?: number) {
  if (value === undefined) return "";
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value);
}

function modeCopy(mode: CareerGoalMode) {
  if (mode === "income_first") return "Choose a supported role and enter your income goal. Pay comparison remains unavailable until comparable data is reviewed.";
  if (mode === "explore") return "Choose one supported role to sample first. Cross-role exploration is still being built.";
  return "Name the role you want and build the evidence that makes your path credible.";
}

export function CareerDirectionPlanner({ profile }: PlannerProps) {
  const { token } = useAuth();
  const [plan, setPlan] = useState<CareerDirectionPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [savingProgress, setSavingProgress] = useState(false);
  const [mode, setMode] = useState<CareerGoalMode>("role_first");
  const [targetRole, setTargetRole] = useState("");
  const [targetDate, setTargetDate] = useState(asDateInput());
  const [location, setLocation] = useState("");
  const [workPreference, setWorkPreference] = useState<CareerPlanInput["work_preference"]>("any");
  const [employmentType, setEmploymentType] = useState<CareerPlanInput["employment_type"]>("either");
  const [hiringChannel, setHiringChannel] = useState<CareerPlanInput["hiring_channel"]>("unsure");
  const [weeklyHours, setWeeklyHours] = useState(8);
  const [salary, setSalary] = useState("");
  const [salaryFrequency, setSalaryFrequency] = useState<"monthly" | "annual">("annual");
  const [salaryBasis, setSalaryBasis] = useState<"ctc" | "gross" | "take_home" | "stipend">("ctc");
  const [interests, setInterests] = useState("");
  const [constraints, setConstraints] = useState("");
  const [evidence, setEvidence] = useState<EvidenceDraft[]>([]);
  const [activeMilestone, setActiveMilestone] = useState<number | null>(null);

  useEffect(() => {
    if (!token) return;
    let active = true;
    api.careerPlan(token, (fresh) => {
      if (active) setPlan(fresh.plan);
    }).then((response) => {
      if (active) setPlan(response.plan);
    }).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : "Could not load your Career Direction Planner.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!targetRole && profile?.target_roles[0]) setTargetRole(supportedRoleChoice(profile.target_roles[0]));
  }, [profile, targetRole]);

  const selectedMilestone = useMemo(
    () => plan?.milestones.find((item) => item.id === activeMilestone) || plan?.milestones.find((item) => item.status !== "completed") || plan?.milestones[0] || null,
    [activeMilestone, plan]
  );
  const selectedRoleIsSupported = roles.some((role) => role.value !== "" && role.value === targetRole);

  function addEvidence() {
    setEvidence((items) => [...items, { id: Date.now(), evidence_type: "project", title: "", details: "", link_url: "" }]);
  }

  function updateEvidence(id: number, change: Partial<EvidenceDraft>) {
    setEvidence((items) => items.map((item) => item.id === id ? { ...item, ...change } : item));
  }

  function startEditing(roleLabel?: string) {
    if (!plan) return;
    const saved = (plan as CareerDirectionPlan & { input?: CareerPlanInput }).input;
    setMode(roleLabel ? "role_first" : saved?.goal_mode || plan.goal.mode);
    setTargetRole(supportedRoleChoice(roleLabel || saved?.target_role || plan.goal.selected_role_label));
    const previousTarget = saved?.target_date || plan.goal.target_date;
    setTargetDate(previousTarget >= new Date().toISOString().slice(0, 10) ? previousTarget : asDateInput());
    setLocation(saved?.location || (plan.goal.location === "Location not selected" ? "" : plan.goal.location));
    setWorkPreference(saved?.work_preference || plan.goal.work_preference as CareerPlanInput["work_preference"]);
    setEmploymentType(saved?.employment_type || plan.goal.employment_type as CareerPlanInput["employment_type"] || "either");
    setHiringChannel(saved?.hiring_channel || plan.goal.hiring_channel as CareerPlanInput["hiring_channel"] || "unsure");
    setWeeklyHours(saved?.weekly_hours || plan.preparation.declared_hours_per_week);
    setSalary(saved?.desired_salary_amount?.toString() || plan.salary.amount?.toString() || "");
    setSalaryFrequency(saved?.salary_frequency || plan.salary.frequency as "monthly" | "annual" || "annual");
    setSalaryBasis(saved?.salary_basis || plan.salary.basis as "ctc" | "gross" | "take_home" | "stipend" || "ctc");
    setInterests(saved?.interests?.join(", ") || "");
    setConstraints(saved?.constraints || "");
    setEvidence((saved?.evidence || []).map((item, index) => ({ ...item, id: index + 1 })));
    setEditing(true);
    window.setTimeout(() => document.getElementById("career-direction-form")?.scrollIntoView({ behavior: "smooth", block: "start" }), 0);
  }

  async function submitPlan(event: React.FormEvent) {
    event.preventDefault();
    if (!token) return;
    setError("");
    const parsedSalary = salary.trim() ? Number(salary.replace(/[,$\s]/g, "")) : undefined;
    const completeEvidence = evidence
      .filter((item) => item.title.trim())
      .map(({ id, ...item }) => ({ ...item, title: item.title.trim(), details: item.details?.trim() || undefined, link_url: item.link_url?.trim() || undefined }));
    const payload: CareerPlanInput = {
      goal_mode: mode,
      target_role: targetRole,
      target_date: targetDate,
      location,
      work_preference: workPreference,
      employment_type: employmentType,
      hiring_channel: hiringChannel,
      weekly_hours: weeklyHours,
      desired_salary_amount: Number.isFinite(parsedSalary) ? parsedSalary : undefined,
      salary_frequency: Number.isFinite(parsedSalary) ? salaryFrequency : undefined,
      salary_basis: Number.isFinite(parsedSalary) ? salaryBasis : undefined,
      interests: interests.split(",").map((item) => item.trim()).filter(Boolean),
      constraints,
      evidence: completeEvidence
    };
    setSubmitting(true);
    try {
      const response = await api.analyzeCareerPlan(token, payload);
      setPlan(response.plan);
      setEditing(false);
      setActiveMilestone(response.plan?.milestones[0]?.id || null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create your roadmap.");
    } finally {
      setSubmitting(false);
    }
  }

  async function updateProgress(status: CareerMilestoneStatus, milestoneId = selectedMilestone?.id) {
    if (!token || !plan || milestoneId == null || savingProgress) return;
    setSavingProgress(true);
    setError("");
    try {
      const response = await api.updateCareerMilestone(token, plan.id, milestoneId, status);
      setPlan(response.plan);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save milestone progress.");
    } finally {
      setSavingProgress(false);
    }
  }

  if (loading) {
    return <section className="career-planner-loading panel"><span className="inline-spinner" />Building your direction workspace…</section>;
  }

  if (!plan || editing) {
    return <section className="career-planner-intake panel" id="career-direction-form">
      <div className="planner-intake-header">
        <div><p className="eyebrow">Career direction</p><h2>Plan what to build next</h2><p>Choose a role, tell us what you can already do, and set your weekly time budget.</p></div>
        <Compass size={34} />
      </div>
      <form onSubmit={submitPlan} className="planner-form">
        <div className="planner-form-grid">
          <label>Target role<select value={targetRole} onChange={(event) => setTargetRole(event.target.value)} required>{targetRole && !selectedRoleIsSupported && <option value={targetRole}>{targetRole} — choose a supported role</option>}{roles.map((role) => <option key={role.value} value={role.value}>{role.label}</option>)}</select></label>
          <label>Hours available per week<input type="number" min="1" max="60" value={weeklyHours} onChange={(event) => setWeeklyHours(Number(event.target.value) || 1)} required /></label>
          <label className="planner-wide">What can you already do?<small>List skills or tools separated by commas.</small><input value={interests} onChange={(event) => setInterests(event.target.value)} placeholder="e.g. Python, SQL, basic API testing" maxLength={400} /></label>
        </div>
        <details open={mode !== "role_first" || undefined}>
          <summary>More planning options</summary>
        <div className="planner-mode-picker" role="group" aria-label="Choose the way to start your career plan">
          {(["role_first", "income_first", "explore"] as CareerGoalMode[]).map((item) => <button type="button" key={item} className={mode === item ? "selected" : ""} onClick={() => setMode(item)}>
            {item === "role_first" ? <Target size={18} /> : item === "income_first" ? <TrendingUp size={18} /> : <Route size={18} />}
            <strong>{item === "role_first" ? "I know my role" : item === "income_first" ? "I know my income goal" : "Help me explore"}</strong>
            <span>{modeCopy(item)}</span>
          </button>)}
        </div>
        <div className="planner-form-grid">
          <label>Target date<input type="date" min={new Date().toISOString().slice(0, 10)} value={targetDate} onChange={(event) => setTargetDate(event.target.value)} required /></label>
          <label>Location or city<input value={location} onChange={(event) => setLocation(event.target.value)} placeholder="e.g. Bengaluru, remote, open to relocate" maxLength={140} /></label>
          <label>Work preference<select value={workPreference} onChange={(event) => setWorkPreference(event.target.value as CareerPlanInput["work_preference"])}><option value="any">Any arrangement</option><option value="remote">Remote</option><option value="hybrid">Hybrid</option><option value="on_site">On site</option></select></label>
          <label>Opportunity type<select value={employmentType} onChange={(event) => setEmploymentType(event.target.value as CareerPlanInput["employment_type"])}><option value="either">Internship or full-time</option><option value="internship">Internship</option><option value="full_time">Full-time</option></select></label>
          <label>Hiring route<select value={hiringChannel} onChange={(event) => setHiringChannel(event.target.value as CareerPlanInput["hiring_channel"])}><option value="unsure">Help me decide later</option><option value="campus">Campus drive</option><option value="national_programme">National fresher programme</option><option value="off_campus">Direct off-campus application</option></select></label>
          <label>Desired salary or stipend <small>Optional</small><input inputMode="decimal" value={salary} onChange={(event) => setSalary(event.target.value)} placeholder="e.g. 40000 or 600000" /></label>
          {salary.trim() && <><label>Salary period<select value={salaryFrequency} onChange={(event) => setSalaryFrequency(event.target.value as "monthly" | "annual")}><option value="monthly">Monthly</option><option value="annual">Annual</option></select></label><label>Salary basis<select value={salaryBasis} onChange={(event) => setSalaryBasis(event.target.value as "ctc" | "gross" | "take_home" | "stipend")}><option value="ctc">Total CTC</option><option value="gross">Gross pay</option><option value="take_home">Take-home pay</option><option value="stipend">Internship stipend</option></select></label></>}
          <label className="planner-wide">Constraints or context <small>Optional</small><textarea value={constraints} onChange={(event) => setConstraints(event.target.value)} placeholder="Exam period, budget, device limits, need for a paid internship, relocation limits…" rows={3} maxLength={1200} /></label>
        </div>
        <div className="planner-evidence-form">
          <div><p className="eyebrow">Evidence you want considered</p><h3>Courses, projects, certificates and work</h3><p>Describe what you did and add a link when you have one. These are recorded as your supplied evidence until they are assessed.</p></div>
          {evidence.map((item) => <div className="planner-evidence-row" key={item.id}>
            <select aria-label="Evidence type" value={item.evidence_type} onChange={(event) => updateEvidence(item.id, { evidence_type: event.target.value as CareerEvidenceType })}>{evidenceTypes.map((type) => <option key={type.value} value={type.value}>{type.label}</option>)}</select>
            <input aria-label="Evidence title" value={item.title} onChange={(event) => updateEvidence(item.id, { title: event.target.value })} placeholder="What did you complete or build?" maxLength={180} />
            <input aria-label="Evidence details" value={item.details} onChange={(event) => updateEvidence(item.id, { details: event.target.value })} placeholder="Your role, tools, result or learning" maxLength={1800} />
            <input aria-label="Evidence link" value={item.link_url} onChange={(event) => updateEvidence(item.id, { link_url: event.target.value })} placeholder="Optional public link" type="url" />
            <button type="button" className="link-button" onClick={() => setEvidence((items) => items.filter((entry) => entry.id !== item.id))}>Remove</button>
          </div>)}
          <button type="button" className="ghost-button planner-add-evidence" onClick={addEvidence}><FileText size={16} />Add evidence</button>
        </div>
        </details>
        {error && <p role="alert" className="form-error">{error}</p>}
        <div className="planner-form-actions"><span>Your check-ins are saved to your roadmap.</span><button className="dark-button" disabled={submitting || !selectedRoleIsSupported}>{submitting ? "Building your roadmap…" : "Build my roadmap"}<ArrowRight size={17} /></button></div>
      </form>
    </section>;
  }

  const next = plan.milestones.find((item) => item.status !== "completed") || plan.milestones[0];
  const active = selectedMilestone || next;
  const upcoming = plan.milestones.find((item) => item.status !== "completed");
  const completedCount = plan.milestones.filter((item) => item.status === "completed").length;
  const weeks = [...new Set(plan.milestones.map((item) => item.planned_week))].sort((a, b) => a - b);
  return <section className="career-direction-workspace">
    <div className="planner-summary panel">
      <div className="planner-summary-main"><p className="eyebrow">Your Career Direction Plan</p><h2>{plan.goal.selected_role_label}</h2><p>{plan.role_reality.summary}</p><div className="planner-meta"><span><Target size={14} />Target {formatPlanDate(plan.goal.target_date)}</span><span><Map size={14} />{plan.goal.location}</span><span><BarChart3 size={14} />{plan.preparation.declared_hours_per_week} hrs/week</span>{plan.goal.employment_type && <span>{plan.goal.employment_type.replace("_", " ")}</span>}{plan.goal.hiring_channel && plan.goal.hiring_channel !== "unsure" && <span>{plan.goal.hiring_channel.replace("_", " ")}</span>}</div></div>
      <div className={`planner-feasibility ${plan.preparation.preparation_band}`}><small>Preparation feasibility</small><strong>{feasibilityLabels[plan.preparation.preparation_band]}</strong><span>{plan.confidence.level} confidence</span></div>
      <button className="ghost-button planner-rework" onClick={() => startEditing()}><RefreshCw size={16} />Change role or assumptions</button>
    </div>

    <section className="planner-next-action panel" aria-labelledby="roadmap-focus">
      <div><p className="eyebrow">Start here {upcoming && `· Week ${upcoming.planned_week}`}</p>
        <h3 id="roadmap-focus">{upcoming?.title || "You’ve finished this roadmap"}</h3>
        {upcoming && <><p>{firstSteps[upcoming.key] || upcoming.description}</p><p><strong>Done when:</strong> {upcoming.completion_condition}</p></>}
      </div>
      {upcoming && milestoneTasks[upcoming.key] && <button className="dark-button" onClick={() => openMilestoneTask(upcoming)}>Open related task <ArrowRight size={16} /></button>}
      {!upcoming && <button className="dark-button" onClick={() => navigate("missions")}>Find your next project <ArrowRight size={16} /></button>}
    </section>

    <section className="planner-roadmap panel" aria-labelledby="weekly-check-in">
      <div className="planner-section-heading"><div><p className="eyebrow">Weekly check-in</p><h3 id="weekly-check-in">Your weekly plan</h3></div><strong>{completedCount} of {plan.milestones.length} milestones done</strong></div>
      <ol className="campus-week-list">
        {weeks.map((week) => <li key={week}><strong>Week {week}</strong>
          {plan.milestones.filter((item) => item.planned_week === week).map((item) => <div key={item.id} className={item.id === upcoming?.id ? "campus-current-milestone" : undefined}>
            <div><strong>{item.title}</strong><p>{item.completion_condition}</p></div>
            <div className="campus-milestone-controls">
              <small>{item.effort_hours}h estimated</small>
              {item.status === "completed" ? <span><Check size={15} />Done</span> : <button className="ghost-button" disabled={savingProgress} onClick={() => void updateProgress("completed", item.id)}>Mark done <span className="sr-only">{item.title}</span></button>}
            </div>
          </div>)}
        </li>)}
      </ol>
      <p className="muted">Check-ins are self-reported and saved to your roadmap.</p>
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>

    <details className="campus-planner-details">
      <summary>Full roadmap and planning details</summary>
    {token && <WeeklyLearningPanel token={token} careerPlanId={plan.id} roleKey={plan.goal.selected_role_key} roleLabel={plan.goal.selected_role_label} />}

    <section className="panel planner-pathways">
      <div className="planner-section-heading"><div><p className="eyebrow">Hiring pathways</p><h3>Verified routes relevant to this goal</h3></div></div>
      {plan.pathways?.length ? <div className="planner-pathway-list">{plan.pathways.map((pathway) => <article key={pathway.id}>
        <strong>{pathway.employer} · {pathway.name}</strong>
        <p>{pathway.channel.replaceAll("_", " ")} · {pathway.edition} · eligibility needs your confirmation</p>
        <p>{pathway.eligibility_text}</p>
        {pathway.closes_at && <small>Application closes {new Date(pathway.closes_at).toLocaleDateString()} — verify on the employer site.</small>}
        <p><a href={pathway.application_url || pathway.source_url} target="_blank" rel="noopener noreferrer">Check the official source</a> · Last checked {pathway.verified_at ? new Date(pathway.verified_at).toLocaleDateString() : "unknown"}</p>
      </article>)}</div> : <p className="muted">No currently verified route is available for this goal and hiring channel. This is a data gap, not evidence that no jobs exist.{plan.goal.hiring_channel === "campus" ? " Campus drives require an authorized university calendar and verified campus association." : ""}</p>}
    </section>

    <div className="planner-decision-grid">
      <section className="planner-next-action panel"><div><p className="eyebrow">{plan.next_action ? "Next useful action" : "Roadmap complete"}</p><h3>{plan.next_action ? next.title : "Review your evidence and choose the next goal"}</h3><p>{plan.next_action ? next.description : "You have marked every milestone finished. Open the relevant Career tools to strengthen proof, then revisit your target."}</p>{plan.next_action && <div className="planner-action-meta"><span>Week {next.planned_week}</span><span>{next.effort_hours} estimated focused hours</span></div>}</div>{plan.next_action && <button className="dark-button" onClick={() => next.action_route && navigate(next.action_route as AppRouteId)}>Start this action <ArrowRight size={16} /></button>}</section>
      <section className="planner-capacity panel"><p className="eyebrow">Your capacity</p><strong>{plan.preparation.planned_effort_hours}<small> / {plan.preparation.effective_capacity_hours} planned hours</small></strong><p>{plan.preparation.summary}</p><div className="planner-capacity-bar" aria-label={`${plan.preparation.planned_effort_hours} planned hours out of ${plan.preparation.effective_capacity_hours} available hours`}><i style={{ width: `${Math.min(100, (plan.preparation.planned_effort_hours / Math.max(1, plan.preparation.effective_capacity_hours)) * 100)}%` }} /></div><small>Includes a {plan.preparation.planning_buffer_percent}% planning buffer.</small></section>
      <section className="planner-salary panel"><p className="eyebrow">Salary reality</p>{plan.salary.entered ? <><strong>₹{formatMoney(plan.salary.amount)} <small>{plan.salary.frequency} · {plan.salary.basis?.replace("_", " ")}</small></strong><p>{plan.salary.message}</p></> : <><strong>Add a salary goal</strong><p>We will keep salary feasibility separate from preparation feasibility.</p></>}<span className="planner-market-state">{plan.market.title}</span></section>
    </div>

    <section className="planner-roadmap panel">
      <div className="planner-section-heading"><div><p className="eyebrow">Visual roadmap</p><h3>Build evidence in the right order.</h3><p>Each point is an observable deliverable. The line shows dependency order, not an employment guarantee.</p></div><span>{plan.preparation.weeks_remaining} weeks to target</span></div>
      <div className="planner-timeline" aria-label="Career roadmap milestones">
        <svg className="planner-timeline-line" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true"><line x1="4" y1="4" x2="96" y2="4" /></svg>
        <ol>{plan.milestones.map((milestone) => <li key={milestone.id} className={`${milestone.status} ${active?.id === milestone.id ? "active" : ""}`}><button onClick={() => setActiveMilestone(milestone.id)} aria-pressed={active?.id === milestone.id}><span className="planner-node">{milestone.status === "completed" ? <Check size={15} /> : <CircleDot size={15} />}</span><small>{milestone.phase}</small><strong>{milestone.title}</strong><em>Week {milestone.planned_week}</em></button></li>)}</ol>
      </div>
      {active && <div className="planner-milestone-detail"><div><p className="eyebrow">{active.phase} · Week {active.planned_week}</p><h4>{active.title}</h4><p>{active.description}</p><p className="planner-completion"><Check size={15} />Done when: {active.completion_condition}</p></div><div className="planner-detail-actions"><span>{active.effort_hours} estimated hours</span>{active.status !== "completed" && <button className="dark-button" disabled={savingProgress} onClick={() => updateProgress("completed")}>Mark finished (self-reported)</button>}{active.status === "not_started" && <button className="ghost-button" disabled={savingProgress} onClick={() => updateProgress("in_progress")}>Start working</button>}</div></div>}
    </section>

    <div className="planner-insight-grid">
      <section className="planner-evidence-map panel"><div className="planner-section-heading"><div><p className="eyebrow">Evidence map</p><h3>What the plan can actually see.</h3></div><span>{plan.evidence_summary.demonstrated} demonstrated · {plan.evidence_summary.indicated} indicated</span></div><div className="planner-criteria-table" role="table" aria-label="Role evidence map"><div role="row" className="planner-criteria-head"><span role="columnheader">Role requirement</span><span role="columnheader">State</span><span role="columnheader">Why</span></div>{plan.criteria.map((criterion) => <div key={criterion.key} role="row"><strong role="cell">{criterion.label}<small>{criterion.importance}</small></strong><span role="cell" className={`criterion-state ${criterion.state}`}>{criterion.state.replace("_", " ")}</span><p role="cell">{criterion.reason}</p></div>)}</div>{Boolean(plan.observed_evidence?.length) && <details><summary>Connected Career activity ({plan.observed_evidence?.length})</summary><ul>{plan.observed_evidence?.map((signal) => <li key={signal.id}><strong>{signal.label}</strong> — {signal.detail}</li>)}</ul></details>}</section>
      <section className="planner-reality-check panel"><p className="eyebrow">Reality check</p><h3>{plan.market.title}</h3><p>{plan.market.message}</p>{Boolean(plan.market.claims?.length) && <details><summary>See the reviewed market evidence <ChevronDown size={15} /></summary><ul>{plan.market.claims?.map((claim) => <li key={claim.id}>{claim.type === "skill_share" ? <><strong>{claim.skill_key?.replaceAll("_", " ")}</strong>: {claim.payload.numerator} of {claim.payload.denominator} comparable postings with descriptions mention it.</> : <>Pay disclosed in {claim.payload.numerator} of {claim.payload.denominator} comparable postings ({claim.payload.basis}, {claim.payload.period}).</>} <small>{claim.employer_count} employers · through {claim.period_end} · {claim.payload.limitation}</small></li>)}</ul></details>}<div className="planner-confidence"><Lightbulb size={17} /><span>{plan.confidence.reason}</span></div><details><summary>Plan assumptions <ChevronDown size={15} /></summary><ul>{plan.assumptions.map((item) => <li key={item}>{item}</li>)}</ul></details></section>
    </div>

    {plan.alternatives.length > 0 && <section className="planner-alternatives panel"><div><p className="eyebrow">Alternative supported paths</p><h3>Keep options visible without losing focus.</h3></div><div>{plan.alternatives.map((alternative) => <article key={alternative.role_key}><strong>{alternative.label}</strong><p>{alternative.reason}</p><button className="link-button" onClick={() => startEditing(alternative.label)}>Try this path <ArrowRight size={14} /></button></article>)}</div></section>}
    </details>
  </section>;
}
