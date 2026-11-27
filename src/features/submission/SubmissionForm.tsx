import { useState } from "react";

import { tasks, type TaskId } from "../../data/tasks";
import { emptySubmissionDraft, projectUrlLimit } from "./submission";

export function SubmissionForm({ taskId }: { taskId: TaskId }) {
  const [draft, setDraft] = useState(emptySubmissionDraft);

  return (
    <section className="panel" id="submission" aria-labelledby="submission-title">
      <h2 id="submission-title">Submit your project</h2>
      <p>{tasks[taskId].title}</p>
      <form onSubmit={(event) => event.preventDefault()}>
        <label htmlFor="project-url">Project link</label>
        <input id="project-url" type="url" required maxLength={projectUrlLimit}
          placeholder="https://github.com/you/project" value={draft.projectUrl}
          onChange={(event) => setDraft({ ...draft, projectUrl: event.target.value })} />
      </form>
    </section>
  );
}
