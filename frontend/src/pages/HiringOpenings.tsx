import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { navigate } from "../router";
import type { CareerProofCard, PlacementReadiness } from "../types";

const openings = [
  {
    title: "Backend Engineering Intern",
    profile: "Students who have built a small API and can explain how it handles invalid inputs.",
    skills: "Python or Node.js, REST APIs, SQL, Git, automated tests",
    work: "Build and test a campus booking workflow.",
    offer: "8-week paid internship · Hybrid · Weekly engineering mentorship",
    minimumReadiness: 65,
    evidence: "One submitted backend project with input validation and an automated test.",
    task: "backend-api-sprint",
  },
  {
    title: "Data Analyst Intern",
    profile: "Students who can turn a messy dataset into a clear answer to a practical question.",
    skills: "SQL, spreadsheets or pandas, data cleaning, charting",
    work: "Analyse shuttle demand and present one scheduling recommendation.",
    offer: "6-week paid internship · Remote · Feedback on a portfolio case study",
    minimumReadiness: 60,
    evidence: "One submitted analysis with a reproducible query and a documented caveat.",
    task: "data-decision-brief",
  },
  {
    title: "Applied AI Intern",
    profile: "Students who can establish a baseline, evaluate a model, and discuss a failure case.",
    skills: "Python, pandas, model evaluation, reproducible experiments",
    work: "Build and evaluate a small model prototype for a campus service.",
    offer: "10-week paid internship · Hybrid · Model evaluation and demo reviews",
    minimumReadiness: 70,
    evidence: "One submitted ML project with a baseline metric and a held-out evaluation.",
    task: "ml-evaluation-demo",
  },
];

export function HiringOpenings({ proof }: { proof: CareerProofCard | null }) {
  const { token } = useAuth();
  const [readiness, setReadiness] = useState<PlacementReadiness | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    setReadiness(null);
    setFailed(false);
    setLoading(true);
    api.readiness(token).then((value) => {
      if (active) setReadiness(value);
    }).catch(() => {
      if (active) setFailed(true);
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [token]);

  const score = readiness?.overall_score;
  const submitted = proof?.proofs.length;
  const scoreLabel = score != null ? `${score}/100` : loading ? "Loading" : failed ? "Unavailable" : "No score yet";

  return <section className="panel hiring-evidence" aria-labelledby="hiring-openings">
    <div><p className="eyebrow">Campus hiring demo</p><h2 id="hiring-openings">Example opportunities</h2></div>
    <p>These illustrative openings show how a team could describe what it offers and what a student should bring. Compare the example thresholds with your own MERITrove records.</p>
    <div className="hiring-sample-grid hiring-opening-grid">
      {openings.map((opening) => {
        const matched = proof?.proofs.some((project) => project.mission_key === opening.task);
        return <article key={opening.title} className="hiring-project-preview">
          <h3>{opening.title}</h3>
          <p className="hiring-offer">{opening.offer}</p>
          <p>{opening.work}</p>
          <dl className="hiring-criteria">
            <div><dt>Student profile</dt><dd>{opening.profile}</dd></div>
            <div><dt>Skills</dt><dd>{opening.skills}</dd></div>
            <div><dt>Readiness target · {opening.minimumReadiness}/100</dt>
              <dd>Your score · {scoreLabel}{score != null && <span className={score >= opening.minimumReadiness ? "hiring-match" : "muted"}> · {score >= opening.minimumReadiness ? "Meets example target" : "Below example target"}</span>}</dd>
            </div>
            <div><dt>Career Card evidence</dt><dd>{opening.evidence}</dd>
              <dd><small>{matched ? "Related task submission found · Review the project to confirm the skills" : submitted == null ? "Submitted work status unavailable" : `${submitted} submitted project${submitted === 1 ? "" : "s"} on your card · Reviewer checks relevance`}</small></dd>
            </div>
          </dl>
          <div className="career-mission-link-row">
            <button className="ghost-button" onClick={() => navigate("readiness")}>Check readiness <ArrowRight size={14} /></button>
            <button className="link-button" onClick={() => navigate("career-direction")}>Plan what to build</button>
          </div>
        </article>;
      })}
    </div>
    <p className="muted">Readiness is a preparation signal. A reviewer would still check the project, skills, and internship fit.</p>
  </section>;
}
