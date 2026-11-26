import { roles, type RoleId } from "../data/roles.ts";

const draftKey = "meritrove-campus:goal-draft:v1";
const goalKey = "meritrove-campus:career-goal:v1";

export function loadCareerGoal(): RoleId | null {
  const stored = readStorage(goalKey);
  const confirmed = roles.find((role) => role.id === stored);
  if (confirmed) return confirmed.id;

  try {
    const raw = readStorage(draftKey);
    const saved: unknown = raw ? JSON.parse(raw) : null;
    if (saved && typeof saved === "object" && "targetRole" in saved &&
        typeof saved.targetRole === "string") {
      const title = saved.targetRole.trim().toLowerCase();
      return roles.find((role) => role.title.toLowerCase() === title)?.id ?? null;
    }
  } catch {
    // A bad draft or unavailable storage still allows editing.
  }
  return null;
}

export function saveCareerGoal(roleId: RoleId): boolean {
  try {
    localStorage.setItem(goalKey, roleId);
    return true;
  } catch {
    return false;
  }
}

function readStorage(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
