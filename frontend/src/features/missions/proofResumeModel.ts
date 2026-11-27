import type { CareerProofCard, GitHubReview, LeetCodeReview } from "../../types";

export const RESUME_SECTIONS = {
  work: "Projects & delivered work",
  github: "GitHub effort & contribution",
  roadmap: "Completed milestones",
  signals: "Coding consistency & community",
  capabilities: "Skills demonstrated",
};
export type ResumeSection = keyof typeof RESUME_SECTIONS;
export interface ResumeEntry {
  id: string;
  section: ResumeSection;
  title: string;
  detail: string;
  date: string;
  source: string;
  links: { label: string; url: string }[];
  metrics?: { label: string; value: string }[];
  scope?: string;
  snapshotAt?: string;
}
export interface ResumeLayout {
  sections: ResumeSection[];
  hidden: string[];
  entryOrder: string[];
  placements: Record<string, ResumeSection>;
}
export const DEFAULT_RESUME_LAYOUT: ResumeLayout = {
  sections: ["work", "github", "signals", "roadmap", "capabilities"], hidden: [], entryOrder: [], placements: {},
};

export function safeProofUrl(value: string): string {
  try {
    const url = new URL(value);
    return ["https:", "http:"].includes(url.protocol) ? url.href : "";
  } catch { return ""; }
}
const isSection = (value: unknown): value is ResumeSection => typeof value === "string" && Object.hasOwn(RESUME_SECTIONS, value);
const strings = (value: unknown): string[] => Array.isArray(value) ? [...new Set(value.filter((item): item is string => typeof item === "string"))] : [];

export function normalizeResumeLayout(value: unknown): ResumeLayout {
  if (!value || typeof value !== "object" || Array.isArray(value)) return structuredClone(DEFAULT_RESUME_LAYOUT);
  const data = value as Record<string, unknown>;
  const requested = Array.isArray(data.sections) ? [...new Set(data.sections.filter(isSection))] : [];
  const sections = [...requested, ...DEFAULT_RESUME_LAYOUT.sections.filter((section) => !requested.includes(section))];
  const placements: Record<string, ResumeSection> = {};
  if (data.placements && typeof data.placements === "object" && !Array.isArray(data.placements)) {
    for (const [id, section] of Object.entries(data.placements)) if (isSection(section) && /^(work|roadmap|signals|capability|github|leetcode):/.test(id)) placements[id] = section;
  }
  // Legacy user-authored entries are deliberately never imported into the evidence library.
  return { sections, hidden: strings(data.hidden), entryOrder: strings(data.entryOrder), placements };
}

export function moveResumeItem<T>(items: T[], source: T, target: T): T[] {
  const from = items.indexOf(source), to = items.indexOf(target);
  if (from < 0 || to < 0 || from === to) return items;
  const next = [...items];
  next.splice(from, 1);
  next.splice(to, 0, source);
  return next;
}

function dateLabel(value: string | null) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString(undefined, { month: "short", year: "numeric" });
}

export interface ConnectedProofSources { github?: GitHubReview | null; leetcode?: LeetCodeReview | null; }

function validCount(value: unknown, max = Number.MAX_SAFE_INTEGER): value is number { return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 && value <= max; }
function countMetric(label: string, value: unknown, max = Number.MAX_SAFE_INTEGER) { return validCount(value, max) ? [{ label, value: value.toLocaleString() }] : []; }
function scoreMetric(label: string, value: unknown) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 100 ? [{ label, value: `${value.toLocaleString(undefined, { maximumFractionDigits: 1 })} / 100` }] : [];
}
export function proofSnapshotDate(value: string | null | undefined) {
  const date = value ? new Date(value) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) : "Date not recorded";
}

export function resumeEntries(proof: CareerProofCard, layout: ResumeLayout, connected: ConnectedProofSources = {}): ResumeEntry[] {
  const entries: ResumeEntry[] = proof.proofs.map((item) => ({
    id: `work:${item.assignment_id}`, section: "work", title: item.title,
    detail: [item.competency, item.submission.reflection].filter(Boolean).join(" — "),
    date: dateLabel(item.completed_at), source: "Platform-recorded delivery · attached evidence, not a quality grade",
    links: [{ label: "Repository", url: item.submission.repository_url }, { label: "Live project", url: item.submission.deployment_url }, { label: "Demo", url: item.submission.demo_url }].filter((link) => Boolean(link.url)).map((link) => ({ label: link.label, url: safeProofUrl(link.url!) })).filter((link) => link.url),
  }));
  entries.push(...proof.roadmap_milestones.map((item): ResumeEntry => ({ id: `roadmap:${item.id}`, section: "roadmap", title: item.title, detail: item.phase, date: dateLabel(item.completed_at), source: "Recorded milestone completion · not independently assessed", links: [] })));
  const lc = connected.leetcode?.connected ? connected.leetcode.review : null;
  const lcVerified = lc ? Boolean(connected.leetcode?.connection?.verified) : Boolean(proof.signals.leetcode?.verified);
  const lcSource = lcVerified ? "Verified public profile signal" : "Public snapshot · verification pending";
  const solved = lc ? lc.stats.total_solved : proof.signals.leetcode?.total_solved;
  const difficulties = lc?.difficulty || [];
  const completeSplit = ["Easy", "Medium", "Hard"].every((name) => difficulties.filter((item) => item.difficulty === name && validCount(item.solved)).length === 1) && difficulties.reduce((total, item) => total + item.solved, 0) === solved;
  const lcLinks = connected.leetcode?.connection ? [{ label: "LeetCode profile", url: `https://leetcode.com/u/${encodeURIComponent(connected.leetcode.connection.username)}/` }] : [];
  if (typeof solved === "number" && Number.isSafeInteger(solved) && solved > 0) entries.push({
    id: "signals:leetcode", section: "signals", title: "LeetCode problem-solving record", detail: "A summary of recorded problem-solving effort, not a list of individual submissions.", date: lc ? dateLabel(lc.generated_at) : "", source: lcSource, links: lcLinks,
    metrics: [...countMetric("Total questions solved", solved), ...(completeSplit ? difficulties.flatMap((item) => countMetric(`${item.difficulty} solved`, item.solved)) : [])],
    scope: "Solved totals come from the saved public profile. They do not prove interview performance or independent authorship.", snapshotAt: lc?.generated_at,
  });
  if (lc) {
    const consistency = (lc.components || []).find((item) => item.key === "consistency")?.score;
    const streaksAgree = !validCount(lc.stats.longest_streak) || !validCount(lc.stats.current_streak) || lc.stats.current_streak <= lc.stats.longest_streak;
    const indexInputsValid = validCount(lc.stats.active_last_28_days, 28) && validCount(lc.stats.current_streak) && streaksAgree;
    const metrics = [...countMetric("Active days · last 28", lc.stats.active_last_28_days, 28), ...(streaksAgree ? countMetric("Current streak · days", lc.stats.current_streak) : []), ...countMetric("Longest streak · days", lc.stats.longest_streak), ...(indexInputsValid ? scoreMetric("Consistency index", consistency) : [])];
    if (metrics.length) entries.push({ id: "leetcode:consistency", section: "signals", title: "LeetCode consistency", detail: "How regularly practice shows up, using the existing calculated consistency insight.", date: dateLabel(lc.generated_at), source: lcSource, links: lcLinks, metrics,
      scope: "Last 28 days ending at the snapshot, not today. The index combines active practice days and current streak; it is not a hiring or skill score.", snapshotAt: lc.generated_at });
  }
  const gh = connected.github?.connected ? connected.github.review : null;
  if (gh) {
    const ghSource = connected.github?.connection?.verified ? "Verified profile · public activity snapshot" : "Connected public GitHub snapshot · ownership verification pending";
    const profileUrl = safeProofUrl(gh.profile?.profile_url || "");
    const links = profileUrl ? [{ label: "GitHub profile", url: profileUrl }] : [];
    const activity = gh.public_activity;
    if (activity) {
      const metrics = [...countMetric("Public events observed", activity.events_observed), ...countMetric("Active days observed", activity.active_days_observed), ...countMetric("Repositories touched", activity.repositories_touched)];
      if (metrics.length) entries.push({ id: "github:activity", section: "github", title: "GitHub public activity", detail: "Recorded public activity and the days on which it was visible.", date: dateLabel(gh.generated_at), source: ghSource, links, metrics,
        scope: `Observed window: ${proofSnapshotDate(activity.window_start)} – ${proofSnapshotDate(activity.window_end)}. This is a bounded public-event sample, not lifetime contributions, a complete contribution-calendar total, or private activity.`, snapshotAt: gh.generated_at });
    }
    const stats = gh.stats;
    if (stats) {
      const maintenance = (gh.components || []).find((item) => item.key === "maintenance_signal")?.score;
      const metrics = [...countMetric("Maintained originals", stats.maintained_repositories), ...countMetric("Projects updated · 90 days", stats.active_repositories_90_days), ...countMetric("Projects updated · 365 days", stats.active_repositories_365_days), ...scoreMetric("Maintenance index", maintenance)];
      if (metrics.length) entries.push({ id: "github:maintenance", section: "github", title: "GitHub project upkeep", detail: "A summary of sustained work on maintained original projects, rather than every repository.", date: dateLabel(gh.generated_at), source: ghSource, links, metrics,
        scope: `${typeof stats.repositories_analyzed === "number" ? `${stats.repositories_analyzed} repositories reviewed` : "Saved repository sample"}${stats.repository_sample_truncated ? " · partial sample" : ""}. Updated counts use repository push timestamps relative to the snapshot; they do not prove who authored each push. This is not a code-quality score.`, snapshotAt: gh.generated_at });
    }
  }
  if (proof.signals.peer_reviews_received) entries.push({ id: "signals:reviews", section: "signals", title: `${proof.signals.peer_reviews_received} peer reviews received`, detail: "Feedback on submitted practical work", date: "", source: "Platform-recorded peer feedback · not a technical grade", links: [] });
  const competencies = [...new Set(proof.proofs.map((item) => item.competency.trim()).filter(Boolean))];
  entries.push(...competencies.map((name): ResumeEntry => ({ id: `capability:${name}`, section: "capabilities", title: name, detail: "Demonstrated through delivered task work", date: "", source: "Derived from platform delivery records", links: [] })));
  // New platform achievements remain visible automatically; only explicitly hidden IDs stay out.
  const positions = new Map(layout.entryOrder.map((id, index) => [id, index]));
  return Array.from(new Map(entries.map((entry) => [entry.id, entry])).values()).sort((a, b) => (positions.get(a.id) ?? Number.MAX_SAFE_INTEGER) - (positions.get(b.id) ?? Number.MAX_SAFE_INTEGER));
}

export function entrySection(entry: ResumeEntry, layout: ResumeLayout): ResumeSection { return layout.placements[entry.id] || entry.section; }

// Only identifiers from the current server-derived library may be placed on the card.
export function placeRecordedEntry(layout: ResumeLayout, library: ResumeEntry[], id: string, section: ResumeSection, beforeId?: string): ResumeLayout {
  if (!library.some((entry) => entry.id === id) || !isSection(section) || beforeId === id) return layout;
  const order = library.map((entry) => entry.id).filter((entryId) => entryId !== id);
  const target = beforeId ? order.indexOf(beforeId) : -1;
  order.splice(target >= 0 ? target : order.length, 0, id);
  return { ...layout, placements: { ...layout.placements, [id]: section }, hidden: layout.hidden.filter((entryId) => entryId !== id), entryOrder: order };
}
