import { useState } from "react";
import type { RoleId } from "../../data/roles";
import { tasks } from "../../data/tasks";
import type { ProjectSubmission } from "../submission/submission";
import { findApplicationEvidence, loadApplication, saveApplication } from "./application";
import { listingIds, sampleListings, type ListingId } from "./listings";

interface HiringPanelProps {
  goal: RoleId | null;
  submissions: readonly ProjectSubmission[];
}

export function HiringPanel({ goal, submissions }: HiringPanelProps) {
  const [selected, setSelected] = useState<ListingId | null>(null);
  const ordered = [
    ...listingIds.filter((id) => sampleListings[id].roleId === goal),
    ...listingIds.filter((id) => sampleListings[id].roleId !== goal),
  ];

  return (
    <section className="panel" id="hiring" aria-labelledby="hiring-title">
      <h2 id="hiring-title">Hiring</h2>
      <p>Explore fictional internships and prepare a practice application using work from your Career Card.</p>
      <ul className="hiring-list">
        {ordered.map((id) => {
          const listing = sampleListings[id];
          return (
            <li key={id}>
              <h3>{listing.title}</h3>
              <p>{listing.team}{listing.roleId === goal && " · Matches your goal"}</p>
              <p>{listing.brief}</p>
              <button type="button" className="secondary-button" aria-expanded={selected === id}
                onClick={() => setSelected(selected === id ? null : id)}>
                {selected === id ? "Close application preview" : `Preview application for ${listing.title}`}
              </button>
              {selected === id && <ApplicationPreview listingId={id} submissions={submissions} />}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function ApplicationPreview({ listingId, submissions }: {
  listingId: ListingId;
  submissions: readonly ProjectSubmission[];
}) {
  const evidence = findApplicationEvidence(listingId, submissions);
  const [saved, setSaved] = useState(() => loadApplication(listingId));
  const [error, setError] = useState(false);

  if (!evidence) {
    return <p className="task-feedback">Complete the matching role’s project in <a href="#tasks">Practical tasks</a> to attach evidence.</p>;
  }

  return (
    <div className="application-preview">
      <h4>Career Card evidence</h4>
      <p><a href={evidence.projectUrl} target="_blank" rel="noopener noreferrer">{tasks[evidence.taskId].title}</a></p>
      <p className="career-contribution">{evidence.contribution}</p>
      {saved === evidence.taskId ? (
        <p role="status">Demo application saved on this device.</p>
      ) : (
        <button type="button" onClick={() => {
          const success = saveApplication(listingId, evidence);
          setError(!success);
          if (success) setSaved(evidence.taskId);
        }}>Save demo application</button>
      )}
      {error && <p className="task-feedback" role="alert">This browser couldn’t save your application. Try again.</p>}
    </div>
  );
}
