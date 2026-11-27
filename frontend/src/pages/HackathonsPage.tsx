import { Bell, BrainCircuit, Code2, Eye, Users } from "lucide-react";
import { useLocalInterest } from "../hooks/useLocalInterest";

export function HackathonsPage() {
  const [interested, toggle] = useLocalInterest("hackathons");
  const planned = [
    { icon: <BrainCircuit />, title: "AI / ML Build Sprint", body: "Build a focused solution, explain the model choices, and ship a working demo." },
    { icon: <Eye />, title: "Computer Vision Challenge", body: "Explore applied vision problems with clear evaluation and project evidence." },
    { icon: <Code2 />, title: "Campus DSA League", body: "Practise problem solving through structured rounds and transparent scoring." },
  ];
  return <section className="page-grid future-page"><div className="future-hero"><div><p className="eyebrow">Hackathons</p><h1>Build with others. Ship something real.</h1><p>Curated student challenges are coming soon. This area is intentionally read-only while organiser, team, judging, and submission workflows are designed.</p><button className={interested ? "ghost-button" : "dark-button"} onClick={toggle}><Bell size={16} />{interested ? "You’ll see launch updates here" : "Notify me when registrations open"}</button></div><Users size={72} /></div><div className="future-card-grid">{planned.map((item) => <article key={item.title}><span>{item.icon}</span><small>Planned challenge</small><h2>{item.title}</h2><p>{item.body}</p><em>Coming soon</em></article>)}</div><section className="future-boundary"><strong>What comes later</strong><span>Team formation, organiser tools, submissions, judging, prizes, and completed challenge showcases will be built only when this pillar becomes active.</span></section></section>;
}
