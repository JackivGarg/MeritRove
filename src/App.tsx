import { useState } from "react";

import { GoalDraftForm } from "./GoalDraftForm";
import { tasks, type TaskId } from "./data/tasks";
import "./styles.css";
import { CareerCard } from "./features/career-card/CareerCard";
import { HiringPanel } from "./features/hiring/HiringPanel";
import { RoadmapPanel } from "./features/roadmap/RoadmapPanel";
import { matchTask } from "./features/tasks/matchTask";
import { SubmissionForm } from "./features/submission/SubmissionForm";
import { loadSubmissions } from "./features/submission/submissionStorage";
import { TaskBrief } from "./features/tasks/TaskBrief";
import { loadCareerGoal, loadStartedTask, saveStartedTask } from "./lib/storage";

export function App() {
  const [savedRoleId, setSavedRoleId] = useState(loadCareerGoal);
  const { taskId, isSample } = matchTask(savedRoleId);
  const [startedTaskId, setStartedTaskId] = useState(loadStartedTask);
  const [visibleTaskId, setVisibleTaskId] = useState<TaskId | null>(null);
  const [taskFeedback, setTaskFeedback] = useState("");
  const [submissions, setSubmissions] = useState(loadSubmissions);
  const shownTaskId = visibleTaskId === startedTaskId && startedTaskId ? startedTaskId : taskId;
  const isStarted = shownTaskId === startedTaskId;
  const showSample = isSample && !isStarted;
  const activeSubmission = submissions.find((submission) => submission.taskId === startedTaskId);
  const shownSubmission = submissions.find((submission) => submission.taskId === shownTaskId);

  function startTask() {
    if (!saveStartedTask(shownTaskId)) {
      setTaskFeedback("This browser couldn’t save your task.");
      return;
    }
    setStartedTaskId(shownTaskId);
    setTaskFeedback("Task saved on this device.");
  }
  return (
    <>
      <a className="skip-link" href="#overview">Skip to content</a>
      <header className="site-header">
        <div className="wrap header-inner">
          <a className="wordmark" href="#overview">MERIT<span>rove</span></a>
          <nav aria-label="Main navigation">
            <a href="#overview">Overview</a>
            <a href="#goal">Career goal</a>
            <a href="#roadmap">Roadmap</a>
            <a href="#tasks">Practical tasks</a>
            <a href="#career-card">Career Card</a>
            <a href="#hiring">Hiring</a>
          </nav>
        </div>
      </header>
      <main className="wrap" id="overview" tabIndex={-1}>
        <section className="hero" aria-labelledby="page-title">
          <p className="eyebrow">Career preparation for university students</p>
          <h1 id="page-title">Turn practice into work you can show.</h1>
          <p>Start with a role you’re interested in and see what practical preparation could look like.</p>
        </section>
        <div className="sections">
          <section className="panel" id="goal">
            <h2>Your career goal</h2>
            <p>Think of a tech role you’d like to explore.</p>
            <GoalDraftForm savedRoleId={savedRoleId} onGoalSaved={(roleId) => {
              setSavedRoleId(roleId);
              setVisibleTaskId(null);
              setTaskFeedback("");
            }} />
          </section>
          <RoadmapPanel roleId={savedRoleId} />
          <section className="panel" id="tasks">
            <h2>{showSample ? "Sample task" : shownSubmission ? "Completed task" : isStarted ? "Task in progress" : "Recommended task"}</h2>
            {showSample && <p><a href="#goal">Save a career goal</a> to get a recommendation.</p>}
            {startedTaskId && startedTaskId !== taskId && (
              <div className="task-actions">
                {isStarted ? (
                  <button type="button" onClick={() => { setVisibleTaskId(null); setTaskFeedback(""); }}>View recommendation</button>
                ) : (
                  <button type="button" onClick={() => { setVisibleTaskId(startedTaskId); setTaskFeedback(""); }}>
                    View active task: {tasks[startedTaskId].title}
                  </button>
                )}
              </div>
            )}
            <TaskBrief taskId={shownTaskId} />
            {shownSubmission && <p className="task-actions"><a href="#career-card">See the submitted project on your Career Card</a></p>}
            {isStarted && !shownSubmission && <p className="task-actions"><a href="#submission">Continue to project submission</a></p>}
            {!showSample && !isStarted && !shownSubmission && (
              <div className="task-actions">
                <button type="button" onClick={startTask}>{startedTaskId && !activeSubmission ? "Switch active task" : "Start task"}</button>
                {startedTaskId && !activeSubmission && <p>Saved drafts stay with their original task.</p>}
              </div>
            )}
            {taskFeedback && <p className="task-feedback" role="status">{taskFeedback}</p>}
          </section>
          {startedTaskId && (
            <SubmissionForm key={startedTaskId} taskId={startedTaskId} completed={activeSubmission}
              onComplete={(submission) => setSubmissions((previous) => [
                submission, ...previous.filter((item) => item.taskId !== submission.taskId),
              ])} />
          )}
          <CareerCard submissions={submissions} />
          <HiringPanel goal={savedRoleId} submissions={submissions} />
        </div>
      </main>
    </>
  );
}
