import { useEffect, useState } from "react";
import { Mic, PhoneOff, RefreshCw } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { CodingWorkspace } from "../components/CodingWorkspace";
import { PanelErrorBoundary } from "../components/PanelErrorBoundary";
import { api } from "../api/client";
import { navigate } from "../router";
import type { ActiveInterview } from "../App";
import type { InterviewInsights } from "../types";
import { PostInterviewSummary, type ReportView } from "../features/reports/ReportPanel";
import { useInterviewSocket } from "../hooks/useInterviewSocket";

interface LiveInterviewPageProps {
  activeInterview: ActiveInterview | null;
  setActiveInterview: (value: ActiveInterview | null) => void;
}

export function LiveInterviewPage({ activeInterview, setActiveInterview }: LiveInterviewPageProps) {
  const { token } = useAuth();
  const sessionId = activeInterview?.prepared?.interview_session_id;
  const socket = useInterviewSocket(sessionId, token);
  const [insights, setInsights] = useState<InterviewInsights | null>(null);
  const [isFinalizing, setFinalizing] = useState(false);
  const [reportError, setReportError] = useState("");
  const [deliveryCoaching, setDeliveryCoaching] = useState(false);
  const [cloudAudio, setCloudAudio] = useState(false);
  const [confidenceOptIn, setConfidenceOptIn] = useState(false);
  const [confidenceBefore, setConfidenceBefore] = useState(3);
  const [confidenceAfter, setConfidenceAfter] = useState(3);
  const [confidenceSaved, setConfidenceSaved] = useState(false);
  const preparedTopics = Array.isArray(activeInterview?.prepared?.question_file?.topics)
    ? activeInterview.prepared.question_file.topics as Array<Record<string, unknown>>
    : [];

  useEffect(() => {
    if (socket.isComplete && sessionId) {
      finalize();
    }
  }, [socket.isComplete, sessionId]);

  if (!activeInterview?.prepared || !sessionId) {
    return (
      <section className="page-grid">
        <div className="panel centered">
          <p className="eyebrow">Interview not prepared</p>
          <h1>Prepare your interview first.</h1>
          <button className="dark-button" onClick={() => navigate("prepare")}>Go to preparation</button>
        </div>
      </section>
    );
  }

  async function finalize() {
    if (!token || !sessionId) return;
    setReportError("");
    setFinalizing(true);
    try {
      const result = await api.finalize(token, sessionId);
      setInsights(result);
      if (result.finalize?.status !== "generated") {
        setReportError(result.finalize?.message || "A scored report is not ready yet.");
      }
    } catch (exc) {
      setReportError(exc instanceof Error ? exc.message : "Could not generate report");
    } finally {
      setFinalizing(false);
    }
  }

  async function endAndFinalize() {
    socket.stop();
    window.setTimeout(() => {
      finalize();
    }, 600);
  }

  function openDetailedReport(view: ReportView) {
    if (!sessionId) return;
    sessionStorage.setItem("interviewer.reportFocus", JSON.stringify({ sessionId, view }));
    navigate("reports");
  }

  return (
    <section className="interview-room">
      <div className="interview-header">
        <div>
          <p className="eyebrow">{activeInterview.draft.interviewType}</p>
          <h1>{activeInterview.draft.title}</h1>
          <p>{socket.status.message}</p>
          {socket.remainingSeconds !== null && socket.isConnected && <span className="saving-note">{Math.floor(socket.remainingSeconds / 60)}:{String(socket.remainingSeconds % 60).padStart(2, "0")} remaining in this portion</span>}
          {socket.wasRestored && <span className="saving-note">Recovered from the saved interview state</span>}
        </div>
        <div className="interview-controls">
          {!socket.isConnected && !socket.isComplete ? (
            <button className="dark-button" onClick={() => socket.start({ deliveryCoaching, cloudAudio, confidenceBefore: confidenceOptIn ? confidenceBefore : undefined })}><Mic size={16} /> Start Interview</button>
          ) : socket.isConnected ? (
            <button className="danger-button" onClick={endAndFinalize}><PhoneOff size={16} /> End Interview</button>
          ) : null}
          <button className="ghost-button" disabled={isFinalizing || socket.isConnected} onClick={finalize}><RefreshCw size={16} /> {socket.isConnected ? "End interview first" : "Generate report"}</button>
        </div>
      </div>

      {socket.error && <div className="form-error">{socket.error}</div>}
      {socket.serviceWarning && <div className="guide-box" role="status">{socket.serviceWarning}</div>}

      {!socket.isConnected && socket.messages.length === 0 && (
        <div className="guide-box">
          <label><input type="checkbox" checked={cloudAudio} onChange={e => setCloudAudio(e.target.checked)} /> Allow live cloud speech recognition when configured</label>
          <p>Your microphone audio is processed live by the speech provider; this app does not save recordings. Local recognition remains available without this permission. Provider retention policies apply; cloud recognition requests opt out of model improvement.</p>
          <label><input type="checkbox" checked={deliveryCoaching} onChange={e => setDeliveryCoaching(e.target.checked)} /> Optional speaking-delivery coaching</label>
          <p>Retains derived pace, pause and answer-length measurements only, not your audio. These never affect technical scores.</p>
          <label><input type="checkbox" checked={confidenceOptIn} onChange={e => setConfidenceOptIn(e.target.checked)} /> Optional self-reported confidence check-in</label>
          {confidenceOptIn && <label>Before this interview (1–5): <select value={confidenceBefore} onChange={e => setConfidenceBefore(Number(e.target.value))}>{[1, 2, 3, 4, 5].map(v => <option key={v} value={v}>{v}</option>)}</select></label>}
        </div>
      )}

      <CodingWorkspace
        dsa={socket.dsa}
        onSnapshot={socket.sendCodeSnapshot}
        onRun={socket.runCode}
        onSubmit={socket.submitCode}
        onDone={socket.finishDsa}
      />

      <div className="interview-grid">
        <section className="transcript-panel">
          <div className="panel-header compact">
            <div>
              <p className="eyebrow">Live transcript</p>
              <h2>Interview conversation</h2>
            </div>
            <span className={`status-dot ${socket.status.state}`}>{socket.status.state}</span>
          </div>
          <div className="transcript-list">
            {socket.partialTranscript && <p className="muted" aria-live="polite">Hearing: {socket.partialTranscript}</p>}
            {socket.messages.length === 0 ? (
              <p className="muted">The interviewer will appear here once the session starts.</p>
            ) : socket.messages.map((message, index) => (
              <article className={`transcript-message ${message.role}`} key={`${message.role}-${index}`}>
                <span>{message.role}</span>
                <p>{message.text}</p>
              </article>
            ))}
          </div>
        </section>

        <aside className="live-side-panel">
          {activeInterview.draft.interviewType === "company" && preparedTopics.length > 0 && (
            <div className="side-card">
              <p className="eyebrow">Company round order</p>
              {preparedTopics.map((topic, index) => (
                <p key={String(topic.round_key || topic.topic || index)}>
                  {index < socket.currentRoundIndex ? "✓" : index === socket.currentRoundIndex ? "→" : "○"}{" "}
                  {String(topic.topic || topic.round_name || `Round ${index + 1}`)}
                </p>
              ))}
            </div>
          )}
          <div className="side-card">
            <p className="eyebrow">Resume review</p>
            <h3>ATS {activeInterview.prepared.resume_review?.ats_score ?? "N/A"}</h3>
            <p>{activeInterview.prepared.resume_review?.summary || "Resume insights are saved for the final report."}</p>
          </div>
          <div className="side-card">
            <p className="eyebrow">Data capture</p>
            <p>Transcript, DSA snapshots, mode switches, and observer insights are being written to backend tables while the main interview keeps running.</p>
          </div>
        </aside>
      </div>

      <section className="post-interview">
        {confidenceOptIn && !socket.isConnected && socket.messages.length > 0 && (
          <div className="guide-box">
            <label>How confident do you feel now (1–5)? <select value={confidenceAfter} onChange={e => { setConfidenceAfter(Number(e.target.value)); setConfidenceSaved(false); }}>{[1, 2, 3, 4, 5].map(v => <option key={v} value={v}>{v}</option>)}</select></label>
            <button className="ghost-button" disabled={confidenceSaved || isFinalizing} onClick={async () => {
              if (!token) return;
              try { await api.saveInterviewConfidence(token, sessionId, confidenceAfter); setConfidenceSaved(true); setInsights(await api.insights(token, sessionId)); }
              catch (exc) { setReportError(exc instanceof Error ? exc.message : "Could not save check-in"); }
            }}>{confidenceSaved ? "Check-in saved" : "Save check-in"}</button>
            <p>Self-reported confidence is separate from interview performance.</p>
          </div>
        )}
        <div className="panel-header">
          <div>
            <p className="eyebrow">After interview</p>
            <h2>Report and coaching chat</h2>
          </div>
          {isFinalizing && <span className="saving-note">Generating report, usually 10-15 seconds...</span>}
        </div>
        {reportError && <div className="form-error">{reportError}</div>}
        {insights ? (
          <PanelErrorBoundary title="Report panel hit a rendering issue. Refreshing the report should recover it.">
            <PostInterviewSummary insights={insights} onOpenDetailed={openDetailedReport} />
          </PanelErrorBoundary>
        ) : (
          <div className="guide-box">
            <strong>Report will unlock here</strong>
            <p>End the session or click Generate report. The backend will use saved transcript/events, DSA snapshots, resume review, and behavior observations.</p>
          </div>
        )}
      </section>

      <button
        className="ghost-button"
        onClick={() => {
          setActiveInterview(null);
          navigate("home");
        }}
      >
        Back to dashboard
      </button>
    </section>
  );
}
