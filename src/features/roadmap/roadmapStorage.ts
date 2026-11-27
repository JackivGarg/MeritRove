import type { RoleId } from "../../data/roles.ts";
import { buildRoadmap, skillsForRole } from "./planner.ts";

export interface RoadmapProgress {
  known: string[];
  checked: string[];
}

function roadmapKey(roleId: RoleId): string {
  return `meritrove-campus:roadmap:v1:${roleId}`;
}

export function updateRoadmap(roleId: RoleId, known: readonly string[], checked: readonly string[]): RoadmapProgress {
  const selected = skillsForRole(roleId).filter(({ id }) => known.includes(id)).map(({ id }) => id);
  const validChecked = buildRoadmap(roleId, selected).filter(({ id }) => checked.includes(id)).map(({ id }) => id);
  return { known: selected, checked: validChecked };
}

export function loadRoadmap(roleId: RoleId): RoadmapProgress | null {
  try {
    const raw = localStorage.getItem(roadmapKey(roleId));
    const value: unknown = raw ? JSON.parse(raw) : null;
    if (!value || typeof value !== "object" ||
        !("known" in value) || !Array.isArray(value.known) ||
        !("checked" in value) || !Array.isArray(value.checked)) return null;
    return updateRoadmap(roleId, value.known, value.checked);
  } catch {
    return null;
  }
}

export function saveRoadmap(roleId: RoleId, progress: RoadmapProgress): boolean {
  try {
    localStorage.setItem(roadmapKey(roleId), JSON.stringify(progress));
    return true;
  } catch {
    return false;
  }
}
