import { useEffect, useState } from "react";
import { ArrowRight, Lock } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/client";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "../components/StateBlock";
import type { InterviewTemplate, PrepareDraft } from "../types";

export function PredefinedPage({ onStartDraft }: { onStartDraft: (draft: PrepareDraft) => void }) {
  const { token } = useAuth();
  const [templates, setTemplates] = useState<InterviewTemplate[]>([]);
  const [selected, setSelected] = useState<InterviewTemplate | null>(null);
  const [isLoading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api.templates(token)
      .then((data) => {
        const nonCompany = data.filter((template) => template.interview_type !== "company");
        setTemplates(nonCompany);
        setSelected(nonCompany[0] || null);
      })
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load templates"))
      .finally(() => setLoading(false));
  }, [token]);

  function start(template: InterviewTemplate) {
    onStartDraft({
      mode: "predefined",
      interviewType: template.interview_type,
      title: template.title,
      templateKey: template.template_key,
      companyName: template.company || undefined,
      targetRole: template.role_label || template.title
    });
  }

  return (
    <section className="page-grid">
      <div className="page-hero slim">
        <p className="eyebrow">Predefined interviews</p>
        <h1>DB-backed templates for repeatable practice.</h1>
        <p>These profiles are controlled by the backend. When new active templates are added to the database, they appear here automatically.</p>
        <div className="hero-micro-row compact">
          <span>Controlled prompts</span>
          <span>Comparable attempts</span>
          <span>Lower-cost structure</span>
        </div>
      </div>

      {isLoading && <LoadingBlock label="Loading templates..." />}
      {error && <ErrorBlock message={error} />}
      {!isLoading && !error && templates.length === 0 && <EmptyBlock title="No predefined interviews yet" />}

      {templates.length > 0 && (
        <div className="split-surface">
          <aside className="selector-list">
            {templates.map((template) => (
              <button
                key={template.template_key}
                className={`selector-card ${selected?.template_key === template.template_key ? "selected" : ""}`}
                onClick={() => setSelected(template)}
              >
                <Lock size={17} />
                <span>
                  <strong>{template.title}</strong>
                  <small>{template.interview_type} | not editable</small>
                </span>
                <em>{template.topics?.length || 0} topics</em>
              </button>
            ))}
          </aside>

          {selected && (
            <section className="detail-panel">
              <div className="panel-header">
                <div>
                  <p className="eyebrow">{selected.interview_type}</p>
                  <h2>{selected.title}</h2>
                </div>
                <button className="dark-button" onClick={() => start(selected)}>Use Template <ArrowRight size={16} /></button>
              </div>
              <p>{selected.description || "A structured interview profile managed by the backend."}</p>
              <div className="topic-grid">
                {(selected.topics || []).map((topic) => (
                  <div className="topic-pill" key={topic.topic}>
                    <strong>{topic.topic}</strong>
                    <span>{topic.level || "standard"} | {topic.difficulty || "medium"}</span>
                  </div>
                ))}
              </div>
              <div className="guide-box">
                <strong>Best use</strong>
                <p>Use predefined interviews when you want consistent scoring, lower cost, and a focused report that can be compared across multiple attempts.</p>
              </div>
            </section>
          )}
        </div>
      )}
    </section>
  );
}
