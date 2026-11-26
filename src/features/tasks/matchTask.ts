import type { RoleId } from "../../data/roles.ts";
import { sampleTaskId, type TaskId } from "../../data/tasks.ts";

const taskByRole: ReadonlyMap<string, TaskId> = new Map<RoleId, TaskId>([
  ["backend", "campus-events-api"],
  ["frontend", "campus-events-board"],
  ["data", "campus-event-survey"],
]);

export function matchTask(roleId: string | null): { taskId: TaskId; isSample: boolean } {
  const taskId = roleId === null ? undefined : taskByRole.get(roleId);
  if (!taskId) return { taskId: sampleTaskId, isSample: true };
  return { taskId, isSample: false };
}
