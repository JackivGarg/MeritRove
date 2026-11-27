import { tasks, type TaskId } from "../../data/tasks.ts";
import { contributionLimit, projectUrlLimit, type ProjectSubmission, type SubmissionDraft } from "./submission.ts";
import { normalizeContribution, normalizeProjectUrl } from "./validateSubmission.ts";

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

function submissionKey(taskId: TaskId): string {
  return `meritrove-campus:submission:v1:${taskId}`;
}

export function loadSubmission(taskId: TaskId): ProjectSubmission | null {
  const value = readRecord(submissionKey(taskId));
  if (!isDraft(value) || !("submittedAt" in value) || typeof value.submittedAt !== "string" ||
      !Number.isFinite(Date.parse(value.submittedAt))) return null;

  const projectUrl = normalizeProjectUrl(value.projectUrl);
  const contribution = normalizeContribution(value.contribution);
  if (!projectUrl || !contribution) return null;
  return { taskId, projectUrl, contribution, submittedAt: value.submittedAt };
}

export function loadSubmissions(): ProjectSubmission[] {
  return (Object.keys(tasks) as TaskId[]).flatMap((taskId) => {
    const submission = loadSubmission(taskId);
    return submission ? [submission] : [];
  }).sort((a, b) => Date.parse(b.submittedAt) - Date.parse(a.submittedAt));
}

export function completeSubmission(taskId: TaskId, draft: SubmissionDraft): ProjectSubmission | null {
  const projectUrl = normalizeProjectUrl(draft.projectUrl);
  const contribution = normalizeContribution(draft.contribution);
  if (!projectUrl || !contribution) return null;
  const submission = { taskId, projectUrl, contribution, submittedAt: new Date().toISOString() };
  if (!writeRecord(submissionKey(taskId), submission)) return null;
  try {
    localStorage.removeItem(draftKey(taskId));
  } catch {
    // The saved submission takes precedence over an older draft.
  }
  return submission;
}
