import { useState } from "react";
import "@fontsource-variable/manrope";
import "@fontsource-variable/space-grotesk";

import { CampusHeader, useCampusPage } from "./CampusShell";
import { HomePanel, ReadinessPanel } from "./CampusOverview";
import { CommunityPanel } from "./CommunityPanel";
import { GoalDraftForm } from "./GoalDraftForm";
import { LandingPage } from "./LandingPage";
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
  const page = useCampusPage();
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
      <a className="skip-link" href="#main-content" onClick={(event) => {
        event.preventDefault();
        document.getElementById("main-content")?.focus();
      }}>Skip to content</a>
      <CampusHeader page={page} />
      <main className={page === "landing" ? undefined : "wrap"} id="main-content" tabIndex={-1}>
        {page === "landing" ? <LandingPage /> : <div className="sections">
          {page === "home" && <HomePanel goal={savedRoleId} completedProjects={submissions.length} />}
          {page === "community" && <><div className="page-heading"><h1>Community</h1></div><CommunityPanel /></>}
          {page === "readiness" && <><div className="page-heading"><h1>Readiness</h1></div><ReadinessPanel goal={savedRoleId} completedProjects={submissions.length} /></>}
          {page === "career" && <>
          <div className="page-heading">
            <h1>Career</h1>
            <p>Plan your next steps and show what you’ve built.</p>
            <div className="career-shortcuts" aria-label="Career tools">
              <a href="#goal">Career goal</a>
              <a href="#roadmap">Weekly roadmap</a>
              <a href="#career-card">Career Card</a>
            </div>
          </div>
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
          <CareerCard submissions={submissions} />
          </>}
          {page === "tasks" && <>
          <div className="page-heading"><h1>Tasks</h1><p>Build practical work for your target role.</p></div>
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
          </>}
          {page === "hiring" && <HiringPanel goal={savedRoleId} submissions={submissions} />}
        </div>}
      </main>
    </>
  );
}
