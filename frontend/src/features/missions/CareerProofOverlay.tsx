import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, BadgeCheck, Eye, LoaderCircle, PanelsTopLeft, Save, X } from "lucide-react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import type { CareerProofCard } from "../../types";
import { ProofWorkshop } from "./ProofWorkshop";
import { CareerCardOverview } from "./CareerCardOverview";
import { DEFAULT_RESUME_LAYOUT, moveResumeItem, normalizeResumeLayout, placeRecordedEntry, resumeEntries, type ConnectedProofSources, type ResumeLayout } from "./proofResumeModel";
import "./CareerProofOverlay.css";
import "./ProofResume.css";

interface CareerProofOverlayProps { open: boolean; workId?: number | null; onClose: () => void; }

export function CareerProofOverlay({ open, workId, onClose }: CareerProofOverlayProps) {
  const { token, username } = useAuth();
  const [proof, setProof] = useState<CareerProofCard | null>(null);
  const [connected, setConnected] = useState<ConnectedProofSources>({});
  const [sourceLoading, setSourceLoading] = useState(false);
  const [sourceError, setSourceError] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [previewing, setPreviewing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [layout, setLayout] = useState<ResumeLayout>(() => structuredClone(DEFAULT_RESUME_LAYOUT));
  const [savedLayout, setSavedLayout] = useState<ResumeLayout>(() => structuredClone(DEFAULT_RESUME_LAYOUT));
  const [notice, setNotice] = useState("");
  const [confirmClose, setConfirmClose] = useState(false);
  const dialog = useRef<HTMLElement>(null);
  const layoutKey = useMemo(() => `interviewer.career-card.resume.v2.${encodeURIComponent(username || "candidate")}`, [username]);
  const entries = useMemo(() => proof ? resumeEntries(proof, layout, connected) : [], [proof, layout, connected]);
  const dirty = JSON.stringify(layout) !== JSON.stringify(savedLayout);

  useEffect(() => {
    if (!open || !token) return;
    let cancelled = false;
    setProof(null); setConnected({}); setLoading(true); setError(""); setSourceError(""); setEditing(false); setPreviewing(false); setNotice(""); setConfirmClose(false);
    try {
      const raw = localStorage.getItem(layoutKey);
      const value = normalizeResumeLayout(raw ? JSON.parse(raw) : null);
      setLayout(value); setSavedLayout(value);
    } catch {
      const value = structuredClone(DEFAULT_RESUME_LAYOUT);
      setLayout(value); setSavedLayout(value);
      setNotice("Saved arrangement could not be read. Your recorded achievements are still available.");
    }
    void api.careerProofCard(token, (fresh) => { if (!cancelled) setProof(fresh); }).then((value) => {
      if (cancelled) return;
      setProof(value);
      if (workId != null && value.proofs.some((item) => item.assignment_id === workId)) {
        const id = `work:${workId}`;
        setLayout((current) => ({
          ...current,
          hidden: current.hidden.filter((entryId) => entryId !== id),
          entryOrder: [id, ...current.entryOrder.filter((entryId) => entryId !== id)],
          placements: { ...current.placements, [id]: "work" },
        }));
        setEditing(true);
        setNotice("Your submitted work is in the draft. Save your card to keep it there.");
      }
    }).catch((reason) => {
      if (!cancelled) setError(reason instanceof Error ? reason.message : "Could not load your Career Card.");
    }).finally(() => { if (!cancelled) setLoading(false); });
    // Read existing snapshots in parallel. Never trigger external profile refreshes on card opening.
    setSourceLoading(true);
    void Promise.allSettled([
      api.gitHubReview(token).then((github) => { if (!cancelled) setConnected((current) => ({ ...current, github })); return github; }),
      api.leetCodeReview(token).then((leetcode) => { if (!cancelled) setConnected((current) => ({ ...current, leetcode })); return leetcode; }),
    ]).then(([github, leetcode]) => {
      if (cancelled) return;
      const failed = [github.status === "rejected" ? "GitHub" : "", leetcode.status === "rejected" ? "LeetCode" : ""].filter(Boolean);
      if (failed.length) setSourceError(`${failed.join(" and ")} recorded snapshots could not be loaded. Other achievements are still available; reopen the card to retry.`);
      setSourceLoading(false);
    });
    return () => { cancelled = true; };
  }, [layoutKey, open, token, username, workId]);

  useEffect(() => {
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    const previousFocus = document.activeElement as HTMLElement | null;
    document.body.style.overflow = "hidden"; dialog.current?.focus();
    return () => { document.body.style.overflow = previousOverflow; previousFocus?.focus(); };
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !saving) { event.preventDefault(); if (editing && dirty) setConfirmClose(true); else onClose(); }
      if (event.key !== "Tab" || !dialog.current) return;
      const elements = Array.from(dialog.current.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), [tabindex="0"]')).filter((item) => item.getClientRects().length > 0);
      const first = elements[0], last = elements[elements.length - 1];
      if (!first) { event.preventDefault(); return; }
      if (event.shiftKey && (document.activeElement === first || document.activeElement === dialog.current)) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && (document.activeElement === last || document.activeElement === dialog.current)) { event.preventDefault(); first.focus(); }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [dirty, editing, onClose, open, saving]);

  function cancelEditing() { setLayout(savedLayout); setEditing(false); setPreviewing(false); setError(""); setNotice(""); setConfirmClose(false); }
  function requestClose() { if (!saving) { if (editing && dirty) setConfirmClose(true); else onClose(); } }
  function saveCard() {
    setSaving(true); setError("");
    try {
      const normalized = normalizeResumeLayout(layout);
      const previous = localStorage.getItem(layoutKey);
      if (previous) {
        // Preserve the previous free-form draft, but never treat it as recorded evidence.
        try {
          const legacy = JSON.parse(previous);
          if (Array.isArray(legacy?.additions) && legacy.additions.length) localStorage.setItem(`${layoutKey}.legacy-manual-backup`, previous);
        } catch (reason) {
          if (reason instanceof DOMException) throw reason;
          // A malformed old layout must not prevent saving a repaired arrangement.
        }
      }
      localStorage.setItem(layoutKey, JSON.stringify(normalized));
      setLayout(normalized); setSavedLayout(normalized); setEditing(false); setPreviewing(false); setConfirmClose(false);
      setNotice("Card arrangement saved in this browser for your account. Your recorded achievements were not changed.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save the arrangement. Your draft is still open."); }
    finally { setSaving(false); }
  }

  if (!open) return null;
  return <div className="career-proof-overlay" role="presentation" onMouseDown={(event) => { if (event.currentTarget === event.target) requestClose(); }}>
    <section ref={dialog} tabIndex={-1} className={`career-proof-overlay-dialog resume-dialog ${editing && !previewing ? "workshop-mode" : "card-view-mode"}`} role="dialog" aria-modal="true" aria-labelledby="career-proof-overlay-title">
      <header className="career-proof-overlay-toolbar"><div><p className="career-proof-overlay-kicker"><BadgeCheck size={14} />Career Card {editing && " / Workshop"}</p><h2 id="career-proof-overlay-title">{editing ? previewing ? "Preview your composition" : "Build your card from real proof" : "Your achievement portfolio"}</h2></div>
        <div className="career-proof-overlay-actions">{editing ? <><button className="career-proof-edit-button" disabled={saving} onClick={cancelEditing}>Cancel</button><button className="career-proof-edit-button" disabled={saving} onClick={() => setPreviewing(!previewing)}>{previewing ? <ArrowLeft size={15} /> : <Eye size={15} />}{previewing ? "Workshop" : "Preview"}</button><button className="career-proof-edit-button selected" disabled={saving || !proof} onClick={saveCard}><Save size={15} />Save card</button></> : <button className="career-proof-edit-button" disabled={!proof || loading} onClick={() => { setEditing(true); setNotice(""); }}><PanelsTopLeft size={15} />Open workshop</button>}
          <button className="career-proof-close-button" disabled={saving} onClick={requestClose} aria-label="Close Career Card"><X size={19} /></button>
        </div>
      </header>
      {error && <p role="alert" className="resume-message error">{error}</p>}{notice && <p role="status" className="resume-message">{notice}</p>}
      {confirmClose && <div role="alert" className="resume-message resume-unsaved"><span>You have unsaved arrangement changes.</span><button type="button" onClick={() => setConfirmClose(false)}>Keep editing</button><button type="button" onClick={() => { cancelEditing(); onClose(); }}>Discard & close</button></div>}
      {sourceLoading && <p role="status" className="proof-sources-status">Loading recorded GitHub and LeetCode achievements…</p>}{sourceError && <p role="status" className="resume-message">{sourceError}</p>}
      {loading && !proof && <p className="resume-loading"><LoaderCircle size={18} className="inline-spinner" />Loading your recorded work…</p>}
      {proof && (editing && !previewing ? <><ProofWorkshop entries={entries} layout={layout} disabled={saving} onPlace={(id, section, before) => setLayout((current) => placeRecordedEntry(current, resumeEntries(proof, current, connected), id, section, before))}
        onHide={(id) => setLayout((current) => ({ ...current, hidden: [...new Set([...current.hidden, id])] }))}
        onMoveSection={(source, target) => setLayout((current) => ({ ...current, sections: moveResumeItem(current.sections, source, target) }))}
        onMoveEntry={(source, target) => setLayout((current) => ({ ...current, entryOrder: moveResumeItem(resumeEntries(proof, current, connected).map((entry) => entry.id), source, target) }))} />
        <p className="proof-workshop-storage">Save keeps your layout in this browser. The library comes from stored platform records and connected public snapshots; the workshop cannot create or edit achievements.</p></> : <CareerCardOverview proof={proof} layout={layout} entries={entries} />)}
    </section>
  </div>;
}
