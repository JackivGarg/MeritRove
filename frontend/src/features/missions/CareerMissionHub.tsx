import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  BadgeCheck,
  Code2,
  ExternalLink,
  HeartHandshake,
  Link2,
  LoaderCircle,
  MessageSquareText,
  UploadCloud
} from "lucide-react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { navigate } from "../../router";
import { MissionLibrary } from "./MissionLibrary";
import type {
  CareerMissionGallery,
  CareerMissionGallerySubmission,
  CareerMissionReviewSignal
} from "../../types";

type TaskTab = "tasks" | "gallery";

interface CareerMissionHubProps {
  onBack: () => void;
  initialTask?: string | null;
  onAddToCard?: (id: number) => void;
}

const REVIEW_SIGNALS: Array<{ value: CareerMissionReviewSignal; label: string }> = [
  { value: "working", label: "Works as described" },
  { value: "impressive", label: "Strong implementation" },
  { value: "helpful", label: "Useful idea" },
  { value: "needs_attention", label: "Needs clearer evidence" }
];

export function CareerMissionHub({ onBack, initialTask, onAddToCard }: CareerMissionHubProps) {
  const { token } = useAuth();
  const [tab, setTab] = useState<TaskTab>("tasks");
  const [dashboard, setDashboard] = useState<Awaited<ReturnType<typeof api.careerMissionDashboard>> | null>(null);
  const [gallery, setGallery] = useState<CareerMissionGallery | null>(null);
  const [selectedMissionKey, setSelectedMissionKey] = useState("");
  const [loading, setLoading] = useState(true);
  const [galleryLoading, setGalleryLoading] = useState(false);
  const [actionKey, setActionKey] = useState("");
  const [error, setError] = useState("");

  const refreshDashboard = useCallback(async () => {
    if (!token) return;
    const value = await api.careerMissionDashboard(token, (fresh) => setDashboard(fresh));
    setDashboard(value);
    setSelectedMissionKey((current) => current || value.active_mission?.mission_key || value.mission_catalog[0]?.key || "");
  }, [token]);

  const refreshGallery = useCallback(async (missionKey: string) => {
    if (!token || !missionKey) return;
    setGalleryLoading(true);
    try {
      const value = await api.careerMissionGallery(token, missionKey, (fresh) => setGallery(fresh));
      setGallery(value);
    } finally {
      setGalleryLoading(false);
    }
  }, [token]);

  useEffect(() => {
    let active = true;
    if (!token) {
      setLoading(false);
      return undefined;
    }
    setLoading(true);
    refreshDashboard().catch((reason) => {
      if (active) setError(reason instanceof Error ? reason.message : "Could not load Tasks.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [refreshDashboard, token]);

  useEffect(() => {
    if (tab === "gallery" && selectedMissionKey) void refreshGallery(selectedMissionKey).catch((reason) => setError(reason instanceof Error ? reason.message : "Could not load task work."));
  }, [refreshGallery, selectedMissionKey, tab]);

  const activeMission = dashboard?.active_mission || null;
  const selectedTemplate = useMemo(
    () => dashboard?.mission_catalog.find((item) => item.key === selectedMissionKey) || null,
    [dashboard?.mission_catalog, selectedMissionKey]
  );

  async function claim(missionKey: string): Promise<boolean> {
    if (!token) return false;
    setActionKey(`claim:${missionKey}`);
    setError("");
    try {
      await api.claimCareerMission(token, missionKey);
      setSelectedMissionKey(missionKey);
      await refreshDashboard();
      return true;
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not join this task.");
      return false;
    } finally {
      setActionKey("");
    }
  }

  if (loading) {
    return <section className="page-grid career-page career-mission-page"><section className="panel career-mission-loading"><LoaderCircle className="inline-spinner" size={18} />Preparing your task board…</section></section>;
  }

  return <section className="page-grid career-page career-mission-page">
    <header className="task-page-header"><div><h1>Tasks</h1><p>{dashboard?.plan_role ? `Practical challenges for your ${dashboard.plan_role} direction.` : "Pick a challenge. Build something useful. Show your work."}</p></div><div className="task-page-actions"><button className="circle-back" onClick={onBack}><ArrowLeft size={15} />Career</button>{tab === "gallery" && <button className="ghost-button" onClick={() => setTab("tasks")}><ArrowLeft size={15} />All tasks</button>}</div></header>

    {error && <p className="form-error career-mission-error">{error}</p>}
    {tab === "tasks" && <MissionLibrary
      initialTask={initialTask}
      onAddToCard={onAddToCard}
      dashboard={dashboard}
      activeMission={activeMission}
      actionKey={actionKey}
      onClaim={claim}
      onSubmitted={refreshDashboard}
      onOpenGallery={() => setTab("gallery")}
    />}
    {tab === "gallery" && <GalleryTab
      selectedMissionKey={selectedMissionKey}
      selectedTemplate={selectedTemplate}
      missionCatalog={dashboard?.mission_catalog || []}
      gallery={gallery}
      loading={galleryLoading}
      onChoose={(key) => { setSelectedMissionKey(key); setGallery(null); }}
      onReviewed={async () => { if (selectedMissionKey) await refreshGallery(selectedMissionKey); await refreshDashboard(); }}
    />}
  </section>;
}

function GalleryTab({
  selectedMissionKey,
  selectedTemplate,
  missionCatalog,
  gallery,
  loading,
  onChoose,
  onReviewed
}: {
  selectedMissionKey: string;
  selectedTemplate: { key: string; title: string } | null;
  missionCatalog: Array<{ key: string; title: string }>;
  gallery: CareerMissionGallery | null;
  loading: boolean;
  onChoose: (key: string) => void;
  onReviewed: () => Promise<void>;
}) {
  return <>
    <section className="panel career-mission-gallery-heading"><div><p className="eyebrow">Comparable proof</p><h2>Review work built against the same task.</h2><p>Use specific feedback, not popularity votes. A substantial review helps unlock your next task.</p></div><label>Task<select value={selectedMissionKey} onChange={(event) => onChoose(event.target.value)}>{missionCatalog.map((mission) => <option value={mission.key} key={mission.key}>{mission.title}</option>)}</select></label></section>
    {loading && <section className="panel career-mission-loading"><LoaderCircle className="inline-spinner" size={18} />Loading task work…</section>}
    {!loading && gallery && <div className="career-mission-gallery-grid">
      {gallery.submissions.map((submission) => <GallerySubmission key={submission.id} submission={submission} onReviewed={onReviewed} />)}
      {!gallery.submissions.length && <section className="panel career-mission-empty"><Code2 size={25} /><h3>No public deliveries yet.</h3><p>Be one of the first people to complete and publish evidence for this task.</p>{selectedTemplate && <small>{selectedTemplate.title}</small>}</section>}
    </div>}
  </>;
}

function GallerySubmission({ submission, onReviewed }: { submission: CareerMissionGallerySubmission; onReviewed: () => Promise<void> }) {
  const { token } = useAuth();
  const [signal, setSignal] = useState<CareerMissionReviewSignal>("working");
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setSubmitting(true);
    setError("");
    try {
      await api.reviewCareerMission(token, submission.id, signal, comment);
      setComment("");
      await onReviewed();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save your review.");
    } finally {
      setSubmitting(false);
    }
  }

  return <article className="panel career-mission-gallery-card">
    <div className="career-mission-gallery-card-top"><div><p className="eyebrow">{submission.is_owner ? "Your submission" : `Built by ${submission.author_name}`}</p><h3>{submission.reflection.slice(0, 92)}{submission.reflection.length > 92 ? "…" : ""}</h3></div><span><HeartHandshake size={14} />{submission.positive_count}</span></div>
    <p>{submission.reflection}</p>
    <div className="career-mission-link-row"><a href={submission.repository_url} target="_blank" rel="noreferrer"><Code2 size={14} />Repository <ExternalLink size={12} /></a>{submission.deployment_url && <a href={submission.deployment_url} target="_blank" rel="noreferrer"><Link2 size={14} />Live work <ExternalLink size={12} /></a>}{submission.demo_url && <a href={submission.demo_url} target="_blank" rel="noreferrer"><UploadCloud size={14} />Demo <ExternalLink size={12} /></a>}</div>
    <div className="career-mission-gallery-meta"><span><BadgeCheck size={14} />Delivery contract complete</span><span><MessageSquareText size={14} />{submission.review_count} review{submission.review_count === 1 ? "" : "s"}</span></div>
    {submission.reviews.length > 0 && <div className="career-mission-review-list">{submission.reviews.map((review) => <article key={review.id}><strong>{review.reviewer_name}</strong><small>{REVIEW_SIGNALS.find((item) => item.value === review.signal)?.label || review.signal}</small><p>{review.comment}</p></article>)}</div>}
    {!submission.is_owner && <form className="career-mission-review-form" onSubmit={review}><label>Feedback signal<select value={signal} onChange={(event) => setSignal(event.target.value as CareerMissionReviewSignal)}>{REVIEW_SIGNALS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label><label>Your specific feedback<textarea required minLength={24} rows={3} value={comment} placeholder="Name one thing that works and one concrete improvement…" onChange={(event) => setComment(event.target.value)} /></label>{error && <p className="form-error">{error}</p>}<button className="ghost-button" disabled={submitting}>{submitting ? "Saving…" : "Give feedback"}</button></form>}
  </article>;
}
