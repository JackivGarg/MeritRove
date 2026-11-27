import { ArrowRight, BarChart3, Check, FileText, Target, Trophy, Users } from "lucide-react";
import { Wordmark } from "./CampusShell";
import "./landing.css";

const features = [
  { icon: Target, title: "Find your direction", copy: "Use your current skills to plan four weeks of practical work." },
  { icon: Trophy, title: "Build a project", copy: "Take on a campus task, submit the result, and explain your contribution." },
  { icon: BarChart3, title: "See your readiness", copy: "See your weekly check-ins and completed projects in one place." },
  { icon: Users, title: "Learn with your campus", copy: "Find a practice circle and keep working toward a shared goal." },
];

export function LandingPage() {
  return (
    <div className="landing">
      <section className="landing-hero">
        <div className="landing-copy">
          <h1>Build the proof that you are ready.</h1>
          <p>MERITrove brings weekly career planning, practical projects, placement readiness and your student community into one focused place.</p>
          <div className="landing-actions">
            <a className="button landing-primary" href="#home">Start your journey <ArrowRight size={17} /></a>
            <button type="button" className="landing-secondary" onClick={() => {
              const features = document.getElementById("platform-features");
              features?.scrollIntoView();
              features?.focus({ preventScroll: true });
            }}>See what is inside</button>
          </div>
          <ul className="landing-highlights">
            <li><Check size={15} /> Built for students</li>
            <li><Check size={15} /> Practical project evidence</li>
            <li><Check size={15} /> Progress saved on this device</li>
          </ul>
        </div>
        <aside className="landing-preview" aria-label="Example practice space">
          <div className="preview-top"><span><i /> Your practice space</span><span>Example</span></div>
          <div className="preview-summary">
            <div><small>Roadmap check-ins</small><strong>3<span>/4</span></strong><small>One week to go</small></div>
            <div className="preview-ring" aria-hidden="true"><strong>3/4</strong></div>
          </div>
          <div className="preview-progress">
            <p><span>Weekly roadmap</span><strong>3 of 4</strong></p>
            <progress aria-label="Example weekly roadmap progress" value={3} max={4} />
            <p><span>Practical project</span><strong>In progress</strong></p>
            <progress aria-label="Example project progress" value={1} max={2} />
            <p><span>Career Card</span><strong>Awaiting evidence</strong></p>
            <progress aria-label="Example Career Card progress" value={0} max={1} />
          </div>
          <div className="preview-next"><FileText size={22} /><p><small>Recommended next move</small><strong>Finish the campus events API</strong></p><ArrowRight size={17} /></div>
        </aside>
      </section>
      <section className="landing-intro">
        <h2>One space. A clearer path.</h2>
        <p>Good preparation should leave behind useful evidence: what you did, what changed, and what to work on next.</p>
      </section>
      <section className="landing-section" id="platform-features" tabIndex={-1}>
        <h2>Everything you need to prepare with intention.</h2>
        <div className="landing-feature-grid">
          {features.map(({ icon: Icon, title, copy }) => (
            <article key={title}><Icon size={22} aria-hidden="true" /><div><h3>{title}</h3><p>{copy}</p></div></article>
          ))}
        </div>
      </section>
      <section className="landing-section">
        <h2>A better loop than practising in the dark.</h2>
        <ol className="landing-steps">
          <li><h3>Start where you are</h3><p>Choose a role and tell MERITrove what you’ve already practised.</p></li>
          <li><h3>Do the work</h3><p>Follow the weekly plan and build a campus project.</p></li>
          <li><h3>Show the result</h3><p>Use your Career Card to show what you built and why.</p></li>
        </ol>
      </section>
      <section className="landing-cta"><h2>Practice with direction. Grow with proof.</h2><a className="button landing-primary" href="#home">Open MERITrove <ArrowRight size={17} /></a></section>
      <footer className="landing-footer"><Wordmark /></footer>
    </div>
  );
}
