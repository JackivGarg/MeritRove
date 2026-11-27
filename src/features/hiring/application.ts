import type { TaskId } from "../../data/tasks.ts";
import type { ProjectSubmission } from "../submission/submission.ts";
import { matchTask } from "../tasks/matchTask.ts";
import { sampleListings, type ListingId } from "./listings.ts";

export function findApplicationEvidence(
  listingId: ListingId,
  submissions: readonly ProjectSubmission[],
): ProjectSubmission | undefined {
  const { taskId } = matchTask(sampleListings[listingId].roleId);
  return submissions.find((submission) => submission.taskId === taskId);
}

function applicationKey(listingId: ListingId): string {
  return `meritrove-campus:demo-application:v1:${listingId}`;
}

export function loadApplication(listingId: ListingId): TaskId | null {
  const { taskId } = matchTask(sampleListings[listingId].roleId);
  try {
    return localStorage.getItem(applicationKey(listingId)) === taskId ? taskId : null;
  } catch {
    return null;
  }
}

export function saveApplication(listingId: ListingId, evidence: ProjectSubmission): boolean {
  if (!findApplicationEvidence(listingId, [evidence])) return false;
  try {
    localStorage.setItem(applicationKey(listingId), evidence.taskId);
    return true;
  } catch {
    return false;
  }
}
