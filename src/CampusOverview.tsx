import { ArrowRight, BarChart3, BadgeCheck, Map } from "lucide-react";
import { roles, type RoleId } from "./data/roles";
import { loadRoadmap } from "./features/roadmap/roadmapStorage";

interface ProgressProps {
  goal: RoleId | null;
  completedProjects: number;
}

export function HomePanel({ goal, completedProjects }: ProgressProps) {
  const role = roles.find(({ id }) => id === goal);
  const hasPlan = goal && loadRoadmap(goal);
  const nextStep = !role
    ? { href: "#goal", label: "Choose a career goal" }
    : !hasPlan ? { href: "#roadmap", label: "Build your weekly roadmap" }
      : completedProjects ? { href: "#career-card", label: "Open your Career Card" }
        : { href: "#tasks", label: "Open your practical task" };

  return (
    <>
      <div className="page-heading">
        <h1>Your career home</h1>
        <p>{role ? `Target role: ${role.title}` : "Start with a goal and turn it into work you can show."}</p>
      </div>
      <section className="panel home-next">
        <div>
          <h2>Your next step</h2>
          <p>Plan your practice, finish a campus project, and add it to your Career Card.</p>
        </div>
        <a className="button" href={nextStep.href}>{nextStep.label}<ArrowRight size={16} /></a>
      </section>
      <ReadinessPanel goal={goal} completedProjects={completedProjects} compact />
    </>
  );
}

export function ReadinessPanel({ goal, completedProjects, compact = false }: ProgressProps & { compact?: boolean }) {
  const roadmap = goal ? loadRoadmap(goal) : null;
  const weeks = roadmap?.checked.length ?? 0;
  return (
    <section className="panel" aria-labelledby="readiness-title">
      <h2 id="readiness-title">Placement readiness</h2>
      <p>Track your own check-ins and submitted work as you prepare for your target role.</p>
      <dl className="readiness-stats">
        <div><dt><BarChart3 size={17} /> Weekly check-ins</dt><dd>{weeks} / 4</dd></div>
        <div><dt><BadgeCheck size={17} /> Completed projects</dt><dd>{completedProjects}</dd></div>
      </dl>
      {compact ? <a href="#readiness">Open readiness <ArrowRight size={15} /></a>
        : <a href="#roadmap"><Map size={15} /> {roadmap ? "Review your roadmap" : "Build a roadmap"}</a>}
    </section>
  );
}
