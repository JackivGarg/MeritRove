import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowUpRight, BadgeCheck, CheckCircle2, Code2, Github, Sparkles, Trophy } from "lucide-react";
import type { CareerProofCard } from "../../types";
import { ProofEvidenceEntry } from "./ProofResume";
import { RESUME_SECTIONS, entrySection, type ResumeEntry, type ResumeLayout, type ResumeSection } from "./proofResumeModel";
import "./CareerCardOverview.css";

const SECTIONS = {
  work: { title: "Delivered work", caption: "Ideas turned into working projects", icon: Code2 },
  github: { title: "GitHub effort", caption: "Recorded public activity & project upkeep", icon: Github },
  signals: { title: "Coding & consistency", caption: "Problem-solving effort, over time", icon: Trophy },
  roadmap: { title: "Milestones", caption: "Steps completed toward your direction", icon: CheckCircle2 },
  capabilities: { title: "Skills in practice", caption: "From your completed task deliveries", icon: BadgeCheck },
};

interface Props { proof: CareerProofCard; layout: ResumeLayout; entries: ResumeEntry[]; }

export function CareerCardOverview({ proof, layout, entries }: Props) {
  const [selection, setSelection] = useState<{ section: ResumeSection; entryId?: string } | null>(null);
  const back = useRef<HTMLButtonElement>(null);
  const opener = useRef("");
  const scrollArea = useRef<HTMLDivElement>(null);
  const visible = entries.filter((entry) => !layout.hidden.includes(entry.id));
  const groups = layout.sections.map((section) => ({ section, items: visible.filter((entry) => entrySection(entry, layout) === section) })).filter((group) => group.items.length);
  const role = proof.identity.target_role || proof.identity.track?.replaceAll("_", " ") || "Exploring my next direction";

  useEffect(() => {
    scrollArea.current?.scrollTo({ top: 0 });
    if (selection) back.current?.focus();
    else if (opener.current) scrollArea.current?.querySelector<HTMLButtonElement>(`[data-proof-target="${CSS.escape(opener.current)}"]`)?.focus();
  }, [selection]);

  function open(section: ResumeSection, trigger: HTMLButtonElement, entryId?: string) {
    opener.current = trigger.dataset.proofTarget || "";
    setSelection({ section, entryId });
  }

  if (selection) {
    const details = visible.filter((entry) => entrySection(entry, layout) === selection.section && (!selection.entryId || entry.id === selection.entryId));
    return <div className="career-card-viewer career-card-detail-view">
      <header className="career-card-detail-heading"><button ref={back} type="button" onClick={() => setSelection(null)}><ArrowLeft size={16} />Back to portfolio</button><h3>{selection.entryId ? details[0]?.title || "Recorded evidence" : RESUME_SECTIONS[selection.section]}</h3></header>
      <div ref={scrollArea} className="career-card-detail-scroll"><div className="proof-entry-collection">{details.map((entry) => <ProofEvidenceEntry key={entry.id} entry={entry} />)}</div></div>
    </div>;
  }

  return <div ref={scrollArea} className="career-card-viewer career-card-overview-scroll">
    <article className="career-card-overview" aria-label="Career Card portfolio overview">
      <header className="proof-overview-hero">
        <div><p className="proof-overview-kicker"><Sparkles size={14} />The work behind the person</p><h1>{proof.identity.name || "Your name"}<span>.</span></h1><p className="proof-overview-role">{role}</p></div>
        <div className="proof-overview-signature" aria-hidden="true"><BadgeCheck size={28} /><strong>Work<br />speaks.</strong></div>
        <div className="proof-overview-record"><span>{visible.filter((entry) => entry.section === "work").length} delivered builds</span><span>{visible.filter((entry) => entry.section === "roadmap").length} completed milestones</span><span>{visible.filter((entry) => entry.metrics?.length).length} effort insights</span><span>{proof.settings.is_public ? "Share-ready preference" : "Personal portfolio"}</span></div>
      </header>
      <div className={`proof-overview-grid sections-${groups.length}`}>
        {groups.map(({ section, items }) => {
          const story = SECTIONS[section];
          const Icon = story.icon;
          const preview = items.slice(0, groups.length > 3 ? 3 : 5);
          return <section className={`proof-overview-section proof-overview-section-${section}`} key={section}>
            <header><span className="proof-overview-section-icon"><Icon size={19} /></span><div><h2>{story.title}</h2><p>{story.caption}</p></div><span className="proof-overview-count">{items.length}</span></header>
            <div className="proof-overview-section-content">
              {preview.map((entry) => entry.metrics?.length ? <article className="proof-overview-insight" key={entry.id}>
                <button type="button" data-proof-target={entry.id} className="proof-overview-entry-title" onClick={(event) => open(section, event.currentTarget, entry.id)}><span>{entry.title}</span><ArrowUpRight size={14} /></button>
                <dl className={`metrics-${Math.min(entry.metrics.length, 4)}`}>{entry.metrics.slice(0, 4).map((metric) => <div key={metric.label}><dt>{metric.label}</dt><dd>{metric.value}</dd></div>)}</dl>
              </article> : <button key={entry.id} type="button" data-proof-target={entry.id} className="proof-overview-work-row" onClick={(event) => open(section, event.currentTarget, entry.id)}><CheckCircle2 size={15} /><span><strong>{entry.title}</strong></span><ArrowUpRight size={14} /></button>)}
            </div>
            <small className="proof-overview-sources">{[...new Set(preview.map((entry) => entry.source))].join(" · ")}</small>
            <button type="button" data-proof-target={`section:${section}`} className="proof-overview-section-link" onClick={(event) => open(section, event.currentTarget)}>View {items.length > preview.length ? `all ${items.length} records` : "evidence & sources"}<ArrowUpRight size={14} /></button>
          </section>;
        })}
      </div>
      {!groups.length && <div className="proof-overview-empty"><Sparkles size={26} /><h2>Your work will tell the story.</h2><p>Completed Tasks, milestones and connected profile insights will appear here. Open the workshop to choose your recorded proof.</p></div>}
      <footer className="proof-overview-footer"><span><Sparkles size={14} />My career, through the work.</span><small>Open any record for its evidence and scope. Activity snapshots are not independent skill assessments.</small></footer>
    </article>
  </div>;
}
