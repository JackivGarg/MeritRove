import { useEffect, useState } from "react";
import { Download, ExternalLink } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { ErrorBlock, LoadingBlock } from "../components/StateBlock";
import { safeProofUrl } from "../features/missions/proofResumeModel";
import { navigate } from "../router";
import type { CareerProofCard } from "../types";
import { HiringOpenings } from "./HiringOpenings";
import "./CareerHiringHeader.css";

type SubmittedProject = CareerProofCard["proofs"][number];

const sampleProjects = [
  {
    title: "Campus lab booking API",
    skills: "Backend · API design · Testing",
    problem: "Students need to reserve a lab slot even when several people try to book it at once.",
    work: "An API accepts a booking request and returns a conflict response when the slot is already taken.",
    evidence: "Send two booking requests for the same slot. Expect one 201 Created, one 409 Conflict, and one saved reservation.",
  },
  {
    title: "Campus shuttle demand report",
    skills: "Data analysis · SQL · Reporting",
    problem: "Campus transport staff need to decide when an extra shuttle would help most.",
    work: "A reproducible analysis groups sample ride counts by weekday and departure time and flags missing observations.",
    evidence: "Trace one peak-hour bar back to the SQL result. Verify that missing stops are excluded from the average and listed in the caveats.",
  },
];

function proofStatus(project: SubmittedProject) {
  return project.review_count ? `Submitted · ${project.review_count} peer review${project.review_count === 1 ? "" : "s"}` : "Submitted";
}

function downloadProject(name: string, project: SubmittedProject, repository: string) {
  const page = document.implementation.createHTMLDocument(`${name} | MERITrove Career Card`);
  page.documentElement.lang = "en";
  const style = page.createElement("style");
  style.textContent = "body{font:16px/1.6 system-ui;margin:3rem auto;padding:0 1.5rem;max-width:42rem;color:#171c1a;background:#f7f8f5}h1{line-height:1.15}a{color:#00694c}p{white-space:pre-wrap;overflow-wrap:anywhere}";
  page.head.append(style);
  const fields = [
    ["p", "MERITrove Career Card"],
    ["h1", project.title],
    ["p", name],
    ["p", proofStatus(project)],
    ["p", project.submission.reflection],
  ];
  for (const [tag, value] of fields) {
    const element = page.createElement(tag);
    element.textContent = value;
    page.body.append(element);
  }
  const source = page.createElement("a");
  source.textContent = "Inspect the submitted commit";
  source.href = repository;
  source.rel = "noreferrer";
  page.body.append(source);
  const url = URL.createObjectURL(new Blob(["<!doctype html>", page.documentElement.outerHTML], { type: "text/html;charset=utf-8" }));
  const download = document.createElement("a");
  download.href = url;
  download.download = "meritrove-project-evidence.html";
  download.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function HiringPage() {
  const { token, username } = useAuth();
  const [proof, setProof] = useState<CareerProofCard | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) return;
    let active = true;
    api.careerProofCard(token).then((card) => {
      if (active) setProof(card);
    }).catch((reason) => {
      if (active) setError(reason instanceof Error ? reason.message : "Could not load your submitted work.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [token]);

  const project = proof?.proofs.find((item) => String(item.assignment_id) === selectedId);
  const repository = project && safeProofUrl(project.submission.repository_url);
  const pinned = project && repository ? `${repository.replace(/\/$/, "")}/commit/${encodeURIComponent(project.submission.commit_sha)}` : "";

  return <section className="page-grid future-page">
    <header className="career-hiring-header"><h1>Hiring</h1></header>
    <HiringOpenings proof={proof} />
    <section className="panel hiring-evidence">
      <p className="eyebrow">Career Card</p>
      <h2>Share a project with a reviewer</h2>
      <p>Choose a submitted project to preview what a reviewer will see. The downloadable page includes your display name, project reflection, and submitted commit.</p>
      {loading && <LoadingBlock label="Loading your submitted projects…" />}
      {error && <ErrorBlock message={error} />}
      {proof && (proof.proofs.length ? <div className="hiring-project-picker"><label htmlFor="hiring-project">Project</label>
        <select id="hiring-project" value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>
          <option value="">Choose a submitted project</option>
          {proof.proofs.map((item) => <option key={item.assignment_id} value={item.assignment_id}>{item.title}</option>)}
        </select>
      </div> : <button className="dark-button" onClick={() => navigate("missions")}>Find a task to build</button>)}
      {project && <article className="hiring-project-preview">
        <p className="eyebrow">Reviewer preview</p>
        <h3>{project.title}</h3>
        <p>{proofStatus(project)}</p>
        <p>{project.submission.reflection}</p>
        {pinned && <div className="career-mission-link-row">
          <a href={pinned} target="_blank" rel="noreferrer">Inspect submitted commit <ExternalLink size={14} /></a>
          <button className="ghost-button" onClick={() => downloadProject(username || "MERITrove student", project, pinned)}><Download size={16} /> Download evidence page</button>
        </div>}
      </article>}
    </section>
    <section className="panel hiring-evidence" aria-labelledby="hiring-samples">
      <h2 id="hiring-samples">Sample projects for the campus demo</h2>
      <p>Illustrative projects show what a reviewer could inspect in a student’s Career Card.</p>
      <div className="hiring-sample-grid">
        {sampleProjects.map((sample) => <article className="hiring-project-preview" key={sample.title}>
          <p className="eyebrow">Demo example</p>
          <h3>{sample.title}</h3>
          <p className="muted">{sample.skills}</p>
          <p>{sample.problem}</p>
          <details><summary>Review the sample evidence</summary>
            <p><strong>Work delivered.</strong> {sample.work}</p>
            <p><strong>What to check.</strong> {sample.evidence}</p>
          </details>
        </article>)}
      </div>
    </section>
  </section>;
}
