import { useEffect, useRef, useState, type FormEvent } from "react";

import { demoSubmission } from "../../data/demoProject";
import { tasks, type TaskId } from "../../data/tasks";
import { contributionLimit, emptySubmissionDraft, projectUrlLimit, type ProjectSubmission } from "./submission";
import { completeSubmission, loadSubmissionDraft, saveSubmissionDraft } from "./submissionStorage";
import { normalizeContribution, normalizeProjectUrl } from "./validateSubmission";

interface SubmissionFormProps {
  taskId: TaskId;
  completed: ProjectSubmission | undefined;
  onComplete: (submission: ProjectSubmission) => void;
}

export function SubmissionForm({ taskId, completed, onComplete }: SubmissionFormProps) {
  const [draft, setDraft] = useState(() => loadSubmissionDraft(taskId) ?? emptySubmissionDraft());
  const [linkError, setLinkError] = useState(false);
  const [contributionError, setContributionError] = useState(false);
  const [feedback, setFeedback] = useState("");
  const submittedInForm = useRef(false);
  const confirmation = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (completed && submittedInForm.current) confirmation.current?.focus();
  }, [completed]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const validLink = Boolean(normalizeProjectUrl(draft.projectUrl));
    const validContribution = Boolean(normalizeContribution(draft.contribution));
    setLinkError(!validLink);
    setContributionError(!validContribution);
    if (!validLink || !validContribution) {
      const field = event.currentTarget.querySelector<HTMLInputElement | HTMLTextAreaElement>(
        !validLink ? "#project-url" : "#contribution",
      );
      field?.focus();
      setFeedback("");
      return;
    }
    const submission = completeSubmission(taskId, draft);
    if (submission) {
      submittedInForm.current = true;
      onComplete(submission);
    }
    else setFeedback("This browser couldn’t save your submission. Copy your work or try again.");
  }

  if (completed) {
    return (
      <section className="panel" id="submission" aria-labelledby="submission-title">
        <h2 id="submission-title" ref={confirmation} tabIndex={-1}>Project submitted</h2>
        <p role="status">Your work for {tasks[taskId].title} is saved on this device.</p>
        <a href="#career-card">View your Career Card</a>
      </section>
    );
  }

  return (
    <section className="panel" id="submission" aria-labelledby="submission-title">
      <h2 id="submission-title">Submit your project</h2>
      <p>{tasks[taskId].title}</p>
      {taskId === "campus-events-api" && !draft.projectUrl && !draft.contribution && (
        <p><button className="secondary-button" type="button" onClick={() => {
          setDraft(demoSubmission);
          setLinkError(false);
          setContributionError(false);
          setFeedback("Sample fields filled. Submit to see how the Career Card works.");
        }}>Use sample project details</button></p>
      )}
      <form onSubmit={submit} noValidate>
        <label htmlFor="project-url">Project link</label>
        <input id="project-url" type="url" required maxLength={projectUrlLimit}
          aria-invalid={linkError} aria-describedby={linkError ? "project-url-error" : undefined}
          onBlur={() => setLinkError(Boolean(draft.projectUrl.trim()) && !normalizeProjectUrl(draft.projectUrl))}
          placeholder="https://github.com/you/project" value={draft.projectUrl}
          onChange={(event) => {
            setDraft({ ...draft, projectUrl: event.target.value });
            setLinkError(false);
            setFeedback("");
          }} />
        {linkError && <p className="goal-error" id="project-url-error" role="alert">Enter a valid HTTP or HTTPS link without login credentials.</p>}
        <div className="submission-field">
          <label htmlFor="contribution">What did you build?</label>
          <textarea id="contribution" value={draft.contribution} required
            aria-invalid={contributionError} aria-describedby={contributionError ? "contribution-error" : undefined}
            maxLength={contributionLimit} rows={4}
            placeholder="Describe your contribution and one decision you made."
            onChange={(event) => {
              setDraft({ ...draft, contribution: event.target.value });
              setContributionError(false);
              setFeedback("");
            }} />
          {contributionError && <p className="goal-error" id="contribution-error" role="alert">Add a short note about your contribution.</p>}
        </div>
        <div className="task-actions submission-buttons">
          <button type="submit">Submit project</button>
          <button className="secondary-button" type="button" onClick={() => setFeedback(saveSubmissionDraft(taskId, draft)
            ? "Draft saved on this device."
            : "This browser couldn’t save your draft.")}>Save draft</button>
        </div>
        {feedback && <p role="status">{feedback}</p>}
      </form>
    </section>
  );
}
