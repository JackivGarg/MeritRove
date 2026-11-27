import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "../../components/StateBlock";
import { PanelErrorBoundary } from "../../components/PanelErrorBoundary";
import type { ResumeReviewDetail, ResumeReviewHistoryItem } from "../../types";
import { SavedResumeReport } from "./ReportPanel";

export function ResumeReportArchive() {
  const { token } = useAuth();
  const [history, setHistory] = useState<ResumeReviewHistoryItem[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ResumeReviewDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");
  const [detailError, setDetailError] = useState("");

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    api.resumeReviewHistory(token).then(({ reviews }) => {
      if (cancelled) return;
      setHistory(reviews);
      setSelectedId(reviews[0]?.id ?? null);
    }).catch((exc) => {
      if (!cancelled) setError(exc instanceof Error ? exc.message : "Could not load resume reports");
    }).finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [token]);

  useEffect(() => {
    if (!token || selectedId === null) return;
    let cancelled = false;
    setDetailLoading(true);
    setDetail(null);
    setDetailError("");
    api.resumeReviewDetail(token, selectedId).then((value) => {
      if (!cancelled) setDetail(value);
    }).catch((exc) => {
      if (!cancelled) setDetailError(exc instanceof Error ? exc.message : "Could not open this report");
    }).finally(() => { if (!cancelled) setDetailLoading(false); });
    return () => { cancelled = true; };
  }, [token, selectedId]);

  if (loading) return <LoadingBlock label="Loading resume reports..." />;
  if (error) return <ErrorBlock message={error} />;
  if (!history.length) return <EmptyBlock title="No resume reports yet" body="Review your resume from Career to save your first report." />;

  return <div className="split-surface">
    <aside className="selector-list" aria-label="Saved resume reports">
      {history.map((item) => <button key={item.id} className={`selector-card ${selectedId === item.id ? "selected" : ""}`} aria-pressed={selectedId === item.id} onClick={() => setSelectedId(item.id)}>
        <span><strong>{item.target_role || "General resume review"}</strong><small>{new Date(item.created_at).toLocaleDateString()} · {item.standalone ? "Standalone review" : "Interview-linked"}</small><small>Resume score: {Math.round(item.ats_score)}/100</small></span>
      </button>)}
    </aside>
    <section className="detail-panel report-detail" aria-label="Selected resume report">
      {detailLoading && <LoadingBlock label="Opening resume report..." />}
      {detailError && <ErrorBlock message={detailError} />}
      {!detailLoading && detail && <PanelErrorBoundary title="This saved resume report could not be displayed."><SavedResumeReport review={{ ats_score: detail.ats_score, target_role: detail.target_role, extracted: detail.extracted, suggestions: detail.suggestions, raw_review: detail.review, created_at: detail.created_at }} /></PanelErrorBoundary>}
    </section>
  </div>;
}
