import { useEffect, useState } from "react";
import { api } from "../../api/client";
import type { CareerLearningCatalog, CareerLearningCurrent } from "../../types";

interface Props { token: string; careerPlanId: number; roleKey: string; roleLabel: string }

export function WeeklyLearningPanel({ token, careerPlanId, roleKey, roleLabel }: Props) {
  const [catalog, setCatalog] = useState<CareerLearningCatalog | null>(null);
  const [current, setCurrent] = useState<CareerLearningCurrent | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [microtask, setMicrotask] = useState("");
  const [project, setProject] = useState("");
  const [artifactUrl, setArtifactUrl] = useState("");
  const [explanation, setExplanation] = useState("");
  const [verificationAnswer, setVerificationAnswer] = useState("");
  const [submissionKey, setSubmissionKey] = useState(() => crypto.randomUUID());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (roleKey !== "backend_developer") return;
    let active = true;
    api.careerLearningCurrent(token)
      .then(async (nextCurrent) => {
        if (!active) return;
        setCurrent(nextCurrent);
        if (nextCurrent.ready && nextCurrent.supported && !nextCurrent.diagnostic) {
          const nextCatalog = await api.careerLearningCatalog(token);
          if (active) setCatalog(nextCatalog);
        }
      })
      .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : "Weekly learning is unavailable."); });
    return () => { active = false; };
  }, [token, careerPlanId, roleKey]);

  async function change(action: () => Promise<CareerLearningCurrent>) {
    setBusy(true);
    setError("");
    try { setCurrent(await action()); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save your weekly work."); }
    finally { setBusy(false); }
  }

  if (roleKey !== "backend_developer") return <section className="panel career-learning"><p className="eyebrow">Guided weekly learning</p><h3>Weekly tasks are not available for {roleLabel} yet</h3><p>Your role roadmap below has milestones you can work through. The diagnostic, learning resources, practical weekly tasks, and reviewed submissions currently cover Junior Backend Developer only.</p></section>;
  if (!current && !error) return <section className="panel career-learning"><p>Loading your weekly learning plan…</p></section>;
  if (current?.ready === false) return <section className="panel career-learning"><h3>Weekly learning is being prepared</h3><p>{current.message}</p></section>;
  if (current?.supported === false) return <section className="panel career-learning"><h3>Weekly learning is not available for this role</h3><p>{current.message || "The guided weekly cycle currently supports Junior Backend Developer only. Your existing roadmap remains available."}</p></section>;

  const week = current?.weekly_plan;
  const task = week?.task;
  return <section className="panel career-learning" aria-label="Guided weekly learning">
    <p className="eyebrow">Guided weekly learning · pilot</p>
    <h3>Learn it, use it, show your work</h3>
    <p>This week is based on your diagnostic, task prerequisites, and available hours. It is guidance, not a hiring guarantee. The curriculum is pending domain-review sign-off.</p>
    {current?.learning_path && <details className="career-learning-competencies" open>
      <summary>{current.diagnostic ? "Your" : "Provisional"} backend learning path · {current.learning_path.remaining_pilot_hours} estimated hours remaining</summary>
      <p>{current.learning_path.estimated_pilot_weeks} estimated weeks at {current.learning_path.effective_weekly_hours} usable hours/week, with {current.learning_path.weeks_to_target} full weeks to your target. {current.learning_path.fits_pilot_subset ? "This pilot subset fits on paper." : "This pilot subset may need more time or a smaller scope."}</p>
      <p>{current.learning_path.limitation}</p>
      <ol>{current.learning_path.steps.map((step) => <li key={step.key}><strong>{step.label}</strong> · {step.level} · about {step.estimated_hours} hours{step.prerequisites.length > 0 && ` · after ${step.prerequisites.map((key) => current.learning_path!.steps.find((item) => item.key === key)?.label || key).join(", ")}`}{!step.unlocked && " · locked until prerequisites are demonstrated"}</li>)}</ol>
    </details>}
    {error && <p className="form-error" role="alert">{error}</p>}
    {current?.mentor_signal?.recommended && <p className="career-learning-note" role="status">You reported difficulty in {current.mentor_signal.recent_difficult_weeks} recent weeks. {current.mentor_signal.message} This is a support signal, not a judgement of your ability.</p>}

    {!current?.diagnostic && catalog && <form onSubmit={(event) => {
      event.preventDefault();
      if (Object.keys(answers).length !== catalog.diagnostic_questions.length) { setError("Answer every question to continue."); return; }
      void change(() => api.submitCareerDiagnostic(token, { answers, microtask_response: microtask, project_context: project }));
    }}>
      <h4>Start with a short diagnostic</h4>
      <p>Quiz answers are introductory evidence only. Your explanation will be reviewed; it does not automatically prove mastery.</p>
      {catalog.diagnostic_questions.map((question) => <fieldset key={question.id} className="career-learning-question">
        <legend>{question.prompt}</legend>
        {question.options.map((option) => <label key={option.id}><input type="radio" name={question.id} value={option.id} checked={answers[question.id] === option.id} onChange={() => setAnswers((previous) => ({ ...previous, [question.id]: option.id }))} required /> {option.label}</label>)}
      </fieldset>)}
      <label className="career-learning-field">Short practical explanation<textarea value={microtask} onChange={(event) => setMicrotask(event.target.value)} minLength={80} maxLength={2000} rows={4} required placeholder={catalog.microtask_prompt} /></label>
      <label className="career-learning-field">Your project, if you have one (optional)<textarea value={project} onChange={(event) => setProject(event.target.value)} maxLength={1000} rows={2} placeholder="Describe a project you can access; otherwise we will use a task-tracker scenario." /></label>
      <button className="dark-button" disabled={busy}>{busy ? "Saving…" : "Save diagnostic"}</button>
    </form>}

    {current?.diagnostic && !week && <div className="career-learning-step"><p>Your diagnostic is saved. It does not count as demonstrated skill.</p><button className="dark-button" disabled={busy} onClick={() => void change(() => api.createCareerWeek(token))}>{busy ? "Planning…" : "Show my next week"}</button></div>}

    {week && task && <div className="career-learning-step">
      <p className="eyebrow">Week of {week.week_start} · {task.estimated_hours} focused hours · {week.status.replaceAll("_", " ")}</p>
      <h4>{task.title}</h4>
      <p><strong>Why this comes next:</strong> {week.reason}</p>
      {current.weekly_needs_refresh && <p className="career-learning-note">Your goal or available hours changed. Refresh this unsubmitted week to fit the new plan. <button className="ghost-button" disabled={busy} onClick={() => void change(() => api.createCareerWeek(token))}>Update this week</button></p>}
      <p><strong>Learn:</strong> {task.objective}</p>
      <ul>{task.resources.map((resource) => <li key={resource.id}><a href={resource.url} target="_blank" rel="noopener noreferrer">{resource.title}</a> · {resource.provider} · about {resource.minutes} minutes</li>)}</ul>
      <p><strong>Apply:</strong> {task.instructions}</p>
      <p>{task.context_note}</p>
      <p><strong>Proof contract:</strong></p><ul>{task.checks.map((check) => <li key={check}>{check}</li>)}</ul>
      {task.is_fallback && <p className="career-learning-note">This is a reduced task. A verified submission records practice; it does not establish full competency mastery.</p>}
      <details><summary>If you are stuck or finish early</summary><p>Smaller step: {task.fallback}</p><p>Extension: {task.extension}</p></details>
      {week.status === "active" && <div className="career-learning-feedback"><span>Is this task working for you?</span>{(["too_hard", "irrelevant", "resource_unavailable", "blocked"] as const).map((flag) => <button type="button" className="ghost-button" key={flag} disabled={busy} onClick={() => void change(() => api.careerWeekFeedback(token, week.id, { expected_plan_version: week.version, flag, note: "Student reported this from the weekly task." }))}>{flag.replaceAll("_", " ")}</button>)}</div>}
      {(week.status === "active" || week.status === "needs_revision") && <form onSubmit={(event) => {
        event.preventDefault();
        void change(async () => {
          const next = await api.submitCareerWeek(token, week.id, { idempotency_key: submissionKey, expected_plan_version: week.version, artifact_url: artifactUrl, explanation, verification_answer: verificationAnswer });
          setSubmissionKey(crypto.randomUUID()); setArtifactUrl(""); setExplanation(""); setVerificationAnswer("");
          return next;
        });
      }}>
        <h4>{week.status === "needs_revision" ? "Submit your revision" : "Submit your work"}</h4>
        <p>Share a public, reviewable artifact. A human reviewer checks the work and your explanation. We do not execute linked code in this app.</p>
        <label className="career-learning-field">Artifact URL<input type="url" value={artifactUrl} onChange={(event) => setArtifactUrl(event.target.value)} required placeholder="https://github.com/…" /></label>
        <label className="career-learning-field">What did you change and how did you check it?<textarea value={explanation} onChange={(event) => setExplanation(event.target.value)} minLength={80} maxLength={4000} rows={4} required /></label>
        <label className="career-learning-field">{task.verification_question}<textarea value={verificationAnswer} onChange={(event) => setVerificationAnswer(event.target.value)} minLength={40} maxLength={2000} rows={3} required /></label>
        <button className="dark-button" disabled={busy}>{busy ? "Submitting…" : "Send for review"}</button>
      </form>}
      {current.latest_submission && <div className="career-learning-note"><strong>Submission {current.latest_submission.status.replaceAll("_", " ")}</strong><p>{current.latest_submission.assessment?.feedback || "Your work is awaiting independent review. No competency is marked demonstrated yet."}</p></div>}
      {week.status === "verified" && <p>Next week, return here for the next eligible objective. A reduced task counts as practice, while a full verified task can support demonstrated skill.</p>}
    </div>}
    {current?.competencies && current.competencies.length > 0 && <details className="career-learning-competencies"><summary>Competency progress ({current.competencies.filter((item) => item.level === "demonstrated").length} demonstrated)</summary><ul>{current.competencies.map((item) => <li key={item.key}>{item.label}: {item.level}</li>)}</ul></details>}
  </section>;
}
