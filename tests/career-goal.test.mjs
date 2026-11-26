import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { loadCareerGoal, saveCareerGoal } from "../src/lib/storage.ts";

const goalKey = "meritrove-campus:career-goal:v1";
const draftKey = "meritrove-campus:goal-draft:v1";
const entries = new Map();

beforeEach(() => {
  entries.clear();
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: {
      getItem: (key) => entries.get(key) ?? null,
      setItem: (key, value) => entries.set(key, value),
    },
  });
});

test("loads the last confirmed role", () => {
  assert.equal(loadCareerGoal(), null);
  assert.equal(saveCareerGoal("backend"), true);
  assert.equal(loadCareerGoal(), "backend");
  assert.equal(saveCareerGoal("frontend"), true);
  assert.equal(loadCareerGoal(), "frontend");
});

test("recovers a matching Phase 1 draft until a new goal is confirmed", () => {
  entries.set(draftKey, JSON.stringify({ targetRole: "  Backend Intern  " }));
  assert.equal(loadCareerGoal(), "backend");
  assert.equal(saveCareerGoal("data"), true);
  assert.equal(loadCareerGoal(), "data");
});

test("ignores corrupted drafts and unknown role IDs", () => {
  entries.set(goalKey, "removed-role");
  entries.set(draftKey, "{broken");
  assert.equal(loadCareerGoal(), null);
});

test("handles storage failures", () => {
  globalThis.localStorage.getItem = () => { throw new Error("Storage blocked"); };
  globalThis.localStorage.setItem = () => { throw new Error("Storage blocked"); };
  assert.equal(loadCareerGoal(), null);
  assert.equal(saveCareerGoal("backend"), false);
});
