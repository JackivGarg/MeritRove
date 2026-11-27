import { useState, type DragEvent } from "react";
import { ArrowDown, ArrowUp, Check, GripVertical, Plus, Search, Sparkles, X } from "lucide-react";
import { RESUME_SECTIONS, entrySection, type ResumeEntry, type ResumeLayout, type ResumeSection } from "./proofResumeModel";
import "./ProofWorkshop.css";

interface Props {
  entries: ResumeEntry[]; layout: ResumeLayout; disabled: boolean;
  onPlace: (id: string, section: ResumeSection, beforeId?: string) => void;
  onHide: (id: string) => void;
  onMoveSection: (source: ResumeSection, target: ResumeSection) => void;
  onMoveEntry: (source: string, target: string) => void;
}
const ENTRY_DRAG = "application/x-career-proof";
const SECTION_DRAG = "application/x-career-section";

export function ProofWorkshop({ entries, layout, disabled, onPlace, onHide, onMoveSection, onMoveEntry }: Props) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<ResumeSection | "all">("all");
  const [selectedSection, setSelectedSection] = useState<ResumeSection>("work");
  const [dropTarget, setDropTarget] = useState<string | null>(null);
  const visible = entries.filter((entry) => !layout.hidden.includes(entry.id));
  const filtered = entries.filter((entry) => (filter === "all" || entry.section === filter) && `${entry.title} ${entry.detail} ${(entry.metrics || []).map((metric) => `${metric.label} ${metric.value}`).join(" ")}`.toLowerCase().includes(query.trim().toLowerCase()));
  function dragEntry(event: DragEvent, id: string) { event.dataTransfer.setData(ENTRY_DRAG, id); event.dataTransfer.effectAllowed = "move"; }
  function dragOver(event: DragEvent, target: string) {
    if (disabled || (!event.dataTransfer.types.includes(ENTRY_DRAG) && !event.dataTransfer.types.includes(SECTION_DRAG))) return;
    event.preventDefault(); event.stopPropagation(); setDropTarget(target);
  }
  function drop(event: DragEvent, section: ResumeSection, beforeId?: string) {
    event.preventDefault(); event.stopPropagation(); setDropTarget(null);
    if (disabled) return;
    const id = event.dataTransfer.getData(ENTRY_DRAG);
    if (id) onPlace(id, section, beforeId);
    else {
      const source = event.dataTransfer.getData(SECTION_DRAG) as ResumeSection;
      if (Object.hasOwn(RESUME_SECTIONS, source)) onMoveSection(source, section);
    }
  }
  return <div className="proof-workshop" aria-label="Career Card workshop">
    <aside className="proof-library" aria-label="Recorded achievement library">
      <p className="proof-workshop-kicker"><Sparkles size={13} />Your building blocks</p><h3>Achievement library</h3><p>Recorded proof only. Drag a block into your card, or select a segment and tap Add.</p>
      <label className="proof-library-search"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search your achievements" aria-label="Search recorded achievements" /></label>
      <label className="proof-workshop-select">Source<select value={filter} onChange={(event) => setFilter(event.target.value as ResumeSection | "all")}><option value="all">All achievements</option>{Object.entries(RESUME_SECTIONS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label className="proof-workshop-select">Add to segment<select disabled={disabled} value={selectedSection} onChange={(event) => setSelectedSection(event.target.value as ResumeSection)}>{layout.sections.map((section) => <option key={section} value={section}>{RESUME_SECTIONS[section]}</option>)}</select></label>
      <span className="proof-library-count">{filtered.length} available · {visible.length} on your card</span>
      <div className="proof-library-items">{filtered.map((entry) => {
        const placed = !layout.hidden.includes(entry.id);
        const inSegment = placed && entrySection(entry, layout) === selectedSection;
        return <article className={`proof-library-item ${placed ? "placed" : ""}`} key={entry.id} draggable={!disabled} onDragStart={(event) => dragEntry(event, entry.id)} onDragEnd={() => setDropTarget(null)}>
          <div className="proof-library-item-top"><span>{RESUME_SECTIONS[entry.section]}</span><GripVertical size={15} /></div><h4>{entry.title}</h4>{entry.detail && <p>{entry.detail}</p>}<small>{entry.source}</small>
          {entry.metrics?.length ? <div className="proof-workshop-metric-summary">{entry.metrics.map((metric) => <span key={metric.label}><strong>{metric.value}</strong> {metric.label}</span>)}</div> : null}
          <div className="proof-library-item-actions"><span>{placed ? "On card" : "Not on card"}</span><button type="button" disabled={disabled || inSegment} onClick={() => onPlace(entry.id, selectedSection)} aria-label={`${placed ? "Move" : "Add"} ${entry.title} to ${RESUME_SECTIONS[selectedSection]}`}>{inSegment ? <><Check size={13} />Placed</> : <><Plus size={13} />{placed ? "Move here" : "Add"}</>}</button></div>
        </article>;
      })}</div>
      {!filtered.length && <p className="proof-library-empty">{entries.length ? "No matching achievements." : "Complete a Task, finish a milestone, or connect GitHub / LeetCode in Career. Recorded achievements will appear here."}</p>}
      <small className="proof-library-note">No manual claims or edited evidence. Hiding a block never deletes its original record.</small>
    </aside>
    <main className="proof-workshop-canvas" aria-label="Career Card layout canvas">
      <div className="proof-workshop-canvas-title"><div><p className="proof-workshop-kicker">Your card, your composition</p><h3>Arrange your proof</h3></div><span>{visible.length} selected</span></div>
      <p className="proof-workshop-help">Drop onto a segment to add at the end, or onto a block to insert before it. Move sections with their handles; arrows also work on mobile and keyboard.</p>
      {layout.sections.map((section, index) => {
        const items = visible.filter((entry) => entrySection(entry, layout) === section);
        return <section key={section} className={`proof-workshop-segment ${selectedSection === section ? "selected" : ""} ${dropTarget === section ? "drop-target" : ""}`} onDragOver={(event) => dragOver(event, section)} onDrop={(event) => drop(event, section)} onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDropTarget(null); }}>
          <header><button type="button" className="proof-workshop-segment-name" disabled={disabled} onClick={() => setSelectedSection(section)}><span>{String(index + 1).padStart(2, "0")}</span><strong>{RESUME_SECTIONS[section]}</strong><small>{items.length}</small></button><div className="proof-resume-controls">
            <span className="proof-resume-drag" draggable={!disabled} title="Drag to rearrange segment" onDragStart={(event) => { event.dataTransfer.setData(SECTION_DRAG, section); event.dataTransfer.effectAllowed = "move"; }} onDragEnd={() => setDropTarget(null)}><GripVertical size={16} /></span>
            <button type="button" disabled={disabled || index === 0} onClick={() => onMoveSection(section, layout.sections[index - 1])} aria-label={`Move ${RESUME_SECTIONS[section]} up`}><ArrowUp size={14} /></button>
            <button type="button" disabled={disabled || index === layout.sections.length - 1} onClick={() => onMoveSection(section, layout.sections[index + 1])} aria-label={`Move ${RESUME_SECTIONS[section]} down`}><ArrowDown size={14} /></button>
          </div></header>
          <div className="proof-workshop-blocks">{items.map((entry, itemIndex) => <article key={entry.id} className={`proof-workshop-block ${dropTarget === entry.id ? "drop-target" : ""}`} draggable={!disabled} onDragStart={(event) => { event.stopPropagation(); dragEntry(event, entry.id); }} onDragEnd={() => setDropTarget(null)} onDragOver={(event) => dragOver(event, entry.id)} onDrop={(event) => drop(event, section, entry.id)}>
            <GripVertical size={15} /><div><h4>{entry.title}</h4><small>{entry.date ? `${entry.date} · ` : ""}{entry.source}</small>{entry.metrics?.length ? <div className="proof-workshop-metric-summary">{entry.metrics.map((metric) => <span key={metric.label}><strong>{metric.value}</strong> {metric.label}</span>)}</div> : null}</div><div className="proof-resume-controls">
              <button type="button" disabled={disabled || itemIndex === 0} onClick={() => onMoveEntry(entry.id, items[itemIndex - 1].id)} aria-label={`Move ${entry.title} up`}><ArrowUp size={13} /></button>
              <button type="button" disabled={disabled || itemIndex === items.length - 1} onClick={() => onMoveEntry(entry.id, items[itemIndex + 1].id)} aria-label={`Move ${entry.title} down`}><ArrowDown size={13} /></button>
              <button type="button" disabled={disabled} onClick={() => onHide(entry.id)} aria-label={`Remove ${entry.title} from card`}><X size={13} /></button>
            </div>
          </article>)}</div>
          <button className="proof-workshop-dropzone" type="button" disabled={disabled} onClick={() => setSelectedSection(section)}><Plus size={16} />{items.length ? "Drop another achievement here" : "Drop recorded achievements here"}</button>
        </section>;
      })}
    </main>
  </div>;
}
