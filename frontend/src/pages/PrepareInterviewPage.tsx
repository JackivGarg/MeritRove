import { useState } from "react";
import { ArrowRight, FileUp, ShieldCheck } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/client";
import { navigate } from "../router";
import type { ActiveInterview } from "../App";
import type { PrepareResponse } from "../types";

interface PrepareInterviewPageProps {
  activeInterview: ActiveInterview | null;
  setActiveInterview: (value: ActiveInterview | null) => void;
}

export function PrepareInterviewPage({ activeInterview, setActiveInterview }: PrepareInterviewPageProps) {
  const { token } = useAuth();
  const [resume, setResume] = useState<File | null>(null);
  const [isPreparing, setPreparing] = useState(false);
  const [error, setError] = useState("");

  if (!activeInterview) {
    return (
      <section className="page-grid">
        <div className="panel centered">
          <p className="eyebrow">No interview selected</p>
          <h1>Choose a mode first.</h1>
          <p>Select company mode, a predefined interview, or a custom interview before uploading your resume.</p>
          <button className="dark-button" onClick={() => navigate("home")}>Back to home</button>
        </div>
      </section>
    );
  }

  const draft = activeInterview.draft;

  async function prepare() {
    if (!token || !resume) return;
    setError("");
    setPreparing(true);
    try {
      const prepared = await api.prepareInterview(token, draft, resume);
      setActiveInterview({ draft, prepared });
      navigate("interview");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not prepare interview");
    } finally {
      setPreparing(false);
    }
  }

  return (
    <section className="page-grid">
      <div className="page-hero slim">
        <p className="eyebrow">Interview preparation</p>
        <h1>{draft.title}</h1>
        <p>Upload your resume so the backend can extract structured context, generate the question plan, and save resume insights before the live interview starts.</p>
      </div>

      <div className="prepare-grid">
        <section className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">{draft.mode}</p>
              <h2>Selected setup</h2>
            </div>
            <span className="mode-chip">{draft.interviewType}</span>
          </div>
          <dl className="summary-list">
            <div><dt>Target role</dt><dd>{draft.targetRole || "General practice"}</dd></div>
            <div><dt>Company</dt><dd>{draft.companyName || "Not specified"}</dd></div>
            <div><dt>Template</dt><dd>{draft.templateKey || "Custom/generated"}</dd></div>
          </dl>
          {draft.topics && draft.topics.length > 0 && (
            <div className="topic-grid">
              {draft.topics.map((topic) => (
                <div className="topic-pill" key={topic.name}>
                  <strong>{topic.name}</strong>
                  <span>{topic.difficulty}</span>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="panel upload-panel">
          <FileUp size={28} />
          <h2>Resume PDF</h2>
          <p>The backend uses regex extraction first, then sends structured resume context to the review agent.</p>
          <label className="file-drop">
            <input type="file" accept="application/pdf" onChange={(event) => setResume(event.target.files?.[0] || null)} />
            <span>{resume ? resume.name : "Choose a PDF resume"}</span>
          </label>
          {error && <div className="form-error">{error}</div>}
          <button className="dark-button wide" disabled={!resume || isPreparing} onClick={prepare}>
            {isPreparing ? "Preparing interview..." : "Prepare Interview"} <ArrowRight size={16} />
          </button>
        </section>
      </div>

      <PreparationPreview prepared={activeInterview.prepared} />
    </section>
  );
}

function PreparationPreview({ prepared }: { prepared?: PrepareResponse }) {
  if (!prepared) {
    return (
      <section className="guide-box">
        <ShieldCheck size={18} />
        <strong>What happens next</strong>
        <p>Preparation creates the session row, stores resume review data, builds the question file, and primes the live websocket interview.</p>
      </section>
    );
  }

  const review = prepared.resume_review || {};
  return (
    <section className="panel">
      <p className="eyebrow">Resume insight preview</p>
      <h2>Resume match readiness: {review.ats_score ?? "N/A"}</h2>
      <p>{review.summary || "Resume review saved."}</p>
    </section>
  );
}
