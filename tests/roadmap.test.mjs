import assert from "node:assert/strict";
import { test } from "node:test";
import { roles } from "../src/data/roles.ts";
import { buildRoadmap, skillsForRole } from "../src/features/roadmap/planner.ts";
import { updateRoadmap } from "../src/features/roadmap/roadmapStorage.ts";

test("all supported roles get four concrete weeks", () => {
  for (const { id } of roles) {
    const weeks = buildRoadmap(id, []);
    assert.equal(weeks.length, 4);
    assert.ok(weeks.every((week) => week.title && week.action));
    assert.equal(weeks.at(-1).id, "project:submit");
    assert.equal(new Set(weeks.map(({ id }) => id)).size, 4);
  }
});

test("current skills change the plan and keep check-ins for unchanged actions", () => {
  const [first] = skillsForRole("backend");
  const [, previousSecond] = buildRoadmap("backend", []);
  const updated = updateRoadmap("backend", [first.id, "unknown"], [
    `${first.id}:practice`, previousSecond.id, "unknown",
  ]);
  assert.deepEqual(updated.known, [first.id]);
  assert.deepEqual(updated.checked, [previousSecond.id]);
  assert.equal(buildRoadmap("backend", updated.known)[0].id, previousSecond.id);
});
