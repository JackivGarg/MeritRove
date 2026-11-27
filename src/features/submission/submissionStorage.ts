import type { TaskId } from "../../data/tasks.ts";
import { contributionLimit, projectUrlLimit, type SubmissionDraft } from "./submission.ts";

function readRecord(key: string): unknown {
  try {
    const value = localStorage.getItem(key);
    return value ? JSON.parse(value) : null;
  } catch {
    return null;
  }
}

function writeRecord(key: string, value: SubmissionDraft): boolean {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

function isDraft(value: unknown): value is SubmissionDraft {
  return Boolean(value && typeof value === "object" &&
    "projectUrl" in value && typeof value.projectUrl === "string" &&
    value.projectUrl.length <= projectUrlLimit &&
    "contribution" in value && typeof value.contribution === "string" &&
    value.contribution.length <= contributionLimit);
}

function draftKey(taskId: TaskId): string {
  return `meritrove-campus:submission-draft:v1:${taskId}`;
}

export function loadSubmissionDraft(taskId: TaskId): SubmissionDraft | null {
  const value = readRecord(draftKey(taskId));
  return isDraft(value) ? value : null;
}

export function saveSubmissionDraft(taskId: TaskId, draft: SubmissionDraft): boolean {
  return isDraft(draft) && writeRecord(draftKey(taskId), draft);
}
