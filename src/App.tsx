import { useState } from "react";

import { GoalDraftForm } from "./GoalDraftForm";
import { tasks } from "./data/tasks";
import { matchTask } from "./features/tasks/matchTask";
import { loadCareerGoal } from "./lib/storage";
import "./styles.css";

export function App() {
  const [savedRoleId, setSavedRoleId] = useState(loadCareerGoal);
  const { taskId, isSample } = matchTask(savedRoleId);
  const task = tasks[taskId];
  return (
    <>
      <header className="site-header">
        <div className="wrap header-inner">
          <a className="wordmark" href="#overview">MERIT<span>rove</span></a>
          <nav aria-label="Main navigation">
            <a href="#overview">Overview</a>
            <a href="#goal">Career goal</a>
            <a href="#tasks">Practical tasks</a>
          </nav>
        </div>
      </header>
      <main className="wrap" id="overview">
        <section className="hero" aria-labelledby="page-title">
          <p className="eyebrow">Career preparation for university students</p>
          <h1 id="page-title">Turn practice into work you can show.</h1>
          <p>Start with a role you’re interested in and see what practical preparation could look like.</p>
        </section>
        <div className="sections">
          <section className="panel" id="goal">
            <h2>Your career goal</h2>
            <p>Think of a tech role you’d like to explore.</p>
            <GoalDraftForm savedRoleId={savedRoleId} onGoalSaved={setSavedRoleId} />
          </section>
          <section className="panel" id="tasks">
            <h2>{isSample ? "Sample task" : "Recommended task"}</h2>
            {isSample && <p><a href="#goal">Save a career goal</a> to get a recommendation.</p>}
            <p className="eyebrow">{task.role}</p>
            <h3>{task.title}</h3>
            <p>{task.brief}</p>
            <ul>
              {task.deliverables.map((item) => <li key={item}>{item}</li>)}
            </ul>
          </section>
        </div>
      </main>
    </>
  );
}
