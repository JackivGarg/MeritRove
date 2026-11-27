import { useEffect, useMemo, useState } from "react";
import { ArrowRight, Building2 } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/client";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "../components/StateBlock";
import type { CompanyCatalog, CompanyItem, CompanyPreview, PrepareDraft, RoleOption } from "../types";

export function CompanyModePage({ onStartDraft }: { onStartDraft: (draft: PrepareDraft) => void }) {
  const { token } = useAuth();
  const [catalog, setCatalog] = useState<CompanyCatalog | null>(null);
  const [selected, setSelected] = useState<CompanyItem | null>(null);
  const [roleKey, setRoleKey] = useState("");
  const [preview, setPreview] = useState<CompanyPreview | null>(null);
  const [isLoading, setLoading] = useState(true);
  const [isPreviewLoading, setPreviewLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api.companyCatalog(token)
      .then((data) => {
        setCatalog(data);
        setSelected(data.companies[0] || null);
      })
      .catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load company mode"))
      .finally(() => setLoading(false));
  }, [token]);

  useEffect(() => {
    if (!token || !selected) return;
    setPreviewLoading(true);
    api.companyPreview(token, selected.company, roleKey || undefined)
      .then(setPreview)
      .catch(() => setPreview(null))
      .finally(() => setPreviewLoading(false));
  }, [token, selected, roleKey]);

  const roles = useMemo<RoleOption[]>(() => catalog?.roles || [], [catalog]);

  function start() {
    if (!selected) return;
    onStartDraft({
      mode: "company",
      interviewType: "company",
      title: `${selected.display_name} Roundwise Interview`,
      companyName: selected.company,
      roleKey: roleKey || undefined,
      targetRole: roles.find((role) => role.role_key === roleKey)?.label || undefined
    });
  }

  return (
    <section className="page-grid">
      <div className="page-hero slim">
        <p className="eyebrow">Company Mode</p>
        <h1>Round-wise prep with company expectations built in.</h1>
        <p>Pick a company, optionally choose a role focus, then run a guided interview with DSA, technical, and behavioral rounds.</p>
        <div className="hero-micro-row compact">
          <span>Round prompts</span>
          <span>Company style</span>
          <span>Resume-aware feedback</span>
        </div>
      </div>

      {isLoading && <LoadingBlock label="Loading company modes..." />}
      {error && <ErrorBlock message={error} />}
      {!isLoading && !error && !catalog && <EmptyBlock title="No company modes available" />}

      {catalog && (
        <div className="split-surface">
          <aside className="selector-list">
            <div className="hover-note">
              <strong>How to use this</strong>
              <span>Prepare your resume, pick a role, and speak as if this is the real round loop. The report will separate round-wise strengths and weak spots.</span>
            </div>
            {catalog.companies.map((company) => (
              <button
                key={company.company}
                className={`selector-card ${selected?.company === company.company ? "selected" : ""}`}
                onClick={() => setSelected(company)}
              >
                <Building2 size={18} />
                <span>
                  <strong>{company.display_name}</strong>
                  <small>{company.round_count} rounds configured</small>
                </span>
                <em>{company.style || "guided"}</em>
              </button>
            ))}
          </aside>

          <section className="detail-panel">
            {!selected ? (
              <>
                <p className="eyebrow">No company selected</p>
                <h2>Choose a company to preview the round plan.</h2>
                <p>Company mode uses configured round prompts, evaluator focus, and DSA metadata. It is best when you want a high-signal rehearsal before a real company process.</p>
              </>
            ) : (
              <>
                <div className="panel-header">
                  <div>
                    <p className="eyebrow">{selected.company}</p>
                    <h2>{selected.display_name} interview loop</h2>
                  </div>
                  <button className="dark-button" onClick={start}>Start Roundwise Interview <ArrowRight size={16} /></button>
                </div>

                <label className="field-row">
                  Role focus
                  <select value={roleKey} onChange={(event) => setRoleKey(event.target.value)}>
                    <option value="">General company interview</option>
                    {roles.map((role) => (
                      <option key={role.role_key} value={role.role_key}>{role.label}</option>
                    ))}
                  </select>
                </label>

                {isPreviewLoading && <LoadingBlock label="Loading round preview..." />}
                {!isPreviewLoading && (
                  <>
                    <p>{preview?.style || "This company mode is optimized around structured rounds, real-time interviewer behavior, and post-interview round analysis."}</p>
                    <div className="round-list">
                      {(preview?.rounds || []).map((round, index) => (
                        <div className="round-row" key={`${round.round_name}-${index}`}>
                          <span>{index + 1}</span>
                          <div>
                    <strong>{round.round_name || round.topic}</strong>
                    <small>{round.round_type || "round"} | {round.evaluation_focus || "Evaluation focus configured"}</small>
                    {round.difficulty && <em className="round-difficulty">{round.difficulty}</em>}
                  </div>
                </div>
                      ))}
                    </div>
                    <div className="guide-box">
                      <strong>How this interview will run</strong>
                      <p>Upload your resume, start the voice session, and follow the interviewer. DSA rounds open a coding workspace automatically; technical and behavioral rounds stay conversational.</p>
                    </div>
                  </>
                )}
              </>
            )}
          </section>
        </div>
      )}
    </section>
  );
}
