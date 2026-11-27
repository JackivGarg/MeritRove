import { useState, type FormEvent } from "react";
import { roles, type RoleId } from "../../data/roles";
import { buildRoadmap, skillsForRole } from "./planner";
import { loadRoadmap, saveRoadmap, updateRoadmap, type RoadmapProgress } from "./roadmapStorage";

export function RoadmapPanel({ roleId }: { roleId: RoleId | null }) {
  return (
    <section className="panel" id="roadmap" aria-labelledby="roadmap-title">
      <h2 id="roadmap-title">Weekly roadmap</h2>
      {roleId
        ? <RoleRoadmap key={roleId} roleId={roleId} />
        : <p><a href="#goal">Save a career goal</a> to create a four-week plan.</p>}
    </section>
  );
}

function RoleRoadmap({ roleId }: { roleId: RoleId }) {
  const [progress, setProgress] = useState(() => loadRoadmap(roleId));
  const [known, setKnown] = useState<string[]>(progress?.known ?? []);
  const [status, setStatus] = useState("");
  const [editing, setEditing] = useState(!progress);
  const weeks = progress ? buildRoadmap(roleId, progress.known) : [];
  const role = roles.find((item) => item.id === roleId);

  function save(next: RoadmapProgress): boolean {
    if (!saveRoadmap(roleId, next)) {
      setStatus("This browser couldn’t save your roadmap. Try again.");
      return false;
    }
    setProgress(next);
    return true;
  }

  function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (save(updateRoadmap(roleId, known, progress?.checked ?? []))) {
      setEditing(false);
      setStatus("Roadmap saved.");
    }
  }

  function checkIn(id: string, done: boolean) {
    if (!progress) return;
    const checked = done ? [...progress.checked, id] : progress.checked.filter((value) => value !== id);
    if (save(updateRoadmap(roleId, progress.known, checked))) {
      setStatus(done ? "Weekly check-in saved." : "Week marked as remaining.");
    }
  }

  return (
    <>
      <p>{role?.title} · Four weeks</p>
      {editing ? (
        <form onSubmit={generate}>
          <fieldset className="skill-list">
            <legend>What have you already practised?</legend>
            <p>Select the skills you can use on your own. Leave all unchecked if you’re starting out.</p>
            {skillsForRole(roleId).map(({ id, label }) => (
              <label key={id} className="check-label">
                <input type="checkbox" checked={known.includes(id)} onChange={(event) => {
                  const checked = event.target.checked;
                  setKnown((previous) => checked ? [...previous, id] : previous.filter((value) => value !== id));
                }} />
                {label}
              </label>
            ))}
          </fieldset>
          <div className="task-actions submission-buttons">
            <button type="submit">{progress ? "Update roadmap" : "Build roadmap"}</button>
            {progress && <button className="secondary-button" type="button" onClick={() => {
              setKnown(progress.known);
              setEditing(false);
            }}>Cancel</button>}
          </div>
        </form>
      ) : (
        <button type="button" className="secondary-button" onClick={() => setEditing(true)}>Update starting skills</button>
      )}
      {progress && (
        <div className="weekly-plan">
          <h3>{progress.checked.length} of {weeks.length} weeks checked in</h3>
          <ol className="weekly-steps">
            {weeks.map((week, index) => (
              <li key={week.id}>
                <h4>Week {index + 1} · {week.title}</h4>
                <p>{week.action}</p>
                <label className="check-label">
                  <input type="checkbox" checked={progress.checked.includes(week.id)}
                    onChange={(event) => checkIn(week.id, event.target.checked)} />
                  Mark week {index + 1} complete
                </label>
              </li>
            ))}
          </ol>
          <a href="#tasks">View the practical task</a>
        </div>
      )}
      {status && <p className="task-feedback" role="status">{status}</p>}
    </>
  );
}
