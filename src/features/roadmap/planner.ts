import type { RoleId } from "../../data/roles.ts";
import { tasks } from "../../data/tasks.ts";
import { matchTask } from "../tasks/matchTask.ts";

interface Skill {
  id: string;
  label: string;
  practise: string;
  stretch: string;
}

const skills: Record<RoleId, readonly Skill[]> = {
  backend: [
    { id: "http", label: "HTTP routes", practise: "Build one GET route and return sample campus events as JSON.", stretch: "Add category filtering and return a clear response for empty results." },
    { id: "data", label: "Data modelling", practise: "Define event fields and load a small set of sample events.", stretch: "Validate event dates and reject incomplete records." },
    { id: "tests", label: "API testing", practise: "Write checks for a successful request and an invalid category.", stretch: "Test boundary cases and document how to reproduce a failure." },
  ],
  frontend: [
    { id: "layout", label: "Responsive layouts", practise: "Build the event list and make it fit on a phone.", stretch: "Refine the layout and check it at three screen widths." },
    { id: "state", label: "Filtering and state", practise: "Filter your event list by category using a local dataset.", stretch: "Preserve the filter in the page URL so a view can be shared." },
    { id: "a11y", label: "Accessibility", practise: "Add labels and check the filter and event list with a keyboard.", stretch: "Audit focus order and add a useful announcement when the list changes." },
  ],
  data: [
    { id: "clean", label: "Data cleaning", practise: "Clean a small fictional survey dataset and document your assumptions.", stretch: "Write repeatable checks for missing values and duplicate responses." },
    { id: "queries", label: "SQL summaries", practise: "Count responses by event type and preferred time.", stretch: "Break down preferences by student cohort and note small samples." },
    { id: "charts", label: "Communicating results", practise: "Make a chart and write one recommendation it supports.", stretch: "Compare two ways of presenting the results and explain your choice." },
  ],
};

export interface WeeklyStep {
  id: string;
  title: string;
  action: string;
}

export function skillsForRole(roleId: RoleId): readonly Skill[] {
  return skills[roleId];
}

export function buildRoadmap(roleId: RoleId, known: readonly string[]): WeeklyStep[] {
  const task = tasks[matchTask(roleId).taskId];
  const orderedSkills = [
    ...skills[roleId].filter(({ id }) => !known.includes(id)),
    ...skills[roleId].filter(({ id }) => known.includes(id)),
  ];
  const weeks = orderedSkills.map(({ id, label, practise, stretch }) => {
    const familiar = known.includes(id);
    return {
      id: `${id}:${familiar ? "stretch" : "practice"}`,
      title: familiar ? `Go further with ${label.toLowerCase()}` : `Practise ${label.toLowerCase()}`,
      action: familiar ? stretch : practise,
    };
  });
  return [...weeks, {
    id: "project:submit",
    title: "Finish and submit your project",
    action: `Complete “${task.title}”, document your contribution, and add it to your Career Card.`,
  }];
}
