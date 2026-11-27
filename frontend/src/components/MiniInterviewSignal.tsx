import { Code2, FileText, Mic2, Sparkles } from "lucide-react";

export function MiniInterviewSignal() {
  return (
    <div className="mini-interview-signal" aria-label="Interview signal animation">
      <div className="signal-topline">
        <span>Live prep loop</span>
        <strong>Resume to Voice to Report</strong>
      </div>
      <div className="signal-stage">
        <div className="signal-node resume-node">
          <FileText size={15} />
          <small>Resume</small>
        </div>
        <div className="signal-core">
          <Sparkles size={17} />
          <span>AI</span>
        </div>
        <div className="signal-node voice-node">
          <Mic2 size={15} />
          <small>Voice</small>
        </div>
        <div className="signal-node code-node">
          <Code2 size={15} />
          <small>DSA</small>
        </div>
        <div className="signal-line one" />
        <div className="signal-line two" />
        <div className="signal-pulse" />
      </div>
      <div className="signal-metrics">
        <span><i /> Listening</span>
        <span><i /> Scoring</span>
        <span><i /> Coaching</span>
      </div>
    </div>
  );
}
