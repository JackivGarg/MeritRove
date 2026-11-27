import { BadgeCheck, CheckCircle2, Code2, ExternalLink, Github, Layers3, Sparkles, Trophy } from "lucide-react";
import type { CareerProofCard } from "../../types";
import { RESUME_SECTIONS, entrySection, proofSnapshotDate, resumeEntries, type ResumeEntry, type ResumeLayout, type ResumeSection } from "./proofResumeModel";

const SECTION_STORIES: Record<ResumeSection, { eyebrow: string; description: string }> = {
  work: { eyebrow: "From idea to shipped", description: "Completed task deliveries, with the work attached." },
  github: { eyebrow: "Effort that leaves a trace", description: "Public contribution activity and project upkeep, with the observed scope made clear." },
  roadmap: { eyebrow: "Progress, made tangible", description: "Recorded milestones completed on the way to the next chapter." },
  signals: { eyebrow: "Showing up adds up", description: "Problem-solving totals, calculated consistency and feedback on delivered work—not a submission feed." },
  capabilities: { eyebrow: "Skills with a story", description: "Capabilities associated with completed task deliveries." },
};

interface ProofResumeProps {
  proof: CareerProofCard; layout: ResumeLayout; entries?: ResumeEntry[];
  // Preserve existing embedded preview callers. These old editing props are ignored:
  // all composition now lives in the recorded-evidence workshop.
  headline?: string; editing?: boolean;
  onHide?: (id: string) => void; onRemoveSection?: (section: ResumeSection) => void;
  onMoveSection?: (source: ResumeSection, target: ResumeSection) => void;
  onMoveEntry?: (section: ResumeSection, source: string, target: string) => void;
  onAdd?: (section: ResumeSection) => void;
}
export function ProofResume({ proof, layout, entries = resumeEntries(proof, layout) }: ProofResumeProps) {
  const role = proof.identity.target_role || proof.identity.track?.replaceAll("_", " ") || "Direction being explored";
  const visible = entries.filter((item) => !layout.hidden.includes(item.id));
  return <article className="proof-resume" aria-label="Career Card achievement portfolio">
    <header className="proof-resume-header"><div className="proof-hero-copy">
      <p className="proof-resume-kicker"><Sparkles size={14} />The work behind the person</p>
      <h1>{proof.identity.name || "Your name"}<span className="proof-name-dot">.</span></h1>
      <p className="proof-resume-role">Target direction · {role}</p>
      <p className="proof-resume-intro">Not just what I know. What I’ve actually done.</p>
      <div className="proof-hero-record"><span><Layers3 size={14} />{visible.filter((item) => item.section === "work").length} delivered builds</span><span><CheckCircle2 size={14} />{visible.filter((item) => item.section === "roadmap").length} completed milestones</span><span>{visible.filter((item) => item.metrics?.length).length} effort insights</span><span>{proof.settings.is_public ? "Share-ready preference" : "Your personal portfolio"}</span></div>
    </div><div className="proof-hero-seal" aria-hidden="true"><div className="proof-seal-orbit" /><div className="proof-seal-core"><BadgeCheck size={30} /><strong>WORK<br />SPEAKS.</strong><span>Stories backed by action</span></div><span className="proof-seal-note">YOUR CAREER, IN PROOF</span></div></header>
    {layout.sections.map((section) => {
      const items = visible.filter((item) => entrySection(item, layout) === section);
      if (!items.length) return null;
      return <section key={section} className={`proof-resume-section proof-section-${section}`}>
        <div className="proof-resume-section-heading"><div><p className="proof-section-eyebrow">{SECTION_STORIES[section].eyebrow}</p><h2>{RESUME_SECTIONS[section]}</h2><p className="proof-section-description">{SECTION_STORIES[section].description}</p></div></div>
        <div className="proof-entry-collection">{items.map((item) => <ProofEvidenceEntry entry={item} key={item.id} />)}</div>
      </section>;
    })}
    {!visible.length && <p className="proof-resume-empty"><Sparkles size={20} />Your next completed task, milestone or connected profile achievement can earn a place here. Open the workshop to choose recorded proof.</p>}
    <footer className="proof-resume-footer"><Sparkles size={17} /><span><strong>Less “trust my resume.” More “see my work.”</strong><small>Selected work evidence and recorded effort insights serve different purposes. Profile ownership verification and activity indices are not independent assessments of work quality or employability.</small></span></footer>
  </article>;
}

export function ProofEvidenceEntry({ entry: item }: { entry: ResumeEntry }) {
  return <div className={`proof-resume-entry ${item.metrics?.length ? "proof-insight-entry" : ""}`}>
    <div className="proof-entry-topline"><span className="proof-entry-symbol">{item.section === "github" ? <Github size={19} /> : item.section === "work" ? <Code2 size={19} /> : item.section === "roadmap" ? <CheckCircle2 size={19} /> : <Trophy size={19} />}</span><span>{item.date || "On record"}</span></div>
    <div className="proof-resume-entry-heading"><h3>{item.title}</h3></div>
    {item.detail && <p className="proof-resume-detail">{item.detail}</p>}
    {item.metrics?.length ? <dl className="proof-entry-metrics" aria-label={`${item.title} measures`}>{item.metrics.map((metric) => <div key={metric.label}><dt>{metric.label}</dt><dd>{metric.value}</dd></div>)}</dl> : null}
    {item.snapshotAt && <p className="proof-insight-snapshot">Snapshot saved <time dateTime={item.snapshotAt}>{proofSnapshotDate(item.snapshotAt)}</time></p>}
    {item.scope && <p className="proof-insight-scope">{item.scope}</p>}
    <div className="proof-resume-evidence"><small><span className="proof-source-dot" />{item.source}</small><div className="proof-entry-links">{item.links.map((link) => <a key={link.label} href={link.url} target="_blank" rel="noreferrer">{link.label}<ExternalLink size={12} /></a>)}</div></div>
  </div>;
}
