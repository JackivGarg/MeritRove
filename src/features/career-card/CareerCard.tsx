import { tasks } from "../../data/tasks";
import type { ProjectSubmission } from "../submission/submission";
import "./print.css";

export function CareerCard({ submissions }: { submissions: readonly ProjectSubmission[] }) {
  return (
    <section className="panel career-card" id="career-card" aria-labelledby="career-card-title">
      <header className="career-card-header">
        <p className="eyebrow">MERITrove</p>
        <h2 id="career-card-title">Career Card</h2>
        <p>A record of practical work completed during career preparation.</p>
      </header>
      {submissions.length > 0 && (
        <div className="task-actions print-action">
          <button type="button" onClick={() => window.print()}>Print / save as PDF</button>
          <p>Choose Save as PDF in your browser’s print dialog.</p>
        </div>
      )}
      {submissions.length === 0 ? (
        <p className="career-card-empty">Submit a project from <a href="#tasks">Practical tasks</a> to add your first entry.</p>
      ) : (
        <ol className="career-projects">
          {submissions.map((submission) => {
            const task = tasks[submission.taskId];
            return (
              <li key={submission.taskId}>
                <p className="eyebrow">{task.role}</p>
                <h3>{task.title}</h3>
                <p>Submitted <time dateTime={submission.submittedAt}>
                  {new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" }).format(new Date(submission.submittedAt))}
                </time></p>
                <h4>My contribution</h4>
                <p className="career-contribution">{submission.contribution}</p>
                <a className="project-evidence" href={submission.projectUrl} target="_blank" rel="noopener noreferrer">
                  View project <span className="project-host">· {new URL(submission.projectUrl).hostname}</span>
                </a>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
