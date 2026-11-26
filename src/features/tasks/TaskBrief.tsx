import { tasks, type TaskId } from "../../data/tasks";

export function TaskBrief({ taskId }: { taskId: TaskId }) {
  const task = tasks[taskId];
  return (
    <article aria-labelledby="task-title">
      <p className="eyebrow">{task.role}</p>
      <h3 id="task-title">{task.title}</h3>
      <p>{task.brief}</p>
      <div className="task-criteria">
        <h4>A finished project should include</h4>
        <ul>
          {task.deliverables.map((item) => <li key={item}>{item}</li>)}
        </ul>
      </div>
    </article>
  );
}
