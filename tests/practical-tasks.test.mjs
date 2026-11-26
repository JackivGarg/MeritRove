import assert from "node:assert/strict";
import { test } from "node:test";
import { roles } from "../src/data/roles.ts";
import { sampleTaskId, tasks } from "../src/data/tasks.ts";
import { matchTask } from "../src/features/tasks/matchTask.ts";
import {
  loadStartedTask, saveStartedTask, saveCareerGoal,
} from "../src/lib/storage.ts";

test("each supported role receives a distinct task with acceptance criteria", () => {
  const recommendations = roles.map((role) => {
    const match = matchTask(role.id);
    assert.equal(match.isSample, false);
    assert.equal(tasks[match.taskId].role, role.title);
    assert.ok(tasks[match.taskId].deliverables.length > 0);
    return match.taskId;
  });
  assert.equal(new Set(recommendations).size, roles.length);
});

test("a missing or unknown goal returns the sample", () => {
  for (const roleId of [null, "", "unknown", "constructor"]) {
    assert.deepEqual(matchTask(roleId), { taskId: sampleTaskId, isSample: true });
  }
});

test("a started task survives a goal change and invalid stored task IDs are ignored", () => {
  const entries = new Map();
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: {
      getItem: (key) => entries.get(key) ?? null,
      setItem: (key, value) => entries.set(key, value),
    },
  });
  assert.equal(loadStartedTask(), null);
  const { taskId } = matchTask("backend");
  assert.equal(saveStartedTask(taskId), true);
  assert.equal(saveCareerGoal("frontend"), true);
  assert.equal(loadStartedTask(), taskId);
  entries.set("meritrove-campus:started-task:v1", "constructor");
  assert.equal(loadStartedTask(), null);
});
