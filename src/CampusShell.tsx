import { useEffect, useState } from "react";
import { BarChart3, BriefcaseBusiness, GraduationCap, Home, Trophy, Users } from "lucide-react";

const tabs = [
  { id: "home", label: "Home", icon: Home },
  { id: "community", label: "Community", icon: Users },
  { id: "readiness", label: "Readiness", icon: BarChart3 },
  { id: "tasks", label: "Tasks", icon: Trophy },
  { id: "career", label: "Career", icon: GraduationCap },
  { id: "hiring", label: "Hiring", icon: BriefcaseBusiness },
] as const;

type Tab = (typeof tabs)[number]["id"];
export type CampusPage = "landing" | Tab;

const parentTab: Record<string, Tab> = {
  "#goal": "career", "#roadmap": "career", "#career-card": "career",
  "#submission": "tasks",
};

function pageFromAnchor(anchor: string): CampusPage {
  return tabs.find(({ id }) => anchor === `#${id}`)?.id ?? parentTab[anchor] ?? "landing";
}

export function useCampusPage() {
  const [anchor, setAnchor] = useState(() => window.location.hash);
  useEffect(() => {
    function updatePage() {
      if (window.location.hash !== "#main-content") setAnchor(window.location.hash);
    }
    window.addEventListener("hashchange", updatePage);
    return () => window.removeEventListener("hashchange", updatePage);
  }, []);
  useEffect(() => {
    const target = anchor && document.getElementById(anchor.slice(1));
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
    if (anchor) document.getElementById("main-content")?.focus({ preventScroll: true });
  }, [anchor]);
  return pageFromAnchor(anchor);
}

export function Wordmark() {
  return <span className="wordmark">MERIT<span>rove</span><small>Learn. Build. Show.</small></span>;
}

export function CampusHeader({ page }: { page: CampusPage }) {
  return (
    <header className="site-header">
      <a href={page === "landing" ? "#" : "#home"} className="brand" aria-label="MERITrove home"><Wordmark /></a>
      {page === "landing" ? (
        <a className="button" href="#home">Open MERITrove</a>
      ) : (
        <>
          <nav aria-label="Main navigation" className="topnav">
            {tabs.map(({ id, label, icon: Icon }) => (
              <a key={id} href={`#${id}`} aria-current={page === id ? "page" : undefined}>
                <Icon size={16} aria-hidden="true" /> {label}
              </a>
            ))}
          </nav>
          <a className="secondary-button button header-card" href="#career-card">Career Card</a>
        </>
      )}
    </header>
  );
}
