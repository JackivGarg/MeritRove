import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import type { CareerProofCard, GitHubReview, LeetCodeReview } from "../../types";
import { ProofResume } from "./ProofResume";
import { ProofWorkshop } from "./ProofWorkshop";
import { DEFAULT_RESUME_LAYOUT, entrySection, moveResumeItem, normalizeResumeLayout, placeRecordedEntry, resumeEntries, safeProofUrl } from "./proofResumeModel";

const proof: CareerProofCard = {
  identity: { name: "Sample Builder", target_role: "Frontend Engineer", track: "frontend" },
  settings: { headline: "An old manual introduction", is_public: false, sharing_note: "Private" },
  signals: { completed_missions: 0, completed_roadmap_milestones: 2, peer_reviews_received: 0, leetcode: { total_solved: 27, profile_score: 10, verified: false } },
  active_mission: null, proofs: [],
  roadmap_milestones: [{ id: 1, title: "Built a small API", phase: "Foundations", completed_at: "2026-09-01T10:00:00Z" }, { id: 2, title: "Completed UI practice", phase: "Projects", completed_at: "2026-09-10T10:00:00Z" }],
};
const noop = () => {};
const defaultLayout = () => normalizeResumeLayout(null);
function render(layout = defaultLayout()) {
  return renderToStaticMarkup(createElement(ProofResume, { proof, layout, entries: resumeEntries(proof, layout) }));
}
const lc = {
  connected: true, connection: { username: "sample", verified: false },
  review: { generated_at: "2026-09-01", stats: { total_solved: 27, active_last_28_days: 12, current_streak: 3, longest_streak: 9 }, difficulty: [{ difficulty: "Easy", solved: 20 }, { difficulty: "Medium", solved: 6 }, { difficulty: "Hard", solved: 1 }], components: [{ key: "consistency", score: 64.6 }], recent_submissions: [
    { title: "Two Sum", slug: "two-sum", status: "Accepted", language: "Python", submitted_at: "2026-09-01" },
    { title: "Two Sum", slug: "two-sum", status: "Accepted", language: "Python", submitted_at: "2026-08-31" },
    { title: "Unfinished", slug: "unfinished", status: "Wrong Answer", language: "Python", submitted_at: null },
  ], milestones: [{ target: 25, reached: true }, { target: 100, reached: true }] },
} as LeetCodeReview;
const baseRepo = { name: "Campus API", full_name: "sample/campus-api", url: "https://github.com/sample/campus-api", description: "A useful API", primary_language: "Python", pushed_at: "2026-09-01", homepage: "https://example.com", is_fork: false, is_empty: false, is_disabled: false };
const gh = { connected: true, connection: { verified: true }, review: {
  generated_at: "2026-09-01", profile: { profile_url: "https://github.com/sample" },
  stats: { maintained_repositories: 4, active_repositories_90_days: 2, active_repositories_365_days: 3, repositories_analyzed: 8, repository_sample_truncated: true },
  components: [{ key: "maintenance_signal", score: 57.9 }],
  public_activity: { events_observed: 30, active_days_observed: 7, repositories_touched: 3, window_start: "2026-08-10T00:00:00Z", window_end: "2026-09-01T00:00:00Z" },
  top_repositories: [baseRepo, { ...baseRepo, full_name: "sample/fork", is_fork: true }, { ...baseRepo, full_name: "sample/empty", is_empty: true }, { ...baseRepo, full_name: "sample/unsafe", url: "javascript:alert(1)" }],
} } as GitHubReview;

describe("recorded-proof workshop", () => {
  it("retains preset segments and preserves a chosen order without duplication", () => {
    expect(defaultLayout().sections).toEqual(DEFAULT_RESUME_LAYOUT.sections);
    expect(normalizeResumeLayout({ sections: ["roadmap", "roadmap", "summary", "now"] }).sections).toEqual(["roadmap", ...DEFAULT_RESUME_LAYOUT.sections.filter((section) => section !== "roadmap")]);
    expect(normalizeResumeLayout({ sections: [] }).sections).toHaveLength(5);
  });
  it("ignores all legacy manual claims and forged record bodies", () => {
    const layout = normalizeResumeLayout({ additions: [{ id: "work:99", title: "Invented accomplishment" }], entries: [{ id: "github:fake", title: "Fake repo" }] });
    expect(layout).not.toHaveProperty("additions");
    expect(render(layout)).not.toContain("Invented accomplishment");
    expect(render(layout)).not.toContain("Fake repo");
    expect(render(layout)).not.toContain("An old manual introduction");
  });
  it("places a known achievement before another one and persists only layout data", () => {
    const layout = defaultLayout();
    const entries = resumeEntries(proof, layout);
    const next = placeRecordedEntry(layout, entries, "roadmap:2", "work", "roadmap:1");
    expect(next.entryOrder.indexOf("roadmap:2")).toBeLessThan(next.entryOrder.indexOf("roadmap:1"));
    expect(entrySection(entries.find((entry) => entry.id === "roadmap:2")!, next)).toBe("work");
    expect(normalizeResumeLayout(JSON.parse(JSON.stringify(next)))).toEqual(next);
    expect(JSON.stringify(next)).not.toContain("Completed UI practice");
  });
  it("rejects unknown dragged IDs and self-drops", () => {
    const layout = defaultLayout(), entries = resumeEntries(proof, layout);
    expect(placeRecordedEntry(layout, entries, "work:fake", "work")).toBe(layout);
    expect(placeRecordedEntry(layout, entries, "roadmap:1", "roadmap", "roadmap:1")).toBe(layout);
  });
  it("removes and restores blocks without changing original achievements or duplicating entries", () => {
    const hidden = normalizeResumeLayout({ hidden: ["roadmap:1"] });
    expect(render(hidden)).not.toContain("Built a small API");
    const restored = placeRecordedEntry(hidden, resumeEntries(proof, hidden), "roadmap:1", "roadmap");
    expect(render(restored)).toContain("Built a small API");
    expect(resumeEntries(proof, restored).filter((entry) => entry.id === "roadmap:1")).toHaveLength(1);
    expect(proof.roadmap_milestones).toHaveLength(2);
  });
  it("supports arrow reordering without mutating the saved layout", () => {
    const order = ["a", "b", "c"];
    expect(moveResumeItem(order, "a", "c")).toEqual(["b", "c", "a"]);
    expect(moveResumeItem(order, "c", "a")).toEqual(["c", "a", "b"]);
    expect(order).toEqual(["a", "b", "c"]);
  });
  it("includes new recorded achievements without restoring explicitly hidden ones", () => {
    const layout = normalizeResumeLayout({ entryOrder: ["roadmap:2"], hidden: ["roadmap:1"] });
    const updated = { ...proof, roadmap_milestones: [...proof.roadmap_milestones, { id: 3, title: "New work", phase: "Projects", completed_at: null }] };
    const visible = resumeEntries(updated, layout).filter((entry) => !layout.hidden.includes(entry.id));
    expect(visible[0].id).toBe("roadmap:2");
    expect(visible.some((entry) => entry.id === "roadmap:3")).toBe(true);
  });
  it("uses LeetCode totals and consistency instead of individual questions or repeated solve milestones", () => {
    const entries = resumeEntries(proof, defaultLayout(), { leetcode: lc });
    expect(entries.some((entry) => entry.title === "Two Sum" || entry.id.startsWith("leetcode:milestone:"))).toBe(false);
    const totals = entries.find((entry) => entry.id === "signals:leetcode")!;
    expect(totals.metrics).toContainEqual({ label: "Total questions solved", value: "27" });
    expect(totals.metrics).toContainEqual({ label: "Medium solved", value: "6" });
    const consistency = entries.find((entry) => entry.id === "leetcode:consistency")!;
    expect(consistency.metrics).toContainEqual({ label: "Active days · last 28", value: "12" });
    expect(consistency.metrics).toContainEqual({ label: "Consistency index", value: "64.6 / 100" });
    expect(consistency.source).toContain("verification pending");
    expect(consistency.scope).toContain("ending at the snapshot");
    expect(consistency.snapshotAt).toBe("2026-09-01");
  });
  it("uses GitHub activity and upkeep summaries, not a list of repositories or a fabricated contribution total", () => {
    const entries = resumeEntries(proof, defaultLayout(), { github: gh });
    expect(entries.filter((entry) => entry.section === "github")).toHaveLength(2);
    expect(entries.some((entry) => entry.title === "Campus API")).toBe(false);
    const activity = entries.find((entry) => entry.id === "github:activity")!;
    expect(activity.metrics).toContainEqual({ label: "Public events observed", value: "30" });
    expect(activity.scope).toContain("bounded public-event sample");
    expect(activity.scope).toContain("not lifetime contributions");
    expect(activity.metrics?.some((metric) => metric.label === "Total contributions")).toBe(false);
    expect(entries.find((entry) => entry.id === "github:maintenance")?.scope).toContain("partial sample");
    expect(safeProofUrl("javascript:alert(1)")).toBe("");
    expect(safeProofUrl("data:text/html,bad")).toBe("");
  });
  it("does not turn unavailable measures into fake zero counts, and retains real zero values", () => {
    const noMetrics = { ...gh, review: { ...gh.review!, stats: undefined, public_activity: null } } as unknown as GitHubReview;
    expect(resumeEntries(proof, defaultLayout(), { github: noMetrics }).some((entry) => entry.section === "github")).toBe(false);
    const zero = { ...lc, review: { ...lc.review!, stats: { ...lc.review!.stats, active_last_28_days: 0, current_streak: 0 }, components: [{ key: "consistency", score: 0 }] } } as LeetCodeReview;
    expect(resumeEntries(proof, defaultLayout(), { leetcode: zero }).find((entry) => entry.id === "leetcode:consistency")?.metrics).toContainEqual({ label: "Consistency index", value: "0 / 100" });
  });
  it("suppresses invalid counts, contradictory difficulty totals and out-of-range indices", () => {
    const invalid = { ...lc, review: { ...lc.review!, stats: { ...lc.review!.stats, active_last_28_days: 99, current_streak: 20, longest_streak: 9 }, difficulty: [{ difficulty: "Easy", solved: 900 }], components: [{ key: "consistency", score: 150 }] } } as LeetCodeReview;
    const entries = resumeEntries(proof, defaultLayout(), { leetcode: invalid });
    expect(entries.find((entry) => entry.id === "signals:leetcode")?.metrics).toHaveLength(1);
    const consistency = entries.find((entry) => entry.id === "leetcode:consistency")!;
    expect(consistency.metrics?.some((metric) => metric.label === "Active days · last 28" || metric.label === "Current streak · days" || metric.label === "Consistency index")).toBe(false);
  });
  it("renders insight values and provenance without counting activity blocks as delivered projects", () => {
    const layout = defaultLayout(), entries = resumeEntries(proof, layout, { github: gh, leetcode: lc });
    const html = renderToStaticMarkup(createElement(ProofResume, { proof, layout, entries }));
    expect(html).toContain("0 delivered builds");
    expect(html).toContain("Total questions solved");
    expect(html).toContain("Snapshot saved");
    expect(html).toContain("bounded public-event sample");
    expect(html).not.toContain("Two Sum");
    expect(html).not.toContain("Campus API");
  });
  it("does not display disconnected integration data", () => {
    const entries = resumeEntries(proof, defaultLayout(), { github: { ...gh, connected: false }, leetcode: { ...lc, connected: false } });
    expect(entries.some((entry) => entry.id.startsWith("github:") || entry.id.startsWith("leetcode:"))).toBe(false);
  });
  it("keeps the portfolio read-only and offers a separate workshop with no creation form", () => {
    const layout = defaultLayout(), entries = resumeEntries(proof, layout);
    const workshop = renderToStaticMarkup(createElement(ProofWorkshop, { layout, entries, disabled: false, onPlace: noop, onHide: noop, onMoveSection: noop, onMoveEntry: noop }));
    expect(workshop).toContain("Achievement library");
    expect(workshop).toContain("Drop recorded achievements here");
    expect(workshop).toContain('draggable="true"');
    expect(workshop).not.toContain("<form");
    expect(workshop).not.toContain("textarea");
    expect(render()).not.toContain("proof-resume-controls");
    expect(render()).toContain("WORK<br/>SPEAKS.");
  });
});
