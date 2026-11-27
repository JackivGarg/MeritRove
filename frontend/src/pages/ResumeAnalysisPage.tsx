import { useEffect, useState } from "react";
import { Eye, FileCheck2, FileSearch, GitCompareArrows, Trash2, Upload } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { ErrorBlock, LoadingBlock } from "../components/StateBlock";
import type { ResumeReviewDetail, ResumeReviewHistoryItem, ResumeReviewPayload } from "../types";

export function ResumeAnalysisPage() {
  const { token } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [analysisMode, setAnalysisMode] = useState<"review" | "alignment">("review");
  const [targetRole, setTargetRole] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [review, setReview] = useState<ResumeReviewPayload | null>(null);
  const [history, setHistory] = useState<ResumeReviewHistoryItem[]>([]);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [comparison, setComparison] = useState<ResumeReviewDetail[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    Promise.allSettled([api.resumeReviewHistory(token), api.profile(token)]).then(([historyResult, profileResult]) => {
      if (historyResult.status === "fulfilled") setHistory(historyResult.value.reviews);
      if (profileResult.status === "fulfilled" && profileResult.value.target_roles[0]) setTargetRole((current) => current || profileResult.value.target_roles[0]);
    });
  }, [token]);

  async function analyse(event: React.FormEvent) {
    event.preventDefault();
    if (!token || !file) return;
    setLoading(true);
    setError("");
    try {
      const result = await api.analyzeResume(token, file, targetRole.trim(), jobDescription.trim(), analysisMode);
      setReview(result.review);
      const latest = await api.resumeReviewHistory(token);
      setHistory(latest.reviews);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not analyse resume");
    } finally {
      setLoading(false);
    }
  }

  async function openReview(reviewId: number) {
    if (!token) return;
    setError("");
    try {
      const detail = await api.resumeReviewDetail(token, reviewId);
      setReview(detail.review);
      setTargetRole(detail.target_role || "");
      setAnalysisMode(detail.review.analysis_mode === "alignment" ? "alignment" : "review");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not open review");
    }
  }

  async function removeReview(reviewId: number) {
    if (!token || !window.confirm("Delete this saved resume review? Historical readiness snapshots will remain unchanged.")) return;
    try {
      await api.deleteResumeReview(token, reviewId);
      setHistory((current) => current.filter((item) => item.id !== reviewId));
      setCompareIds((current) => current.filter((id) => id !== reviewId));
      setComparison([]);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not delete review");
    }
  }

  async function toggleCompare(reviewId: number) {
    if (!token) return;
    const next = compareIds.includes(reviewId) ? compareIds.filter((id) => id !== reviewId) : [...compareIds, reviewId].slice(-2);
    setCompareIds(next);
    if (next.length === 2) {
      try {
        const rows = await Promise.all(next.map((id) => api.resumeReviewDetail(token, id)));
        setComparison(rows.sort((left, right) => new Date(left.created_at).getTime() - new Date(right.created_at).getTime()));
      } catch (exc) {
        setError(exc instanceof Error ? exc.message : "Could not compare reviews");
      }
    } else setComparison([]);
  }

  return (
    <section className="page-grid resume-analysis-page">
      <div className="page-hero slim"><p className="eyebrow">Career · Resume dashboard</p><h1>Review your resume or align it to one job.</h1><p>Use one workspace for a general ATS review and a truthful, evidence-only comparison against a supplied job description.</p></div>
      <div className="resume-mode-picker" role="tablist" aria-label="Resume analysis type">
        <button type="button" role="tab" aria-selected={analysisMode === "review"} className={analysisMode === "review" ? "selected" : ""} onClick={() => { setAnalysisMode("review"); setJobDescription(""); }}><strong>Resume review</strong><span>General ATS, structure, impact, and readiness feedback.</span></button>
        <button type="button" role="tab" aria-selected={analysisMode === "alignment"} className={analysisMode === "alignment" ? "selected" : ""} onClick={() => setAnalysisMode("alignment")}><strong>Resume alignment</strong><span>Compare your evidence against one pasted job description.</span></button>
      </div>
      <div className="resume-analysis-layout">
        <form className="builder-panel" onSubmit={analyse}>
          <div className="panel-header"><div><p className="eyebrow">{analysisMode === "alignment" ? "Job alignment" : "General review"}</p><h2>Upload your resume</h2></div><FileSearch size={22} /></div>
          <label className="file-drop"><Upload size={22} /><strong>{file?.name || "Choose a PDF resume"}</strong><span>Maximum 8 MB</span><input type="file" accept="application/pdf,.pdf" onChange={(event) => setFile(event.target.files?.[0] || null)} required /></label>
          <label>Target role <span className="optional">optional</span><input value={targetRole} onChange={(event) => setTargetRole(event.target.value)} placeholder="e.g. Backend engineer" maxLength={180} /></label>
          {analysisMode === "alignment" && <label>Job description<textarea value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} placeholder="Paste the complete role description and requirements" rows={9} maxLength={12000} required /></label>}
          <button className="dark-button wide" disabled={loading || !file || (analysisMode === "alignment" && !jobDescription.trim())}>{loading ? "Analysing..." : analysisMode === "alignment" ? "Align resume to job" : "Review resume"}</button>
          {error && <ErrorBlock message={error} />}
        </form>
        <section className="panel resume-result">
          {!review && !loading && <div className="resume-empty"><FileCheck2 size={30} /><strong>Your evidence-led review will appear here.</strong><span>The analysis separates parseability, role alignment, strengths, risks, and practical edits.</span></div>}
          {loading && <LoadingBlock label="Reading and comparing your resume..." />}
          {review && <>
            <div className="resume-result-score"><span>{review.analysis_mode === "alignment" ? "Job alignment" : "Resume quality"}</span><strong>{Math.round(review.ats_score || 0)}</strong><small>{review.score_label || "Evidence reviewed"}</small></div>
            <h2>{review.summary || review.overall_resume_quality || "Resume analysis complete"}</h2>
            <div className="resume-result-columns">
              <ReviewList title="Strengths" items={review.strengths || []} />
              <ReviewList title="Top priorities" items={review.top_priorities || review.suggestions || []} />
              <ReviewList title="Keyword gaps" items={review.keyword_gaps || []} />
            </div>
            <ResumeEssentials checks={review.deterministic_checks} />
            <SectionQuality reviews={review.section_model_reviews} />
            <AlignmentContract contract={review.alignment_requirements} />
          </>}
        </section>
      </div>
      {comparison.length === 2 && <section className="panel resume-comparison"><div className="panel-header"><div><p className="eyebrow">Comparison</p><h2>Resume evidence change</h2></div><GitCompareArrows size={20} /></div><div>{comparison.map((item) => <article key={item.id}><span>{new Date(item.created_at).toLocaleDateString()}</span><strong>{Math.round(item.ats_score)}/100</strong><small>{item.target_role || "General readiness"}</small></article>)}</div><p>{comparison[1].ats_score >= comparison[0].ats_score ? "Your newer selected review is stronger" : "The newer selected review scores lower"} by <strong>{Math.abs(Math.round(comparison[1].ats_score - comparison[0].ats_score))} points</strong>. Compare the role target and suggestions before treating the change as a resume-only improvement.</p></section>}
      {history.length > 0 && <section className="panel"><div className="panel-header"><div><p className="eyebrow">History</p><h2>Recent resume evidence</h2></div><small>Select two to compare</small></div><div className="resume-history">{history.slice(0, 12).map((item) => <article key={item.id} className={compareIds.includes(item.id) ? "selected" : ""}><FileCheck2 size={17} /><div><strong>{item.target_role || "General resume review"}</strong><small>{new Date(item.created_at).toLocaleDateString()} · {item.standalone ? "Standalone review" : "Interview-linked"}</small></div><span>{Math.round(item.ats_score)}</span><div className="resume-history-actions"><button type="button" title="Open review" onClick={() => openReview(item.id)}><Eye size={15} /></button><button type="button" title="Compare review" aria-pressed={compareIds.includes(item.id)} onClick={() => toggleCompare(item.id)}><GitCompareArrows size={15} /></button><button type="button" title="Delete review" onClick={() => removeReview(item.id)}><Trash2 size={15} /></button></div></article>)}</div></section>}
    </section>
  );
}

function ReviewList({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return <article><strong>{title}</strong><ul>{items.slice(0, 5).map((item) => <li key={item}>{item}</li>)}</ul></article>;
}

function ResumeEssentials({ checks }: { checks?: Record<string, boolean> }) {
  if (!checks) return null;
  const items: Array<[string, string, boolean]> = [
    ["Profile summary", checks.profile_summary_concise ? "Focused length" : "Shorten to 3-5 lines", checks.profile_summary_concise],
    ["Email", "Contact address found", checks.email_present],
    ["Skills", "Dedicated skills section", checks.skills_section_present],
    ["Experience / projects", checks.fresher_project_path ? "Project evidence accepted for a fresher" : "Evidence section found", checks.experience_present || checks.projects_present],
    ["Impact", "A quantified outcome is present", checks.quantified_evidence_present],
    ["GitHub", "Profile link found", checks.github_present],
    ["LinkedIn", "Profile link found", checks.linkedin_present],
  ];
  return <div className="resume-essentials" aria-label="Resume essentials">{items.map(([label, note, passed]) => <span className={passed ? "pass" : "risk"} key={label}><b>{passed ? "✓" : "!"}</b><strong>{label}</strong><small>{note}</small></span>)}</div>;
}

function SectionQuality({ reviews }: { reviews?: ResumeReviewPayload["section_model_reviews"] }) {
  const entries = Object.entries(reviews || {});
  if (!entries.length) return null;
  return <section className="resume-section-quality"><strong>Section quality</strong><div>{entries.map(([section, value]) => <article key={section}><span>{section}</span><b>{value.quality?.replace("_", " ")}</b>{value.issues?.[0] && <small>{value.issues[0]}</small>}</article>)}</div></section>;
}

function AlignmentContract({ contract }: { contract?: ResumeReviewPayload["alignment_requirements"] }) {
  if (!contract) return null;
  const groups: Array<[string, string[] | undefined]> = [["Must have", contract.must_have], ["Preferred", contract.preferred], ["Key terms", contract.keywords]];
  return <section className="alignment-contract"><strong>Role requirements extracted from the job description</strong><div>{groups.map(([label, values]) => values?.length ? <article key={label}><span>{label}</span><p>{values.join(" · ")}</p></article> : null)}</div></section>;
}
