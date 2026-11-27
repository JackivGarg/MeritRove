import { useState } from "react";
import { UsersRound } from "lucide-react";

const circles = [
  { id: "backend", name: "API Builders", topic: "Build small services and compare API design choices." },
  { id: "frontend", name: "Frontend Practice", topic: "Share responsive project ideas and accessibility tips." },
  { id: "data", name: "Data Practice", topic: "Explore campus datasets and explain what you find." },
] as const;
const circleKey = "meritrove-campus:practice-circles:v1";

function loadJoined(): string[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(circleKey) ?? "[]");
    return Array.isArray(saved) ? circles.filter(({ id }) => saved.includes(id)).map(({ id }) => id) : [];
  } catch {
    return [];
  }
}

export function CommunityPanel() {
  const [joined, setJoined] = useState(loadJoined);
  const [status, setStatus] = useState("");

  function toggleCircle(id: string) {
    const alreadyJoined = joined.includes(id);
    const next = alreadyJoined ? joined.filter((value) => value !== id) : [...joined, id];
    try {
      localStorage.setItem(circleKey, JSON.stringify(next));
      setJoined(next);
      setStatus(alreadyJoined ? "Circle removed from your list." : "Circle added to your list.");
    } catch {
      setStatus("This browser couldn’t save your circle selection.");
    }
  }

  return (
    <section className="panel" aria-labelledby="circles-title">
      <h2 id="circles-title">Circles</h2>
      <p>Choose sample practice groups to keep on your campus workspace.</p>
      <ul className="circle-list">
        {circles.map(({ id, name, topic }) => (
          <li key={id}>
            <span className="circle-icon"><UsersRound size={18} aria-hidden="true" /></span>
            <div><h3>{name}</h3><p>{topic}</p></div>
            <button type="button" className="secondary-button" onClick={() => toggleCircle(id)}
              aria-label={`${joined.includes(id) ? "Leave" : "Join"} ${name}`}>{joined.includes(id) ? "Leave" : "Join"}</button>
          </li>
        ))}
      </ul>
      {status && <p className="task-feedback" role="status">{status}</p>}
    </section>
  );
}
