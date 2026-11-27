import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/client";
import { PanelErrorBoundary } from "../components/PanelErrorBoundary";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "../components/StateBlock";
import { ReportPanel, type ReportView } from "../features/reports/ReportPanel";
import { PostInterviewChat } from "../features/reports/PostInterviewChat";
import { ResumeReportArchive } from "../features/reports/ResumeReportArchive";
import type { InterviewInsights, SessionSummary } from "../types";

export function ReportsPage() {
  const { token } = useAuth();
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [insights, setInsights] = useState<InterviewInsights | null>(null);
  const [isLoading, setLoading] = useState(true);
  const [isReportLoading, setReportLoading] = useState(false);
  const [error, setError] = useState("");
  const [reportError, setReportError] = useState("");
  const [initialView, setInitialView] = useState<ReportView>("interview");
  const [category, setCategory] = useState<ReportView>("interview");

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    api.sessions(token)
      .then((rows) => {
        if (cancelled) return;
        setSessions(rows);
        const savedFocus = readReportFocus();
        const savedSession = rows.find((row) => row.id === savedFocus?.sessionId);
        setSelectedId(savedSession?.id || rows[0]?.id || null);
        setInitialView(savedFocus?.view || "interview");
        sessionStorage.removeItem("interviewer.reportFocus");
      })
      .catch((exc) => { if (!cancelled) setError(exc instanceof Error ? exc.message : "Could not load reports"); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [token]);

  useEffect(() => {
    if (!token || !selectedId) return;
    let cancelled = false;
    setReportLoading(true);
    setReportError("");
    setInsights(null);
    api.insights(token, selectedId)
      .then((value) => { if (!cancelled) setInsights(value); })
      .catch((exc) => {
        if (cancelled) return;
        setInsights(null);
        setReportError(exc instanceof Error ? exc.message : "Could not load this report");
      })
      .finally(() => { if (!cancelled) setReportLoading(false); });
    return () => { cancelled = true; };
  }, [token, selectedId]);

  async function finalize() {
    if (!token || !selectedId) return;
    setReportLoading(true);
    setReportError("");
    try {
      const result = await api.finalize(token, selectedId, true);
      setInsights(result);
      if (!["generated", "already_generated"].includes(result.finalize?.status || "")) {
        setReportError(result.finalize?.message || "A scored report is not ready yet.");
      }
    } catch (exc) {
      setReportError(exc instanceof Error ? exc.message : "Could not generate report");
    } finally {
      setReportLoading(false);
    }
  }

  async function refreshResume() {
    if (!token || !selectedId) return;
    setReportLoading(true);
    setReportError("");
    try {
      setInsights(await api.refreshResumeReview(token, selectedId));
      setInitialView("resume");
    } catch (exc) {
      setReportError(exc instanceof Error ? exc.message : "Could not refresh resume guidance");
    } finally {
      setReportLoading(false);
    }
  }

  return (
    <section className="page-grid reports-page">
      <div className="page-hero slim">
        <p className="eyebrow">Reports</p>
        <h1>Your reports.</h1>
        <p>Revisit interview feedback, coding practice, and saved resume reviews in one place.</p>
      </div>
      <div className="report-tabs" role="group" aria-label="Report archive">
        <button aria-pressed={category === "interview"} className={category === "interview" ? "active" : ""} onClick={() => setCategory("interview")}>Interviews & coding</button>
        <button aria-pressed={category === "resume"} className={category === "resume" ? "active" : ""} onClick={() => setCategory("resume")}>Resume reviews</button>
      </div>
      {category === "resume" ? <ResumeReportArchive /> : <>
      {isLoading && <LoadingBlock label="Loading sessions..." />}
      {error && <ErrorBlock message={error} />}
      {!isLoading && sessions.length === 0 && <EmptyBlock title="No reports yet" body="Complete an interview to generate insights." />}

      {sessions.length > 0 && (
        <div className="split-surface">
          <aside className="selector-list">
            {sessions.map((session) => (
              <button
                key={session.id}
                className={`selector-card ${selectedId === session.id ? "selected" : ""}`}
                onClick={() => {
                  setSelectedId(session.id);
                  setInitialView("interview");
                }}
              >
                <span>
                  <strong>{session.title || `${session.interview_type} interview`}</strong>
                  <small>{session.status} | {session.company || session.target_role || "practice"}</small>
                  <small>Report: {(session.report_status || "not_generated").replaceAll("_", " ")}</small>
                </span>
              </button>
            ))}
          </aside>
          <section className="detail-panel report-detail">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Selected session</p>
                <h2>{insights?.session.title || "Interview report"}</h2>
              </div>
              <div className="interview-controls">
                <button className="ghost-button" disabled={isReportLoading} onClick={refreshResume}><RefreshCw size={16} /> Refresh resume guidance</button>
                <button className="ghost-button" disabled={isReportLoading} onClick={finalize}><RefreshCw size={16} /> Refresh interview report</button>
              </div>
            </div>
            {isReportLoading && <LoadingBlock label="Preparing report..." />}
            {reportError && <ErrorBlock message={reportError} />}
            {!isReportLoading && insights && (
              <PanelErrorBoundary title="This report could not render cleanly. Generate it again or try another session.">
                <ReportPanel insights={insights} initialView={initialView} />
                <PostInterviewChat sessionId={insights.session.id} />
              </PanelErrorBoundary>
            )}
          </section>
        </div>
      )}
      </>}
    </section>
  );
}

function readReportFocus(): { sessionId: number; view: ReportView } | null {
  try {
    const raw = sessionStorage.getItem("interviewer.reportFocus");
    if (!raw) return null;
    const value = JSON.parse(raw) as { sessionId?: unknown; view?: unknown };
    if (typeof value.sessionId !== "number" || (value.view !== "interview" && value.view !== "resume")) return null;
    return { sessionId: value.sessionId, view: value.view };
  } catch {
    return null;
  }
}
