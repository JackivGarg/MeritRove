import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  ArrowRight,
  BarChart3,
  Check,
  FileSearch,
  MessageSquareText,
  Sparkles,
  Target,
  UsersRound,
} from "lucide-react";
import type { PrepareDraft } from "../types";
import { BrandLogo } from "../components/BrandLogo";

interface LandingPageProps {
  onAuthOpen: (mode: "login" | "signup") => void;
  onStartDraft: (draft: PrepareDraft) => void;
}

const features = [
  {
    icon: <MessageSquareText size={20} />,
    title: "Practice interviews",
    copy: "Prepare with role-focused interview modes, then turn each session into useful feedback.",
    detail: "Voice, technical, behavioural, company and DSA practice",
  },
  {
    icon: <FileSearch size={20} />,
    title: "Strengthen your resume",
    copy: "See a role-aware review of your resume before you take it into an interview.",
    detail: "ATS signals, practical edits and saved review history",
  },
  {
    icon: <BarChart3 size={20} />,
    title: "See your readiness",
    copy: "Bring interview, resume and coding evidence into one honest readiness view.",
    detail: "Measured progress, evidence gaps and one clear next action",
  },
  {
    icon: <UsersRound size={20} />,
    title: "Learn with your campus",
    copy: "Ask, share and learn in focused student communities without losing your own path.",
    detail: "Communities, discussions, resources and accountability",
  },
];

const steps = [
  ["01", "Start where you are", "Add a resume or choose an interview path that fits your target role."],
  ["02", "Do the work", "Practice, reflect, and build evidence from real preparation—not empty streaks."],
  ["03", "Know the next move", "Use your report and readiness view to decide exactly what to improve next."],
];

export function LandingPage({ onAuthOpen }: LandingPageProps) {
  return (
    <section className="landing landing-v2">
      <div className="landing-v2-hero">
        <Reveal className="landing-v2-copy">
          <p className="landing-v2-kicker"><Sparkles size={14} /> Career practice, made visible</p>
          <h1>Build the proof that you are ready.</h1>
          <p>
            MERITrove brings interview practice, resume feedback, placement readiness and your student community into one focused place.
          </p>
          <div className="landing-v2-actions">
            <button className="landing-v2-primary" onClick={() => onAuthOpen("signup")}>
              Start your journey <ArrowRight size={17} />
            </button>
            <button className="landing-v2-secondary" onClick={() => document.getElementById("platform-features")?.scrollIntoView({ behavior: "smooth" })}>
              See what is inside
            </button>
          </div>
          <div className="landing-v2-trust" aria-label="Platform highlights">
            <span><Check size={15} /> Built for students</span>
            <span><Check size={15} /> Evidence, not guesses</span>
            <span><Check size={15} /> Your progress stays yours</span>
          </div>
        </Reveal>

        <Reveal className="landing-v2-preview" delay={100}>
          <div className="landing-v2-preview-topline">
            <span className="landing-v2-live-dot" />
            <span>Your practice space</span>
            <span className="landing-v2-preview-period">This week</span>
          </div>
          <div className="landing-v2-score-row">
            <div>
              <span>Placement readiness</span>
              <strong>68<span>/100</span></strong>
              <small>+8 from your last evidence check</small>
            </div>
            <div className="landing-v2-score-ring"><span>68</span></div>
          </div>
          <div className="landing-v2-progress-block">
            <div><span>Interview practice</span><strong>82</strong></div>
            <i><b style={{ width: "82%" }} /></i>
            <div><span>Resume readiness</span><strong>74</strong></div>
            <i><b style={{ width: "74%" }} /></i>
            <div><span>DSA evidence</span><strong>48</strong></div>
            <i><b style={{ width: "48%" }} /></i>
          </div>
          <div className="landing-v2-next-action">
            <span><Target size={18} /></span>
            <div><small>Recommended next move</small><strong>Run a DSA practice round</strong></div>
            <ArrowRight size={17} />
          </div>
        </Reveal>
      </div>

      <Reveal className="landing-v2-intro" delay={80}>
        <span>One space. A clearer path.</span>
        <p>Good preparation should leave behind useful evidence—what you did, what changed, and what to work on next.</p>
      </Reveal>

      <section className="landing-v2-section" id="platform-features">
        <Reveal className="landing-v2-section-heading">
          <p>What you can do</p>
          <h2>Everything you need to prepare with intention.</h2>
        </Reveal>
        <div className="landing-v2-feature-grid">
          {features.map((feature, index) => (
            <Reveal className="landing-v2-feature" delay={index * 65} key={feature.title}>
              <span className="landing-v2-feature-icon">{feature.icon}</span>
              <div><h3>{feature.title}</h3><p>{feature.copy}</p></div>
              <small>{feature.detail}</small>
            </Reveal>
          ))}
        </div>
      </section>

      <section className="landing-v2-section landing-v2-process">
        <Reveal className="landing-v2-section-heading">
          <p>How it works</p>
          <h2>A better loop than practising in the dark.</h2>
        </Reveal>
        <div className="landing-v2-step-grid">
          {steps.map(([number, title, copy], index) => (
            <Reveal className="landing-v2-step" delay={index * 85} key={number}>
              <span>{number}</span><h3>{title}</h3><p>{copy}</p>
            </Reveal>
          ))}
        </div>
      </section>

      <Reveal className="landing-v2-cta">
        <div>
          <p>Ready to start?</p>
          <h2>Practice with direction. Grow with proof.</h2>
        </div>
        <button className="landing-v2-primary" onClick={() => onAuthOpen("signup")}>Create your account <ArrowRight size={17} /></button>
      </Reveal>

      <footer className="landing-v2-footer">
        <div><BrandLogo /></div>
      </footer>
    </section>
  );
}

function Reveal({ children, className = "", delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [isVisible, setVisible] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setVisible(true);
        observer.disconnect();
      }
    }, { threshold: 0.14 });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return <div ref={ref} className={`reveal-item ${isVisible ? "visible" : ""} ${className}`} style={{ transitionDelay: `${delay}ms` }}>{children}</div>;
}
