export interface GoalDraft {
  targetRole: string;
}

const draftKey = "meritrove-campus:goal-draft:v1";

export function loadGoalDraft(): GoalDraft {
  try {
    const raw = localStorage.getItem(draftKey);
    const saved: unknown = raw ? JSON.parse(raw) : null;
    if (saved && typeof saved === "object" && "targetRole" in saved &&
        typeof saved.targetRole === "string") {
      return { targetRole: saved.targetRole };
    }
  } catch {
    // A bad draft or unavailable storage still allows editing.
  }
  return { targetRole: "" };
}

export function saveGoalDraft(draft: GoalDraft): boolean {
  try {
    localStorage.setItem(draftKey, JSON.stringify(draft));
    return true;
  } catch {
    return false;
  }
}
