import { GoalDraftForm } from "./GoalDraftForm";
import { tasks } from "./data/tasks";
import { matchTask } from "./features/tasks/matchTask";
import "./styles.css";

export function App() {
  const sampleTask = tasks[matchTask(null).taskId];
  return (
    <>
      <header className="site-header">
        <div className="wrap header-inner">
          <a className="wordmark" href="#overview">MERIT<span>rove</span></a>
          <nav aria-label="Main navigation">
            <a href="#overview">Overview</a>
            <a href="#goal">Career goal</a>
            <a href="#tasks">Sample task</a>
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
            <GoalDraftForm />
          </section>
          <section className="panel" id="tasks">
            <h2>Sample task</h2>
            <p className="eyebrow">{sampleTask.role}</p>
            <h3>{sampleTask.title}</h3>
            <p>{sampleTask.brief}</p>
            <ul>
              {sampleTask.deliverables.map((item) => <li key={item}>{item}</li>)}
            </ul>
          </section>
        </div>
      </main>
    </>
  );
}
