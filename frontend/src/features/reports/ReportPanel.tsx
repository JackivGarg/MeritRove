import { useEffect, useState } from "react";
import { ClipboardCheck, FileSearch } from "lucide-react";
import type { InterviewInsights } from "../../types";

export type ReportView = "interview" | "resume";

interface ReportPanelProps {
  insights: InterviewInsights;
  initialView?: ReportView;
}

export function ReportPanel({ insights, initialView = "interview" }: ReportPanelProps) {
  const [view, setView] = useState<ReportView>(initialView);
  useEffect(() => setView(initialView), [initialView]);

  return (
    <div className="report-workspace">
      <div className="report-tabs" role="tablist" aria-label="Report type">
        <button className={view === "interview" ? "active" : ""} onClick={() => setView("interview")}>
          <ClipboardCheck size={16} /> Interview report
        </button>
        <button className={view === "resume" ? "active" : ""} onClick={() => setView("resume")}>
          <FileSearch size={16} /> Resume report
        </button>
      </div>
      {view === "interview" ? <InterviewReport insights={insights} /> : <SavedResumeReport review={insights.resume_review || {}} />}
    </div>
  );
}

export function PostInterviewSummary({ insights, onOpenDetailed }: { insights: InterviewInsights; onOpenDetailed: (view: ReportView) => void }) {
  const session = asRecord(insights.session);
  const report = asRecord(session.final_report);
  const resume = resumeData(insights);
  const reportStatus = asText(session.report_status || report.report_status, "not_generated");
  return (
    <div className="post-summary-grid">
      <section className="report-card primary">
        <p className="eyebrow">{reportStatus === "ready" ? "Interview summary" : "Report status"}</p>
        <h2>{reportStatus === "ready" ? asText(report.verdict, "Report ready") : humanizeStatus(reportStatus)}</h2>
        <p>{asText(report.summary, insights.finalize?.message || "End the interview to generate a scored report.")}</p>
        <div className="score-row compact-scores">
          <Score label="Technical" value={report.technical_score} />
          <Score label="Behavioral" value={report.behavioral_score} />
          <Score label="Reasoning clarity" value={report.confidence_score} />
        </div>
        <InsightList title="Key takeaways" items={report.strengths} limit={3} />
        <button className="ghost-button" onClick={() => onOpenDetailed("interview")}>View detailed interview report</button>
      </section>
      <section className="report-card">
        <p className="eyebrow">Resume summary</p>
        <h2>{asText(resume.raw.score_label, "Resume match readiness")} {asText(resume.atsScore, "N/A")}/100</h2>
        <p>{asText(resume.raw.summary, "Your role-aligned resume review is available.")}</p>
        <InsightList title="Priority changes" items={resume.raw.what_to_add} limit={2} />
        <button className="dark-button" onClick={() => onOpenDetailed("resume")}>View detailed resume report</button>
      </section>
    </div>
  );
}

function InterviewReport({ insights }: { insights: InterviewInsights }) {
  const session = asRecord(insights.session);
  const report = asRecord(session.final_report);
  const metrics = asRecord(report.metric_evidence);
  const reportStatus = asText(session.report_status || report.report_status, "not_generated");
  const statusCopy = reportStatus === "insufficient_evidence"
    ? "Interview ended, but the captured evidence is not sufficient for reliable scoring."
    : reportStatus === "generation_failed"
      ? "Evidence was saved, but the evaluator did not return a valid scored report. Regenerate after checking the model service."
      : reportStatus === "not_generated"
        ? "End the interview to generate a final report."
        : "Scored report ready";
  return (
    <div className="report-grid">
      <section className="report-card primary wide-card">
        <p className="eyebrow">{reportStatus === "ready" ? "Interview verdict" : "Report status"}</p>
        <h2>{reportStatus === "ready" ? asText(report.verdict, "Report ready") : humanizeStatus(reportStatus)}</h2>
        <p>{asText(report.summary, insights.finalize?.message || statusCopy)}</p>
        {reportStatus !== "ready" && <p className="muted">{statusCopy}</p>}
        <div className="score-row">
          <MetricScore label="Technical" value={report.technical_score} detail={asRecord(metrics.technical)} />
          <MetricScore label="Behavioral" value={report.behavioral_score} detail={asRecord(metrics.behavioral)} />
          <MetricScore label="Reasoning under uncertainty" value={report.confidence_score} detail={asRecord(metrics.confidence)} />
        </div>
      </section>
      <section className="report-card">
        <p className="eyebrow">What worked</p>
        <InsightList title="Observed strengths" items={report.strengths} />
        <InsightList title="Strengths to repeat" items={asRecord(insights.behavior_summary).pros} />
      </section>
      <section className="report-card">
        <p className="eyebrow">Practice next</p>
        <InsightList title="Observed gaps" items={report.weaknesses} />
        <InsightList title="Priority improvement areas" items={asRecord(insights.behavior_summary).improvement_areas} />
      </section>
      <section className="report-card wide-card">
        <p className="eyebrow">Topic and round evidence</p>
        <Breakdown title="Round-wise analysis" items={report.roundwise_analysis} />
        <Breakdown title="Topic breakdown" items={report.per_topic_breakdown} />
        {asRecordList(asRecord(report.coverage_review).topics).length > 0 && <div>
          <h3>What was actually assessed</h3>
          {asRecordList(asRecord(report.coverage_review).topics).map((row, index) => <p key={index}>{asText(row.topic)} — {humanizeStatus(asText(row.assessment))}</p>)}
          <p className="muted">Unassessed means missing evidence, not a low score.</p>
        </div>}
        {asRecordList(asRecord(report.coverage_review).project_claims).length > 0 && <div>
          <h3>Project claims explored</h3>
          {asRecordList(asRecord(report.coverage_review).project_claims).map((row, index) => <p key={index}>{asText(row.resume_excerpt)} — {humanizeStatus(asText(row.assessment))} {Array.isArray(row.evidence_refs) ? row.evidence_refs.join(" ") : ""}</p>)}
        </div>}
      </section>
      <section className="report-card wide-card">
        <p className="eyebrow">Answer-by-answer coaching</p>
        <AnswerReviews items={report.answer_review} />
      </section>
      <section className="report-card wide-card">
        <p className="eyebrow">Highest-value improvements</p>
        <TopImprovements items={report.top_improvements} />
      </section>
      {asRecordList(insights.dsa_attempts).length > 0 && <DsaAttempts attempts={asRecordList(insights.dsa_attempts)} />}
      {asRecord(report.delivery_coaching).enabled === true && (
        <section className="report-card wide-card">
          <p className="eyebrow">Optional speaking-delivery coaching</p>
          <p>{asText(asRecord(report.delivery_coaching).limitations)}</p>
          {asRecordList(asRecord(report.delivery_coaching).observations).map((item, index) => (
            <p key={index}>{asText(item.answer_id)}: {asText(item.duration_seconds)} seconds · {asText(item.word_count)} words · approximate pace {asText(item.words_per_minute, "not measured")} words/minute · {asText(item.pauses_over_0_7s)} pauses over 0.7 seconds</p>
          ))}
          <p>{asText(asRecord(report.delivery_coaching).practice)}</p>
          <p>{asText(asRecord(report.delivery_coaching).summary)}</p>
          <TopImprovements items={asRecord(report.delivery_coaching).practice_actions} />
        </section>
      )}
      {Object.keys(asRecord(report.progress)).length > 0 && (
        <section className="report-card wide-card">
          <p className="eyebrow">Comparable practice evidence</p>
          <p>{asText(asRecord(report.progress).summary)}</p>
          {asRecordList(asRecord(report.progress).comparisons).map((item, index) => (
            <p key={index}>{asText(item.topic)} ({asText(item.difficulty)}): previous {asText(item.previous_average)} → current {asText(item.current_average)}. {asText(item.limitations)}</p>
          ))}
        </section>
      )}
      {(asRecord(report.self_reported_confidence).before != null || asRecord(report.self_reported_confidence).after != null) && (
        <section className="report-card">
          <p className="eyebrow">Optional self-reported confidence</p>
          <p>Before: {asText(asRecord(report.self_reported_confidence).before, "not recorded")} · After: {asText(asRecord(report.self_reported_confidence).after, "not recorded")} (1–5)</p>
          <p className="muted">Your own check-in, separate from technical performance and observed reasoning.</p>
        </section>
      )}
      {insights.behavior_summary && (
        <section className="report-card wide-card">
          <p className="eyebrow">Long-term interview pattern</p>
          <p className="memory-block">{asText(asRecord(insights.behavior_summary).summary, "No long-term pattern has been saved yet.")}</p>
        </section>
      )}
    </div>
  );
}

export function SavedResumeReport({ review }: { review: NonNullable<InterviewInsights["resume_review"]> }) {
  const raw = asRecord(review.raw_review);
  const resume = { review: asRecord(review), raw, atsScore: review.ats_score ?? raw.ats_score };
  const dimensions = asRecord(resume.raw.ats_dimensions);
  return (
    <div className="report-grid">
      <section className="report-card primary wide-card">
        <p className="eyebrow">ATS guidance and role alignment</p>
        <h2>{asText(resume.raw.score_label, "Resume match readiness")} {asText(resume.atsScore, "N/A")}/100</h2>
        <p>{asText(resume.raw.summary, "Resume review is available from interview preparation.")}</p>
        <p className="muted">Guidance confidence: {asText(resume.raw.score_confidence, "low")}. This is a transparent readiness estimate, not a prediction from a specific employer ATS.</p>
        <p><strong>Target role:</strong> {asText(resume.review.target_role, "Not specified")}</p>
        <p><strong>Role fit:</strong> {asText(resume.raw.job_fit, "Role alignment needs more evidence.")}</p>
        <div className="score-row">
          <Score label="Parseability" value={dimensions.parseability} suffix="/100" />
          <Score label="Role alignment" value={dimensions.role_alignment} suffix="/100" />
          <Score label="Impact evidence" value={dimensions.impact_evidence} suffix="/100" />
          <Score label="Presentation" value={dimensions.presentation} suffix="/100" />
        </div>
      </section>
      <section className="report-card">
        <p className="eyebrow">ATS matching</p>
        <InsightList title="Priority terms already evidenced" items={resume.raw.matched_keywords} limit={5} />
        <InsightList title="Priority terms to evidence where truthful" items={resume.raw.keyword_gaps} limit={5} />
        <p className="muted">{asText(resume.raw.ats_notes)}</p>
      </section>
      <section className="report-card wide-card">
        <p className="eyebrow">Parser compatibility and requirement evidence</p>
        <AtsChecks title="Parser checks" items={resume.raw.parseability_checks} kind="parser" />
        <AtsChecks title="Job requirement match" items={resume.raw.requirements_match} kind="requirement" />
      </section>
      <section className="report-card">
        <p className="eyebrow">Resume quality</p>
        <p><strong>Overall quality:</strong> {asText(resume.raw.overall_resume_quality, "Guidance unavailable")}</p>
        <InsightList title="Resume strengths" items={resume.raw.strengths} />
        <InsightList title="Claims to prepare for" items={resume.raw.interview_resume_risks} />
      </section>
      <section className="report-card wide-card">
        <p className="eyebrow">Concrete edits before applying</p>
        <InsightList title="Do these first" items={resume.raw.top_priorities} limit={6} />
        <SectionFeedback items={resume.raw.section_feedback} />
        <ResumeActions items={resume.raw.action_items} />
        <div className="resume-action-grid">
          <InsightList title="Add" items={resume.raw.what_to_add} />
          <InsightList title="Remove" items={resume.raw.what_to_remove} />
          <InsightList title="Shorten" items={resume.raw.what_to_shorten} />
        </div>
        <InsightList title="Priority suggestions" items={resume.raw.suggestions} />
        <RewriteExamples items={resume.raw.rewrite_examples} />
      </section>
    </div>
  );
}

function DsaAttempts({ attempts }: { attempts: Array<Record<string, unknown>> }) {
  return <section className="report-card wide-card"><p className="eyebrow">DSA attempts</p><div className="attempt-table">{attempts.map((attempt, index) => <div className="attempt-row" key={index}><strong>{String(attempt.question_title || "Coding problem")}</strong><span>{String(attempt.language || "python")}</span><span>Runs {String(attempt.run_count ?? 0)}</span><span>Submits {String(attempt.submit_count ?? 0)}</span><em>{String(attempt.status || "active")}</em></div>)}</div></section>;
}

function resumeData(insights: InterviewInsights) {
  const review = asRecord(insights.resume_review);
  const raw = asRecord(review.raw_review);
  return { review, raw, atsScore: review.ats_score ?? raw.ats_score };
}

function asRecord(value: unknown): Record<string, unknown> { return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {}; }
function asRecordList(value: unknown): Array<Record<string, unknown>> { return Array.isArray(value) ? value.map(asRecord).filter((item) => Object.keys(item).length > 0) : []; }
function asText(value: unknown, fallback = ""): string { if (typeof value === "string") return value; if (typeof value === "number" || typeof value === "boolean") return String(value); if (Array.isArray(value)) return value.map((item) => asText(item)).filter(Boolean).join(", "); return fallback; }
function asTextList(value: unknown): string[] { return Array.isArray(value) ? value.map((item) => asText(item)).filter(Boolean) : typeof value === "string" && value.trim() ? [value] : []; }

function Score({ label, value, suffix = "/10" }: { label: string; value: unknown; suffix?: string }) { const display = typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(1)}${suffix}` : "Evidence limited"; return <div className="score-card"><span>{label}</span><strong>{display}</strong></div>; }
function MetricScore({ label, value, detail }: { label: string; value: unknown; detail: Record<string, unknown> }) { return <div className="metric-score"><Score label={label} value={value} /><p>{asText(detail.reason, "Evidence was limited for this metric.")}</p>{asTextList(detail.evidence).map((item, index) => <small key={index}>{item}</small>)}</div>; }
function InsightList({ title, items, limit }: { title: string; items?: unknown; limit?: number }) { const normalized = asTextList(items).slice(0, limit); if (!normalized.length) return null; return <div className="insight-list"><strong>{title}</strong>{normalized.map((item, index) => <p key={`${title}-${index}`}>{item}</p>)}</div>; }
function RewriteExamples({ items }: { items?: unknown }) { const normalized = asRecordList(items); if (!normalized.length) return null; return <div className="breakdown-list"><strong>Rewrite examples</strong>{normalized.map((item, index) => <article key={index}><span>{asText(item.before)}</span><p>{asText(item.after, "Rewrite suggestion saved.")}</p></article>)}</div>; }
function ResumeActions({ items }: { items?: unknown }) { const normalized = asRecordList(items); if (!normalized.length) return null; return <div className="breakdown-list"><strong>Prioritized edit instructions</strong>{normalized.map((item, index) => <article key={index}><span>{asText(item.priority, "medium").toUpperCase()} · {asText(item.action, "update").toUpperCase()} · {asText(item.section, "Resume")}</span>{asText(item.current_text) && <small>Current: {asText(item.current_text)}</small>}<p>{asText(item.recommended_text, "Update this section with stronger role evidence.")}</p>{asText(item.reason) && <small>Why: {asText(item.reason)}</small>}</article>)}</div>; }
function AtsChecks({ title, items, kind }: { title: string; items?: unknown; kind: "parser" | "requirement" }) { const normalized = asRecordList(items); if (!normalized.length) return <p className="muted">{title}: no structured checks were returned.</p>; return <div className="breakdown-list"><strong>{title}</strong>{normalized.map((item, index) => <article key={index}><span>{asText(kind === "parser" ? item.check : item.requirement, `Check ${index + 1}`)}</span><p>{asText(item.status, "manual_check").replaceAll("_", " ")} {kind === "requirement" && asText(item.importance) ? `· ${asText(item.importance).replaceAll("_", " ")}` : ""}</p><small>{asText(kind === "parser" ? item.evidence : item.resume_evidence, "No supporting evidence was provided.")}</small></article>)}</div>; }
function AnswerReviews({ items }: { items?: unknown }) { const normalized = asRecordList(items); if (!normalized.length) return <p className="muted">Detailed answer examples were not available in this report. Regenerate after a completed interview with sufficient transcript evidence.</p>; return <div className="breakdown-list">{normalized.map((item, index) => <article key={index}><span>{asText(item.evidence_ref, `Answer ${index + 1}`)} · {asText(item.assessment, "mixed").replaceAll("_", " ")}</span><strong>{asText(item.question, "Interview question")}</strong>{asText(item.candidate_answer_excerpt) && <p>“{asText(item.candidate_answer_excerpt)}”</p>}<InsightList title="What was good" items={item.what_was_good} /><p><strong>Mistake or gap:</strong> {asText(item.mistake_or_gap, "No specific issue recorded.")}</p>{asText(item.why_it_matters) && <small>Why it matters: {asText(item.why_it_matters)}</small>}<p><strong>Stronger answer example:</strong> {asText(item.improved_answer, "Use a direct claim, supporting example, result, and relevant trade-off.")}</p></article>)}</div>; }
function TopImprovements({ items }: { items?: unknown }) { const normalized = asRecordList(items); if (!normalized.length) return <p className="muted">No prioritized improvement plan was returned.</p>; return <div className="breakdown-list">{normalized.map((item, index) => <article key={index}><span>{asText(item.priority, "medium").toUpperCase()} · {asText(item.area, `Priority ${index + 1}`)}</span><p>{asText(item.action, "Practice this area with a structured example.")}</p>{asText(item.evidence_ref) && <small>Evidence: {asText(item.evidence_ref)}</small>}{asText(item.success_criteria) && <small>Success looks like: {asText(item.success_criteria)}</small>}</article>)}</div>; }
function SectionFeedback({ items }: { items?: unknown }) { const normalized = asRecordList(items); if (!normalized.length) return null; return <div className="breakdown-list"><strong>Section-by-section review</strong>{normalized.map((item, index) => <article key={index}><span>{asText(item.priority, "medium").toUpperCase()} · {asText(item.section, `Section ${index + 1}`)} · {asText(item.status, "review").replaceAll("_", " ")}</span>{asText(item.what_works) && <p><strong>Good:</strong> {asText(item.what_works)}</p>}<InsightList title="Problems" items={item.problems} /><InsightList title="Edit this" items={item.edits} /></article>)}</div>; }
function Breakdown({ title, items }: { title: string; items?: unknown }) { const normalized = asRecordList(items); if (!normalized.length) return <p className="muted">{title}: evidence was not captured for this session.</p>; return <div className="breakdown-list"><strong>{title}</strong>{normalized.map((item, index) => <article key={index}><span>{asText(item.round_name || item.topic, `Item ${index + 1}`)}</span><p>{asText(item.reasoning || item.readiness || item.summary, "Analysis saved.")}</p>{item.score !== undefined && item.score !== null && <small>Score: {asText(item.score)}</small>}<InsightList title="Strengths" items={item.strengths} /><InsightList title="Weaknesses" items={item.weaknesses} /><InsightList title="Improvement plan" items={item.improvement_plan} /></article>)}</div>; }
function humanizeStatus(value: string): string { return value.split("_").map((part) => part.charAt(0).toUpperCase() + part.slice(1)).join(" "); }
