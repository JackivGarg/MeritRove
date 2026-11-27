import type { TaskId } from "../../data/tasks.ts";

export interface SubmissionDraft {
  projectUrl: string;
  contribution: string;
}

export interface ProjectSubmission extends SubmissionDraft {
  taskId: TaskId;
  submittedAt: string;
}

export const projectUrlLimit = 2048;
export const contributionLimit = 500;

export function emptySubmissionDraft(): SubmissionDraft {
  return { projectUrl: "", contribution: "" };
}
