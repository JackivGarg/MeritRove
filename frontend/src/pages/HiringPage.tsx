import { Bell, EyeOff, ShieldCheck, Trophy } from "lucide-react";
import { useLocalInterest } from "../hooks/useLocalInterest";
import "./CareerHiringHeader.css";

export function HiringPage() {
  const [interested, toggle] = useLocalInterest("hiring");
  return (
    <section className="page-grid future-page">
      <header className="career-hiring-header">
        <h1>Hiring</h1>
        <button className="ghost-button" onClick={toggle}><Bell size={16} />{interested ? "Interest saved on this device" : "Tell me when hiring opens"}</button>
      </header>
      <div className="future-card-grid">
        <article><span><Trophy /></span><small>Evidence</small><h2>Proof over claims</h2><p>Projects, completed challenges, and verified practice can support a future Career Passport.</p></article>
        <article><span><ShieldCheck /></span><small>Control</small><h2>Explicit sharing</h2><p>Your profile stays private until you choose what to share and with whom.</p></article>
        <article><span><EyeOff /></span><small>Honesty</small><h2>No fake activity</h2><p>This preview does not show invented jobs, recruiters, applications, or company interest.</p></article>
      </div>
      <section className="future-boundary"><strong>Read-only preview</strong><span>Job records, recruiter access, sponsored challenges, company discovery, and visibility controls will be added only with a reviewed privacy and permissions model.</span></section>
    </section>
  );
}
