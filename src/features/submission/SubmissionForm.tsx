import { useState } from "react";

import { tasks, type TaskId } from "../../data/tasks";
import { contributionLimit, emptySubmissionDraft, projectUrlLimit } from "./submission";
import { normalizeProjectUrl } from "./validateSubmission";

export function SubmissionForm({ taskId }: { taskId: TaskId }) {
  const [draft, setDraft] = useState(emptySubmissionDraft);
  const [linkError, setLinkError] = useState(false);

  return (
    <section className="panel" id="submission" aria-labelledby="submission-title">
      <h2 id="submission-title">Submit your project</h2>
      <p>{tasks[taskId].title}</p>
      <form onSubmit={(event) => event.preventDefault()}>
        <label htmlFor="project-url">Project link</label>
        <input id="project-url" type="url" required maxLength={projectUrlLimit}
          aria-invalid={linkError} aria-describedby={linkError ? "project-url-error" : undefined}
          onBlur={() => setLinkError(Boolean(draft.projectUrl.trim()) && !normalizeProjectUrl(draft.projectUrl))}
          placeholder="https://github.com/you/project" value={draft.projectUrl}
          onChange={(event) => {
            setDraft({ ...draft, projectUrl: event.target.value });
            setLinkError(false);
          }} />
        {linkError && <p className="goal-error" id="project-url-error" role="alert">Enter a valid HTTP or HTTPS link without login credentials.</p>}
        <div className="submission-field">
          <label htmlFor="contribution">What did you build?</label>
          <textarea id="contribution" value={draft.contribution} required
            maxLength={contributionLimit} rows={4}
            placeholder="Describe your contribution and one decision you made."
            onChange={(event) => setDraft({ ...draft, contribution: event.target.value })} />
        </div>
      </form>
    </section>
  );
}
