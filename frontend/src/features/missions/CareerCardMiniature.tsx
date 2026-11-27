import { useLayoutEffect, useRef, useState } from "react";
import { ArrowRight } from "lucide-react";
import type { CareerProofCard } from "../../types";
import type { ResumeEntry, ResumeLayout } from "./proofResumeModel";
import { ProofResume } from "./ProofResume";
import "./ProofResume.css";
import "./CareerCardMiniature.css";

interface CareerCardMiniatureProps {
  proof: CareerProofCard;
  layout: ResumeLayout;
  entries: ResumeEntry[];
  onOpen: () => void;
}

export function CareerCardMiniature({ proof, layout, entries, onOpen }: CareerCardMiniatureProps) {
  const viewportRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const [fit, setFit] = useState({ scale: 0.2, left: 0, top: 0 });

  useLayoutEffect(() => {
    const viewport = viewportRef.current;
    const content = contentRef.current;
    if (!viewport || !content) return;
    let active = true;
    const update = () => {
      if (!active) return;
      const width = content.scrollWidth;
      const height = content.scrollHeight;
      if (!width || !height) return;
      const scale = Math.min(viewport.clientWidth / width, viewport.clientHeight / height, 1);
      const left = (viewport.clientWidth - width * scale) / 2;
      const top = (viewport.clientHeight - height * scale) / 2;
      setFit((current) => current.scale === scale && current.left === left && current.top === top ? current : { scale, left, top });
    };
    const observer = new ResizeObserver(update);
    observer.observe(viewport);
    observer.observe(content);
    update();
    void document.fonts.ready.then(update);
    return () => { active = false; observer.disconnect(); };
  }, [layout, proof, entries]);

  return <div className="career-card-miniature">
    <div className="career-card-miniature-viewport" ref={viewportRef}>
      <div className="career-card-miniature-content" ref={contentRef} aria-hidden="true" style={{ left: fit.left, top: fit.top, transform: `scale(${fit.scale})` }}>
        <ProofResume proof={proof} layout={layout} entries={entries} />
      </div>
      <button className="career-card-miniature-hit" onClick={onOpen} aria-label="Open your full Career Card" />
    </div>
    <div className="career-card-miniature-details">
      <div><strong>{proof.identity.name || "Your portfolio"}</strong><small>{proof.identity.target_role || "Your proof of work"}</small></div>
      <button onClick={onOpen}>View card <ArrowRight size={15} /></button>
    </div>
  </div>;
}
