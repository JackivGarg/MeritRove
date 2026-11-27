import { useEffect, useState } from "react";
import { BadgeCheck, Code2, Compass, FileSearch, Github, MessageSquareText } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { hashParams, navigate } from "../router";
import { GitHubReviewDashboard } from "../features/github/GitHubReviewDashboard";
import { PanelErrorBoundary } from "../components/PanelErrorBoundary";
import { InterviewPracticeDashboard } from "../features/career/InterviewPracticeDashboard";
import { LeetCodeReviewDashboard } from "../features/leetcode/LeetCodeReviewDashboard";
import { CareerMissionHub } from "../features/missions/CareerMissionHub";
import type { CareerDirectionPlan } from "../types";
import "./CareerHiringHeader.css";

export function CareerPage({ onOpenCareerCard, onAddToCard }: { onOpenCareerCard: () => void; onAddToCard: (id: number) => void }) {
  const { token } = useAuth();
  const activeView = hashParams().get("view");
  const [roadmap, setRoadmap] = useState<CareerDirectionPlan | null>(null);
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    api.careerPlan(token).then((result) => {
      if (!cancelled) setRoadmap(result.plan);
    }).catch(() => {
      if (!cancelled) setRoadmap(null);
    });
    return () => { cancelled = true; };
  }, [token]);
  const sections = [
    { icon: <Compass />, eyebrow: "Career dashboard", title: "Direction planner", body: "Turn a role, income goal, or exploration into an evidence-led roadmap you can act on.", action: "Open planner", route: "career-direction" as const },
    { icon: <MessageSquareText />, eyebrow: "One practice workspace", title: "Interview practice", body: "Choose predefined, custom, company, or DSA practice without hunting through separate Career cards.", action: "Open interview practice", route: "career" as const, params: { view: "interviews" } },
    { icon: <FileSearch />, eyebrow: "One resume workspace", title: "Resume dashboard", body: "Run a general ATS review or compare your truthful experience against one job description in the same place.", action: "Open resume dashboard", route: "resume" as const },
    { icon: <Code2 />, eyebrow: "Connected practice", title: "LeetCode Review", body: "Bring public LeetCode activity into an honest review of patterns, consistency, and next practice moves.", action: "Open LeetCode Review", route: "career" as const, params: { view: "leetcode" } },
    { icon: <Github />, eyebrow: "Public portfolio", title: "GitHub Review", body: "Turn your public repositories into a deterministic portfolio dashboard with projects, language mix, and practical next steps.", action: "Open GitHub Review", route: "career" as const, params: { view: "github" } },
  ];
  if (activeView === "interviews") {
    return <InterviewPracticeDashboard />;
  }
  if (activeView === "leetcode") {
    return <LeetCodeReviewDashboard onBack={() => navigate("career")} />;
  }
  if (activeView === "github") {
    return <PanelErrorBoundary title="GitHub Review could not display one saved portfolio field. Return to Career, then open it again after refreshing the page."><GitHubReviewDashboard onBack={() => navigate("career")} /></PanelErrorBoundary>;
  }
  if (activeView === "missions") {
    return <CareerMissionHub onBack={() => navigate("career")} onAddToCard={onAddToCard} />;
  }

  return (
    <section className="page-grid career-page">
      <header className="career-hiring-header">
        <h1>Career</h1>
        <button className="career-card-launch-button" onClick={onOpenCareerCard}><BadgeCheck size={16} />Open Career Card</button>
      </header>
      {roadmap && <section className="panel">
        <div className="panel-header"><div><p className="eyebrow">Your active roadmap</p><h2>{roadmap.goal.selected_role_label}</h2></div><button className="dark-button" onClick={() => navigate("career-direction")}>Open roadmap</button></div>
        {roadmap.next_action ? <p><strong>Next:</strong> {roadmap.next_action.title} · Week {roadmap.next_action.planned_week} · {roadmap.next_action.effort_hours} estimated hours</p> : <p>Every milestone is marked finished. Review your evidence and choose the next goal.</p>}
        <small>Activities marked finished by you are not automatically assessed skill evidence.</small>
      </section>}
      <div className="career-grid">
        {sections.map((section) => <article key={section.title}>
          <span>{section.icon}</span><p className="eyebrow">{section.eyebrow}</p><h2>{section.title}</h2><p>{section.body}</p>
          <button className="ghost-button" onClick={() => navigate(section.route, "params" in section ? section.params : undefined)}>{section.action}</button>
        </article>)}
      </div>
    </section>
  );
}
