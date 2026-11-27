import { describe, expect, it } from "vitest";
import { buildReadinessHistoryModel } from "./ReadinessHistoryChart";
import type { ReadinessHistoryPoint } from "../../types";

function point(id: number, score: number | null): ReadinessHistoryPoint {
  return { snapshot_id: id, overall_score: score, confidence: "medium", evidence_count: id, algorithm_version: "readiness-v2", generated_at: `2026-09-0${id}T10:00:00` };
}

describe("readiness history chart model", () => {
  it("excludes unscored snapshots and calculates a stable score change", () => {
    const model = buildReadinessHistoryModel([point(1, null), point(2, 62.4), point(3, 74.8)]);
    expect(model.points.map((item) => item.snapshot_id)).toEqual([2, 3]);
    expect(model.change).toBe(12.4);
    expect(model.line.split(" ")).toHaveLength(2);
  });

  it("uses the fixed zero-to-one-hundred scale", () => {
    const model = buildReadinessHistoryModel([point(1, 50)]);
    expect(model.y(100)).toBeLessThan(model.y(50));
    expect(model.y(50)).toBeLessThan(model.y(0));
    expect(model.x(0)).toBeGreaterThan(42);
  });
});
