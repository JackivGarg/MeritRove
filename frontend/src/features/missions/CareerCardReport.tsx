import type { ReactNode } from "react";
import {
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  Code2,
  ExternalLink,
  FileCheck2,
  HeartHandshake,
  Link2,
  Rocket,
  Target,
  Trophy,
  Video
} from "lucide-react";
import type { CareerProofCard } from "../../types";
import "./CareerCardReport.css";

export type CareerCardSectionKey = "summary" | "now" | "work" | "capabilities" | "roadmap" | "signals";

export const DEFAULT_CAREER_CARD_SECTION_ORDER: CareerCardSectionKey[] = [
  "summary",
  "now",
  "work",
  "capabilities",
  "roadmap",
  "signals"
];

interface CareerCardReportProps {
  proof: CareerProofCard | null;
  loading: boolean;
  sectionOrder?: CareerCardSectionKey[];
}

function formatDate(value: string | null | undefined) {
  if (!value) return "Date not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date not recorded";
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

function dueLabel(value: string | null | undefined) {
  if (!value) return "Timeline being set";
  const days = Math.ceil((new Date(value).getTime() - Date.now()) / 86_400_000);
  if (days < 0) return `${Math.abs(days)} day${Math.abs(days) === 1 ? "" : "s"} overdue`;
  if (days === 0) return "Due today";
  return `${days} day${days === 1 ? "" : "s"} remaining`;
}

function shortCommit(value: string) {
  const compact = value.trim();
  return compact.length > 12 ? `${compact.slice(0, 12)}…` : compact;
}

function pluralize(count: number, singular: string, plural = `${singular}s`) {
  return `${count} ${count === 1 ? singular : plural}`;
}

export function normalizeCareerCardSectionOrder(value: unknown): CareerCardSectionKey[] {
  const requested = Array.isArray(value) ? value.filter((item): item is CareerCardSectionKey =>
    typeof item === "string" && DEFAULT_CAREER_CARD_SECTION_ORDER.includes(item as CareerCardSectionKey)
  ) : [];
  return [...requested, ...DEFAULT_CAREER_CARD_SECTION_ORDER.filter((item) => !requested.includes(item))];
}

export function CareerCardReport({ proof, loading, sectionOrder = DEFAULT_CAREER_CARD_SECTION_ORDER }: CareerCardReportProps) {
  if (loading && !proof) {
    return <section className="career-card-loading"><span className="inline-spinner" />Assembling your evidence portfolio…</section>;
  }
  if (!proof) return null;

  const candidateName = (proof.identity.name || "").trim() || "Your Career Card";
  const targetDirection = proof.identity.target_role || proof.identity.track || "Direction being defined";
  const headline = (proof.settings.headline || "").trim();
  const activeMission = proof.active_mission;
  const capabilityCounts = new Map<string, number>();
  proof.proofs.forEach((item) => {
    const competency = (item.competency || "").trim() || "Practical delivery";
    capabilityCounts.set(competency, (capabilityCounts.get(competency) || 0) + 1);
  });
  const capabilities = Array.from(capabilityCounts.entries());
  const visibilityLabel = proof.settings.is_public ? "Portfolio sharing enabled" : "Private portfolio";
  const leetcodeLabel = proof.signals.leetcode
    ? proof.signals.leetcode.verified
      ? "verified public LeetCode solves"
      : "public snapshot · verification pending"
    : "connect a public LeetCode profile";

  const sections: Record<CareerCardSectionKey, ReactNode> = {
    summary: <section className="career-card-fact-grid" aria-label="Career Card evidence summary">
      <article><FileCheck2 size={19} /><small>Delivered work</small><strong>{proof.signals.completed_missions}</strong><span>{pluralize(proof.signals.completed_missions, "task delivery")} complete</span></article>
      <article><CheckCircle2 size={19} /><small>Roadmap record</small><strong>{proof.signals.completed_roadmap_milestones}</strong><span>{pluralize(proof.signals.completed_roadmap_milestones, "milestone")} completed</span></article>
      <article><HeartHandshake size={19} /><small>Peer feedback</small><strong>{proof.signals.peer_reviews_received}</strong><span>{pluralize(proof.signals.peer_reviews_received, "review")} received</span></article>
      <article><Code2 size={19} /><small>Practice record</small><strong>{proof.signals.leetcode?.total_solved ?? "—"}</strong><span>{leetcodeLabel}</span></article>
    </section>,
    now: <section className="career-card-section career-card-now-section">
      <div className="career-card-section-heading">
        <div><p className="eyebrow">In progress</p><h2>What is being built now</h2><p>Active work is shown beside completed proof so the portfolio communicates momentum, not just past achievements.</p></div>
        <Rocket size={21} />
      </div>
      {activeMission ? <div className="career-card-now-body">
        <div><span className="career-card-now-label">{activeMission.cadence === "biweekly" ? "Biweekly task" : "Weekly task"}</span><h3>{activeMission.title}</h3><p>{activeMission.competency}</p></div>
        <dl><div><dt>Status</dt><dd>{activeMission.status.replace("_", " ")}</dd></div><div><dt>Delivery window</dt><dd>{activeMission.duration_days} days</dd></div><div><dt>Deadline</dt><dd>{dueLabel(activeMission.due_at)}</dd></div></dl>
      </div> : <p className="career-card-muted">No task is active right now. Choose a weekly or biweekly task when you are ready to build the next piece of proof.</p>}
    </section>,
    work: <section className="career-card-section career-card-work-section">
      <div className="career-card-section-heading">
        <div><p className="eyebrow">Practical work record</p><h2>Delivered evidence</h2><p>Each entry earned its place by completing a task delivery contract and attaching real work.</p></div>
        <span className="career-card-section-count"><BadgeCheck size={15} />{pluralize(proof.proofs.length, "evidence-ready delivery", "evidence-ready deliveries")}</span>
      </div>
      {proof.proofs.length ? <ol className="career-card-work-list">
        {proof.proofs.map((item, index) => <li key={item.assignment_id} className="career-card-work-item">
          <span className="career-card-work-number" aria-hidden="true">{String(index + 1).padStart(2, "0")}</span>
          <div className="career-card-work-main">
            <p className="career-card-work-competency">{item.competency}</p>
            <h3>{item.title}</h3>
            {item.submission.reflection && <p className="career-card-builder-note"><strong>Builder note</strong>{item.submission.reflection}</p>}
            <div className="career-card-work-meta">
              <span><CheckCircle2 size={14} />Completed {formatDate(item.completed_at)}</span>
              <span><HeartHandshake size={14} />{pluralize(item.review_count, "peer review")}</span>
              {item.submission.commit_sha && <span><Code2 size={14} />Commit {shortCommit(item.submission.commit_sha)}</span>}
            </div>
          </div>
          <div className="career-card-work-proof">
            <span className="career-card-verification"><BadgeCheck size={14} />Evidence ready</span>
            <div className="career-card-proof-links">
              <a href={item.submission.repository_url} target="_blank" rel="noreferrer"><Code2 size={14} />Repository <ExternalLink size={12} /></a>
              {item.submission.deployment_url && <a href={item.submission.deployment_url} target="_blank" rel="noreferrer"><Link2 size={14} />Live work <ExternalLink size={12} /></a>}
              {item.submission.demo_url && <a href={item.submission.demo_url} target="_blank" rel="noreferrer"><Video size={14} />Demo <ExternalLink size={12} /></a>}
            </div>
          </div>
        </li>)}
      </ol> : <div className="career-card-empty-state"><FileCheck2 size={25} /><div><h3>Your first delivered project will appear here.</h3><p>Complete a Task, attach its repository or demo, and pass the delivery contract. The card adds it automatically—no manual resume entry needed.</p></div></div>}
    </section>,
    capabilities: <section className="career-card-section career-card-capabilities">
      <div className="career-card-section-heading"><div><p className="eyebrow">Capability evidence</p><h2>What the work demonstrates</h2></div><FileCheck2 size={20} /></div>
      {capabilities.length ? <ul className="career-card-capability-list">{capabilities.map(([capability, count]) => <li key={capability}><strong>{capability}</strong><span>{pluralize(count, "delivery")} on this card</span></li>)}</ul> : <p className="career-card-muted">Capabilities are added after the first completed delivery contract.</p>}
    </section>,
    roadmap: <section className="career-card-section career-card-roadmap-section">
      <div className="career-card-section-heading"><div><p className="eyebrow">Learning record</p><h2>Roadmap milestones completed</h2></div><CheckCircle2 size={20} /></div>
      {proof.roadmap_milestones.length ? <ol className="career-card-roadmap-list">{proof.roadmap_milestones.map((item) => <li key={item.id}><CheckCircle2 size={15} /><div><strong>{item.title}</strong><span>{item.phase} · {formatDate(item.completed_at)}</span></div></li>)}</ol> : <p className="career-card-muted">Completed milestones from the Direction Planner will appear here.</p>}
    </section>,
    signals: <section className="career-card-section career-card-signals-section">
      <div className="career-card-section-heading"><div><p className="eyebrow">Supporting signals</p><h2>Practice and community context</h2><p>These are supporting indicators, distinct from project evidence and Placement Readiness.</p></div><Trophy size={20} /></div>
      <div className="career-card-signal-grid"><article><Code2 size={18} /><strong>{proof.signals.leetcode?.total_solved ?? "—"}</strong><span>{leetcodeLabel}</span></article><article><HeartHandshake size={18} /><strong>{proof.signals.peer_reviews_received}</strong><span>{pluralize(proof.signals.peer_reviews_received, "peer review")} on delivered work</span></article><article><CalendarClock size={18} /><strong>{visibilityLabel}</strong><span>Visibility preference can be changed in edit mode.</span></article></div>
    </section>
  };

  return <section className="career-card-report" aria-labelledby="career-card-title">
    <header className="career-card-masthead">
      <div className="career-card-masthead-copy">
        <p className="career-card-kicker"><BadgeCheck size={15} />Achievement portfolio <span>Evidence report</span></p>
        <h1 id="career-card-title">{candidateName}</h1>
        <p className="career-card-summary">{headline || "An automatically assembled record of practical work, completed milestones, and clearly labelled learning activity."}</p>
      </div>
      <div className="career-card-integrity" aria-label="Career Card evidence policy"><BadgeCheck size={24} /><strong>Evidence-led</strong><span>Platform records lead; public signals are clearly labelled.</span></div>
      <dl className="career-card-identity"><div><dt><Target size={14} />Target direction</dt><dd>{targetDirection}</dd></div><div><dt>Career track</dt><dd>{proof.identity.track || "Not set yet"}</dd></div><div><dt>Portfolio status</dt><dd>{visibilityLabel}</dd></div></dl>
    </header>

    <p className="career-card-scope-note"><strong>This is your practical report card.</strong> It is separate from Placement Readiness: it tells the story of what you have built and completed, rather than predicting employability.</p>
    {normalizeCareerCardSectionOrder(sectionOrder).map((key) => <div className={`career-card-section-slot career-card-section-slot-${key}`} key={key}>{sections[key]}</div>)}
    <footer className="career-card-footer"><BadgeCheck size={19} /><div><strong>Your portfolio grows through action.</strong><p>Task completions, linked public practice, milestone progress, and peer feedback are assembled automatically. You can personalise the introduction and visual order without changing evidence.</p></div><span>{proof.settings.sharing_note}</span></footer>
  </section>;
}
