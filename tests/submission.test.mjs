import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { completeSubmission, loadSubmission, loadSubmissionDraft, loadSubmissions, saveSubmissionDraft } from "../src/features/submission/submissionStorage.ts";
import { normalizeProjectUrl } from "../src/features/submission/validateSubmission.ts";

const api = "campus-events-api";
const board = "campus-events-board";
const draft = { projectUrl: "https://example.org/project", contribution: "Built the filter endpoint." };
const records = new Map();

beforeEach(() => {
  records.clear();
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: {
      getItem: (key) => records.get(key) ?? null,
      setItem: (key, value) => records.set(key, value),
      removeItem: (key) => records.delete(key),
    },
  });
});

test("rejects unsupported, credentialed, and oversized project links", () => {
  for (const link of ["javascript:alert(1)", "example.org", "https://user:pass@example.org", "https://", "https://example.org/" + "a".repeat(2050)]) {
    assert.equal(normalizeProjectUrl(link), null);
  }
  assert.equal(normalizeProjectUrl("  https://example.org/project  "), draft.projectUrl);
});

test("keeps an incomplete draft scoped to its task", () => {
  const incomplete = { ...draft, contribution: "" };
  assert.equal(saveSubmissionDraft(api, incomplete), true);
  assert.deepEqual(loadSubmissionDraft(api), incomplete);
  assert.equal(loadSubmissionDraft(board), null);
  assert.equal(completeSubmission(api, incomplete), null);
  assert.deepEqual(loadSubmissions(), []);
});

test("completes a valid submission and reloads it independently of its draft", () => {
  assert.equal(saveSubmissionDraft(api, draft), true);
  const saved = completeSubmission(api, draft);
  assert.ok(saved);
  assert.deepEqual(loadSubmission(api), saved);
  assert.deepEqual(loadSubmissions(), [saved]);
  assert.equal(loadSubmissionDraft(api), null);
});

test("does not mark a task complete when storage fails", () => {
  globalThis.localStorage.setItem = () => { throw new Error("Storage blocked"); };
  assert.equal(completeSubmission(api, draft), null);
  assert.equal(loadSubmission(api), null);
});
