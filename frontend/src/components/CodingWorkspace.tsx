import { useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, Clock, LoaderCircle, Play, Send } from "lucide-react";
import type { CodeSnapshot, DsaWorkspaceState } from "../hooks/useInterviewSocket";

interface CodingWorkspaceProps {
  dsa: DsaWorkspaceState;
  onSnapshot: (snapshot: CodeSnapshot) => void;
  onRun: (snapshot: CodeSnapshot) => void;
  onSubmit: (snapshot: CodeSnapshot) => void;
  onDone: (snapshot: CodeSnapshot) => void;
}

export function CodingWorkspace({ dsa, onSnapshot, onRun, onSubmit, onDone }: CodingWorkspaceProps) {
  const [language, setLanguage] = useState("python");
  const [code, setCode] = useState(starter("python", dsa.question?.starter_code));
  const [explanation, setExplanation] = useState("");
  const [secondsRemaining, setSecondsRemaining] = useState(dsa.durationMinutes * 60);
  const [lastSavedAt, setLastSavedAt] = useState<string | null>(null);
  const [pendingAction, setPendingAction] = useState<"run" | "submit" | "done" | null>(null);

  const snapshot = useMemo(() => ({ code, language, explanation }), [code, language, explanation]);
  const snapshotRef = useRef(snapshot);

  useEffect(() => {
    snapshotRef.current = snapshot;
  }, [snapshot]);

  useEffect(() => {
    if (!dsa.active || !dsa.startedAt) return;
    setSecondsRemaining(dsa.durationMinutes * 60);
    const interval = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - dsa.startedAt!) / 1000);
      setSecondsRemaining(Math.max(0, dsa.durationMinutes * 60 - elapsed));
    }, 1000);
    return () => window.clearInterval(interval);
  }, [dsa.active, dsa.durationMinutes, dsa.startedAt]);

  useEffect(() => {
    if (!dsa.active) return;
    setCode(starter(language, dsa.question?.starter_code));
    setExplanation("");
    setLastSavedAt(null);
  }, [dsa.active, dsa.question?.question_id]);

  useEffect(() => {
    if (!dsa.lastReview?.action) return;
    setPendingAction(null);
  }, [dsa.lastReview]);

  useEffect(() => {
    if (!dsa.active) return;
    const interval = window.setInterval(() => {
      onSnapshot(snapshotRef.current);
      setLastSavedAt(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
    }, 30_000);
    return () => window.clearInterval(interval);
  }, [dsa.active, onSnapshot]);

  function changeLanguage(nextLanguage: string) {
    setLanguage(nextLanguage);
    setCode(starter(nextLanguage, dsa.question?.starter_code));
  }

  const minutes = Math.floor(secondsRemaining / 60).toString().padStart(2, "0");
  const seconds = (secondsRemaining % 60).toString().padStart(2, "0");
  const progress = 100 - (secondsRemaining / Math.max(1, dsa.durationMinutes * 60)) * 100;
  const reviewTone = dsa.lastReview?.all_passed
    ? "passed"
    : ["progress_review", "snapshot_saved"].includes(dsa.lastReview?.status || "")
      ? "neutral"
      : "failed";
  // A passing sample run is deliberately not terminal. Only a successful Submit
  // starts the final interviewer discussion and locks code execution controls.
  const finalSubmissionPassed = dsa.lastReview?.all_passed === true
    && dsa.lastReview?.action === "submit"
    && dsa.lastReview?.final_submission === true;

  function runAction(action: "run" | "submit" | "done") {
    if (pendingAction || finalSubmissionPassed) return;
    setPendingAction(action);
    if (action === "run") onRun(snapshot);
    if (action === "submit") onSubmit(snapshot);
    if (action === "done") onDone(snapshot);
  }

  if (!dsa.active) return null;

  return (
    <section className="coding-workspace">
      <div className="problem-pane">
        <div className="coding-topline">
          <span>{dsa.question?.difficulty || "DSA"}</span>
          <span>{dsa.question?.question_id ? `ID ${dsa.question.question_id}` : "Interview problem"}</span>
        </div>
        <h2>{dsa.question?.title || "Coding Problem"}</h2>
        {Boolean(dsa.question?.topics?.length) && (
          <div className="topic-chip-row">
            {dsa.question?.topics?.map((topic) => <span key={topic}>{topic}</span>)}
          </div>
        )}
        {dsa.question?.signature && <pre className="problem-signature">{dsa.question.signature}</pre>}
        <div className="problem-content">{dsa.question?.content || "The interviewer will introduce the problem. Clarify requirements before coding."}</div>
        {Boolean(dsa.question?.examples?.length) && (
          <div className="problem-section">
            <strong>Examples</strong>
            {dsa.question?.examples?.map((example, index) => (
              <article key={index} className="sample-case-card">
                <div><b>Input</b><code>{example.input}</code></div>
                <div><b>Output</b><code>{example.output}</code></div>
                {example.explanation && <p>{example.explanation}</p>}
              </article>
            ))}
          </div>
        )}
        {Boolean(dsa.question?.visible_test_cases?.length) && (
          <div className="problem-section">
            <strong>Sample tests used by Run</strong>
            {dsa.question?.visible_test_cases?.slice(0, 3).map((testCase, index) => (
              <article key={index} className="sample-case-card compact">
                <div><b>Parameters</b><code>{formatCase(testCase.input ?? testCase.args)}</code></div>
                <div><b>Expected</b><code>{formatCase(testCase.expected)}</code></div>
              </article>
            ))}
          </div>
        )}
        {Boolean(dsa.question?.constraints?.length) && (
          <div className="problem-section">
            <strong>Constraints</strong>
            <ul className="constraint-list">
              {dsa.question?.constraints?.map((constraint) => <li key={constraint}>{constraint}</li>)}
            </ul>
          </div>
        )}
        {dsa.question?.followup && <div className="guide-box dark"><strong>Follow-up</strong><p>{dsa.question.followup}</p></div>}
      </div>

      <div className="editor-pane">
        <div className="editor-toolbar">
          <select value={language} onChange={(event) => changeLanguage(event.target.value)}>
            <option value="python">Python</option>
            <option value="java">Java</option>
          </select>
          <div className="timer-chip"><Clock size={16} /> {minutes}:{seconds}</div>
        </div>
        <div className="timer-track"><span style={{ width: `${Math.min(100, Math.max(0, progress))}%` }} /></div>
        <textarea className="code-editor" value={code} onChange={(event) => setCode(event.target.value)} spellCheck={false} />
        <textarea className="explanation-editor" value={explanation} onChange={(event) => setExplanation(event.target.value)} placeholder="Approach notes, tradeoffs, edge cases..." />
        <div className="editor-actions">
          <button
            className={`ghost-button code-action ${pendingAction === "run" ? "is-pending" : ""}`}
            onClick={() => runAction("run")}
            disabled={Boolean(pendingAction) || finalSubmissionPassed}
          >
            {pendingAction === "run" ? <LoaderCircle className="button-spinner" size={16} /> : <Play size={16} />}
            {pendingAction === "run" ? "Running samples..." : "Run samples"}
          </button>
          <button
            className={`dark-button code-action ${pendingAction === "submit" ? "is-pending" : ""}`}
            onClick={() => runAction("submit")}
            disabled={Boolean(pendingAction) || finalSubmissionPassed}
          >
            {pendingAction === "submit" ? <LoaderCircle className="button-spinner" size={16} /> : <Send size={16} />}
            {pendingAction === "submit" ? "Submitting..." : "Submit"}
          </button>
          <button
            className="dark-button"
            onClick={() => runAction("done")}
            disabled={Boolean(pendingAction) || finalSubmissionPassed}
          >
            {pendingAction === "done" ? <LoaderCircle className="button-spinner" size={16} /> : <CheckCircle2 size={16} />}
            {pendingAction === "done" ? "Finishing..." : "Done"}
          </button>
        </div>
        {finalSubmissionPassed && <p className="post-submit-note">All tests passed. The interviewer is wrapping up the final discussion.</p>}
        {dsa.lastReview && (
          <div className={`execution-result ${reviewTone}`}>
            <div>
              <strong>{dsa.lastReview.all_passed ? "All green" : labelForStatus(dsa.lastReview.status)}</strong>
              <p>{dsa.lastReview.message || "Execution result received."}</p>
            </div>
            {typeof dsa.lastReview.submit_count === "number" && (
              <span>{dsa.lastReview.submit_count}/{dsa.lastReview.submit_limit || dsa.submitLimit} submits</span>
            )}
            {Array.isArray(dsa.lastReview.results) && dsa.lastReview.results.length > 0 && (
              <div className="case-list">
                {dsa.lastReview.results.slice(0, 5).map((item, index) => (
                  <article key={index} className={item.passed ? "case-pass" : "case-fail"}>
                    <b>{String(item.name || `Case ${index + 1}`)}</b>
                    <small>{item.passed ? "passed" : "failed"}</small>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}
        <div className="snapshot-status">
          {lastSavedAt ? `Progress heartbeat saved at ${lastSavedAt}` : "Progress heartbeat saves code to the backend every 30 seconds."}
        </div>
      </div>
    </section>
  );
}

function starter(language: string, starterCode?: Record<string, string>) {
  const configured = starterCode?.[language];
  if (configured) return configured;
  if (language === "java") {
    return "class Solution {\n    public int[] solve() {\n        return new int[]{};\n    }\n}";
  }
  return "class Solution:\n    def solve(self):\n        pass";
}

function formatCase(value: unknown) {
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function labelForStatus(status?: string) {
  if (status === "wrong_answer") return "Needs another pass";
  if (status === "compilation_error") return "Compilation error";
  if (status === "runtime_error") return "Runtime error";
  if (status === "timeout") return "Timed out";
  if (status === "submit_limit_reached") return "Submit limit reached";
  if (status === "snapshot_saved") return "Progress saved";
  return "Execution result";
}
