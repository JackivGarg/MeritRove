import type {
  AuthResponse,
  ChatAnswer,
  CandidateProfile,
  CandidateProfileUpdate,
  CareerActivity,
  GitHubConnectResponse,
  GitHubReview,
  LeetCodeConnectResponse,
  LeetCodeReview,
  CareerPlanCurrentResponse,
  CareerMarketDashboard,
  CareerMarketObservatory,
  CareerMarketClaimPreview,
  CareerPlanInput,
  CareerDirectionPlan,
  CareerLearningCatalog,
  CareerLearningCurrent,
  CareerLearningQuality,
  CareerLearningReviewQueue,
  CareerMilestoneStatus,
  CareerMissionAssignment,
  CareerMissionDashboard,
  CareerMissionGallery,
  CareerMissionReviewSignal,
  CareerMissionSubmissionInput,
  CareerProofCard,
  CompanyCatalog,
  CompanyPreview,
  CommunityPost,
  InterviewInsights,
  InterviewTemplate,
  CommunityComment,
  CommunityCircle,
  CommunityCircleCatalog,
  CommunityCircleDetail,
  CommunityCircleInput,
  CommunityCircleMessage,
  CommunityDetail,
  CommunityFeedDetail,
  CommunitySummary,
  PlacementReadiness,
  ReadinessHistoryPoint,
  PlatformEvent,
  PrepareDraft,
  PrepareResponse,
  ResumeReviewHistoryItem,
  ResumeReviewDetail,
  SessionSummary,
  StandaloneResumeReview
} from "../types";
import { apiEndpoints } from "./endpoints";

export const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const SHARED_CACHE_PREFIX = "interviewer.shared.v1.";
const SESSION_CACHE_RETENTION_MS = 8 * 60 * 60 * 1000;
const inFlightSessionRequests = new Map<string, Promise<unknown>>();
let sessionCacheGeneration = 0;

interface SessionCacheEntry<T> {
  storedAt: number;
  value: T;
}

function sessionCacheGet<T>(key: string): SessionCacheEntry<T> | null {
  try {
    const raw = sessionStorage.getItem(`${SHARED_CACHE_PREFIX}${key}`);
    if (!raw) return null;
    const entry = JSON.parse(raw) as SessionCacheEntry<T>;
    if (!entry || typeof entry.storedAt !== "number" || Date.now() - entry.storedAt > SESSION_CACHE_RETENTION_MS) {
      sessionStorage.removeItem(`${SHARED_CACHE_PREFIX}${key}`);
      return null;
    }
    return entry;
  } catch {
    return null;
  }
}

function sessionCacheSet<T>(key: string, value: T): void {
  try {
    sessionStorage.setItem(`${SHARED_CACHE_PREFIX}${key}`, JSON.stringify({ storedAt: Date.now(), value } satisfies SessionCacheEntry<T>));
  } catch {
    // Storage limits must not affect API behavior.
  }
}

export function clearSharedSessionCache(): void {
  sessionCacheGeneration += 1;
  try {
    Object.keys(sessionStorage)
      .filter((key) => key.startsWith(SHARED_CACHE_PREFIX))
      .forEach((key) => sessionStorage.removeItem(key));
  } catch {
    // Ignore unavailable browser storage.
  }
  inFlightSessionRequests.clear();
}

export function invalidateSharedSessionCache(...prefixes: string[]): void {
  try {
    Object.keys(sessionStorage)
      .filter((key) => key.startsWith(SHARED_CACHE_PREFIX) && prefixes.some((prefix) => key.slice(SHARED_CACHE_PREFIX.length).startsWith(prefix)))
      .forEach((key) => sessionStorage.removeItem(key));
  } catch {
    // Storage limits must not affect API behavior.
  }
  for (const key of inFlightSessionRequests.keys()) {
    if (prefixes.some((prefix) => key.startsWith(prefix))) inFlightSessionRequests.delete(key);
  }
}

function refreshSessionRequest<T>(key: string, requestFn: () => Promise<T>): Promise<T> {
  const pending = inFlightSessionRequests.get(key) as Promise<T> | undefined;
  if (pending) return pending;
  const generation = sessionCacheGeneration;
  const request = requestFn().then((value) => {
    // An account transition may happen while this request is in flight.
    // Never let the old identity repopulate the new identity's cache.
    if (generation === sessionCacheGeneration && inFlightSessionRequests.get(key) === request) sessionCacheSet(key, value);
    return value;
  }).finally(() => {
    // Do not let an older completion remove a newer request for this key.
    if (inFlightSessionRequests.get(key) === request) inFlightSessionRequests.delete(key);
  });
  inFlightSessionRequests.set(key, request);
  return request;
}

function tokenCacheScope(token: string): string {
  try {
    const encoded = token.split(".")[1]?.replace(/-/g, "+").replace(/_/g, "/");
    const payload = JSON.parse(atob(encoded)) as { candidate_id?: number | string };
    if (payload.candidate_id !== undefined) return String(payload.candidate_id);
  } catch {
    // A malformed token will fail at the API; keep its cache namespace isolated meanwhile.
  }
  let hash = 0;
  for (let index = 0; index < token.length; index += 1) hash = ((hash << 5) - hash + token.charCodeAt(index)) | 0;
  return `token-${Math.abs(hash)}`;
}

function scopedCacheKey(token: string, key: string): string {
  return `${key}:account:${tokenCacheScope(token)}`;
}

async function cachedSessionRequest<T>(
  key: string,
  requestFn: () => Promise<T>,
  refreshAfterMs = 5 * 60 * 1000,
  onBackgroundUpdate?: (value: T) => void
): Promise<T> {
  const cached = sessionCacheGet<T>(key);
  if (cached !== null) {
    // Keep tab changes instant: stale data remains visible while a single
    // background request refreshes it for the next navigation.
    if (Date.now() - cached.storedAt > refreshAfterMs) {
      void refreshSessionRequest(key, requestFn).then(onBackgroundUpdate).catch(() => undefined);
    }
    return cached.value;
  }
  return refreshSessionRequest(key, requestFn);
}

export function getWebSocketBaseUrl() {
  if (API_BASE_URL.startsWith("https://")) return API_BASE_URL.replace("https://", "wss://") + apiEndpoints.interview.websocketBase;
  if (API_BASE_URL.startsWith("http://")) return API_BASE_URL.replace("http://", "ws://") + apiEndpoints.interview.websocketBase;
  return `ws://${API_BASE_URL}${apiEndpoints.interview.websocketBase}`;
}

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      message = payload.detail || message;
    } catch {
      // Keep the generic message.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const api = {
  login(email: string, password: string) {
    return request<AuthResponse>(apiEndpoints.auth.login, {
      method: "POST",
      body: JSON.stringify({ email, password })
    });
  },

  signup(name: string, email: string, password: string, phone?: string) {
    return request(apiEndpoints.auth.signupCandidate, {
      method: "POST",
      body: JSON.stringify({ name, email, password, phone })
    });
  },

  me(token: string) {
    return request<{ status: string; role: string; user_id: number; candidate_id: number; username: string; email?: string }>(apiEndpoints.account.me, {}, token);
  },

  templates(token: string) {
    return cachedSessionRequest(scopedCacheKey(token, "templates"), () => request<InterviewTemplate[]>(apiEndpoints.interview.templates, {}, token), 24 * 60 * 60 * 1000);
  },

  companyCatalog(token: string) {
    return cachedSessionRequest(scopedCacheKey(token, "company-catalog"), () => request<CompanyCatalog>(apiEndpoints.companyMode.catalog, {}, token), 24 * 60 * 60 * 1000);
  },

  companyPreview(token: string, company: string, roleKey?: string) {
    const query = roleKey ? `?role_key=${encodeURIComponent(roleKey)}` : "";
    const cacheKey = `company-preview:${company.trim().toLowerCase()}:${roleKey?.trim().toLowerCase() || "none"}`;
    return cachedSessionRequest(scopedCacheKey(token, cacheKey), () => request<CompanyPreview>(`${apiEndpoints.companyMode.preview(company)}${query}`, {}, token), 6 * 60 * 60 * 1000);
  },

  sessions(token: string) {
    return request<SessionSummary[]>(apiEndpoints.account.interviewSessions, {}, token);
  },

  readiness(token: string) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:readiness"), () => request<PlacementReadiness>(apiEndpoints.readiness, {}, token), 45 * 1000);
  },

  readinessHistory(token: string) {
    return request<{ history: ReadinessHistoryPoint[]; count: number }>(apiEndpoints.readinessHistory, {}, token);
  },

  refreshReadiness(token: string) {
    invalidateSharedSessionCache("candidate:readiness", "candidate:career-activity");
    return request<PlacementReadiness & { refreshed: boolean }>(apiEndpoints.readinessRefresh, { method: "POST" }, token);
  },

  profile(token: string) {
    return request<CandidateProfile>(apiEndpoints.profile, {}, token);
  },

  updateProfile(token: string, profile: Partial<CandidateProfileUpdate>) {
    return request<CandidateProfile>(apiEndpoints.profile, {
      method: "PATCH",
      body: JSON.stringify(profile)
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:profile", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  communities(token: string, onBackgroundUpdate?: (value: { communities: CommunitySummary[] }) => void) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:community-catalog"), () => request<{ communities: CommunitySummary[] }>(apiEndpoints.community.catalog, {}, token), 5 * 60 * 1000, onBackgroundUpdate);
  },

  circles(token: string, filters: { scope?: "all" | "eligible" | "ineligible" | "joined" | "owned" | "invited"; visibility?: "all" | "public" | "private"; query?: string } = {}, onBackgroundUpdate?: (value: CommunityCircleCatalog) => void) {
    const params = new URLSearchParams();
    if (filters.scope && filters.scope !== "all") params.set("scope", filters.scope);
    if (filters.visibility && filters.visibility !== "all") params.set("visibility", filters.visibility);
    if (filters.query?.trim()) params.set("q", filters.query.trim());
    const suffix = params.size ? `?${params.toString()}` : "";
    return cachedSessionRequest(scopedCacheKey(token, `candidate:community-circles:${suffix}`), () => request<CommunityCircleCatalog>(`${apiEndpoints.community.circles.catalog}${suffix}`, {}, token), 2 * 60 * 1000, onBackgroundUpdate);
  },

  circle(token: string, circleId: number, onBackgroundUpdate?: (value: { circle: CommunityCircleDetail }) => void) {
    return cachedSessionRequest(scopedCacheKey(token, `candidate:community-circle:${circleId}`), () => request<{ circle: CommunityCircleDetail }>(apiEndpoints.community.circles.detail(circleId), {}, token), 90 * 1000, onBackgroundUpdate);
  },

  createCircle(token: string, input: CommunityCircleInput) {
    return request<{ circle: CommunityCircleDetail }>(apiEndpoints.community.circles.catalog, {
      method: "POST",
      body: JSON.stringify(input)
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circles", "candidate:community-circle");
      return result;
    });
  },

  joinCircle(token: string, circleId: number) {
    return request<{ circle: CommunityCircleDetail; joined: boolean }>(apiEndpoints.community.circles.membership(circleId), { method: "POST" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circles", "candidate:community-circle");
      return result;
    });
  },

  leaveCircle(token: string, circleId: number) {
    return request<{ left: boolean; circle_id: number }>(apiEndpoints.community.circles.membership(circleId), { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circles", "candidate:community-circle");
      return result;
    });
  },

  inviteToCircle(token: string, circleId: number, email: string) {
    return request<{ invited: boolean; candidate_name: string }>(apiEndpoints.community.circles.invitations(circleId), {
      method: "POST",
      body: JSON.stringify({ email })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circles", "candidate:community-circle");
      return result;
    });
  },

  acceptCircleInvitation(token: string, circleId: number) {
    return request<{ circle: CommunityCircleDetail; joined: boolean }>(apiEndpoints.community.circles.acceptInvitation(circleId), { method: "POST" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circles", "candidate:community-circle");
      return result;
    });
  },

  addCircleMember(token: string, circleId: number, email: string) {
    return request<{ added: boolean; candidate_name: string; circle: CommunityCircleDetail }>(apiEndpoints.community.circles.members(circleId), {
      method: "POST",
      body: JSON.stringify({ email })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circles", "candidate:community-circle");
      return result;
    });
  },

  removeCircleMember(token: string, circleId: number, candidateId: number) {
    return request<{ removed: boolean; candidate_id: number }>(apiEndpoints.community.circles.member(circleId, candidateId), { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circles", "candidate:community-circle");
      return result;
    });
  },

  createCircleMessage(token: string, circleId: number, body: string) {
    return request<{ message: CommunityCircleMessage }>(apiEndpoints.community.circles.messages(circleId), {
      method: "POST",
      body: JSON.stringify({ body })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circle");
      return result;
    });
  },

  deleteCircleMessage(token: string, circleId: number, messageId: number) {
    return request<{ deleted: boolean; message_id: number }>(apiEndpoints.community.circles.message(circleId, messageId), { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community-circle");
      return result;
    });
  },

  community(token: string, slug: string, options: { beforeId?: number; query?: string; tag?: string; sort?: "recent" | "popular"; onBackgroundUpdate?: (value: CommunityDetail) => void } = {}) {
    const params = new URLSearchParams();
    if (options.beforeId) params.set("before_id", String(options.beforeId));
    if (options.query) params.set("q", options.query);
    if (options.tag) params.set("tag", options.tag);
    if (options.sort) params.set("sort", options.sort);
    const suffix = params.size ? `?${params.toString()}` : "";
    const cacheKey = `candidate:community-detail:${slug}:${suffix}`;
    return cachedSessionRequest(scopedCacheKey(token, cacheKey), () => request<CommunityDetail>(`${apiEndpoints.community.detail(slug)}${suffix}`, {}, token), 90 * 1000, options.onBackgroundUpdate);
  },

  communityFeed(token: string, options: { beforeId?: number; onBackgroundUpdate?: (value: CommunityFeedDetail) => void } = {}) {
    const suffix = options.beforeId ? `?before_id=${options.beforeId}` : "";
    return cachedSessionRequest(scopedCacheKey(token, `candidate:community-feed:${suffix}`), () => request<CommunityFeedDetail>(`${apiEndpoints.community.feed}${suffix}`, {}, token), 20 * 1000, options.onBackgroundUpdate);
  },

  joinCommunity(token: string, slug: string) {
    return request<{ joined: boolean; member_role: string }>(apiEndpoints.community.membership(slug), { method: "POST" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  leaveCommunity(token: string, slug: string) {
    return request<{ joined: boolean }>(apiEndpoints.community.membership(slug), { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  createCommunityPost(token: string, slug: string, title: string, body: string, tags: string[] = []) {
    return request<CommunityPost>(apiEndpoints.community.posts(slug), {
      method: "POST",
      body: JSON.stringify({ title, body, tags })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  communityPost(token: string, postId: number) {
    return request<{ post: CommunityPost }>(apiEndpoints.community.post(postId), {}, token);
  },

  updateCommunityPost(token: string, postId: number, title: string, body: string, tags: string[]) {
    return request<CommunityPost>(apiEndpoints.community.post(postId), {
      method: "PATCH",
      body: JSON.stringify({ title, body, tags })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  deleteCommunityPost(token: string, postId: number) {
    return request<{ deleted: boolean; post_id: number }>(apiEndpoints.community.post(postId), { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  communityBookmarks(token: string, onBackgroundUpdate?: (value: { posts: CommunityPost[] }) => void) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:community-bookmarks"), () => request<{ posts: CommunityPost[] }>(apiEndpoints.community.bookmarks, {}, token), 30 * 1000, onBackgroundUpdate);
  },

  communityComments(token: string, postId: number, onBackgroundUpdate?: (value: { comments: CommunityComment[] }) => void) {
    return cachedSessionRequest(scopedCacheKey(token, `candidate:community-comments:${postId}`), () => request<{ comments: CommunityComment[] }>(apiEndpoints.community.comments(postId), {}, token), 30 * 1000, onBackgroundUpdate);
  },

  createCommunityComment(token: string, postId: number, body: string) {
    return request<CommunityComment>(apiEndpoints.community.comments(postId), {
      method: "POST",
      body: JSON.stringify({ body })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  updateCommunityComment(token: string, commentId: number, body: string) {
    return request<CommunityComment>(apiEndpoints.community.comment(commentId), {
      method: "PATCH",
      body: JSON.stringify({ body })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  deleteCommunityComment(token: string, commentId: number) {
    return request<{ deleted: boolean; comment_id: number }>(apiEndpoints.community.comment(commentId), { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  updateCommunityReaction(token: string, postId: number, reactionType: "like" | "bookmark", active: boolean) {
    return request(apiEndpoints.community.reaction(postId), {
      method: "PUT",
      body: JSON.stringify({ reaction_type: reactionType, active })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:community");
      return result;
    });
  },

  reportCommunityPost(token: string, postId: number, reason: string, category: "spam" | "harassment" | "unsafe" | "misinformation" | "other" = "other") {
    return request(apiEndpoints.community.reports, {
      method: "POST",
      body: JSON.stringify({ post_id: postId, reason, category })
    }, token);
  },

  communityModerationReports(token: string) {
    return request<{ reports: Array<{ id: number; post_id?: number | null; comment_id?: number | null; reason: string; status: string; content_excerpt: string; created_at: string }> }>(apiEndpoints.community.moderationReports, {}, token);
  },

  moderateCommunityContent(token: string, contentType: "post" | "comment", contentId: number, status: "active" | "hidden") {
    return request(apiEndpoints.community.moderationContent(contentType, contentId), {
      method: "PATCH",
      body: JSON.stringify({ status })
    }, token);
  },

  resolveCommunityReport(token: string, reportId: number, status: "reviewed" | "dismissed") {
    return request(apiEndpoints.community.moderationReport(reportId), {
      method: "PATCH",
      body: JSON.stringify({ status })
    }, token);
  },

  events(token: string) {
    return request<{ events: PlatformEvent[] }>(apiEndpoints.events.catalog, {}, token);
  },

  setEventInterest(token: string, eventId: number, interested: boolean) {
    return request<{ event_id: number; interested: boolean }>(apiEndpoints.events.interest(eventId), {
      method: interested ? "POST" : "DELETE"
    }, token);
  },

  analyzeResume(token: string, resume: File, targetRole: string, jobDescription: string, analysisMode: "review" | "alignment" = "review") {
    const body = new FormData();
    body.append("file", resume);
    body.append("target_role", targetRole);
    body.append("job_description", jobDescription);
    body.append("analysis_mode", analysisMode);
    return request<StandaloneResumeReview>(apiEndpoints.career.resumeReview, { method: "POST", body }, token).then((result) => {
      invalidateSharedSessionCache("candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  resumeReviewHistory(token: string) {
    return request<{ reviews: ResumeReviewHistoryItem[] }>(apiEndpoints.career.resumeReviewHistory, {}, token);
  },

  resumeReviewDetail(token: string, reviewId: number) {
    return request<ResumeReviewDetail>(apiEndpoints.career.resumeReviewDetail(reviewId), {}, token);
  },

  deleteResumeReview(token: string, reviewId: number) {
    return request<{ deleted: boolean; resume_review_id: number }>(apiEndpoints.career.resumeReviewDetail(reviewId), { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  careerActivity(token: string) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:career-activity"), () => request<CareerActivity>(apiEndpoints.career.activity, {}, token), 45 * 1000);
  },

  leetCodeReview(token: string) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:leetcode-review"), () => request<LeetCodeReview>(apiEndpoints.career.leetcode.review, {}, token), 60 * 1000);
  },

  connectLeetCode(token: string, usernameOrUrl: string) {
    return request<LeetCodeConnectResponse>(apiEndpoints.career.leetcode.connect, {
      method: "POST",
      body: JSON.stringify({ username_or_url: usernameOrUrl })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:leetcode-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  verifyLeetCode(token: string, verificationCode: string) {
    return request<{ review: LeetCodeReview; verified?: boolean; already_verified?: boolean }>(apiEndpoints.career.leetcode.verify, {
      method: "POST",
      body: JSON.stringify({ verification_code: verificationCode })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:leetcode-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  refreshLeetCode(token: string) {
    return request<{ review: LeetCodeReview; refresh_deferred?: boolean; refresh_error?: string }>(apiEndpoints.career.leetcode.refresh, { method: "POST" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:leetcode-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  disconnectLeetCode(token: string) {
    return request<{ disconnected: boolean }>(apiEndpoints.career.leetcode.connection, { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:leetcode-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  gitHubReview(token: string) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:github-review"), () => request<GitHubReview>(apiEndpoints.career.github.review, {}, token), 60 * 1000);
  },

  connectGitHub(token: string, usernameOrUrl: string) {
    return request<GitHubConnectResponse>(apiEndpoints.career.github.connect, {
      method: "POST",
      body: JSON.stringify({ username_or_url: usernameOrUrl })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:github-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  verifyGitHub(token: string, verificationCode: string) {
    return request<{ review: GitHubReview; verified?: boolean; already_verified?: boolean }>(apiEndpoints.career.github.verify, {
      method: "POST",
      body: JSON.stringify({ verification_code: verificationCode })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:github-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  refreshGitHub(token: string) {
    return request<{ review: GitHubReview; refresh_deferred?: boolean; refresh_error?: string }>(apiEndpoints.career.github.refresh, { method: "POST" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:github-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  disconnectGitHub(token: string) {
    return request<{ disconnected: boolean }>(apiEndpoints.career.github.connection, { method: "DELETE" }, token).then((result) => {
      invalidateSharedSessionCache("candidate:github-review", "candidate:readiness", "candidate:career-activity");
      return result;
    });
  },

  careerPlan(token: string, onBackgroundUpdate?: (value: CareerPlanCurrentResponse) => void) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:career-plan"), () => request<CareerPlanCurrentResponse>(apiEndpoints.career.planner.current, {}, token), 30 * 1000, onBackgroundUpdate);
  },

  careerLearningCatalog(token: string) {
    return request<CareerLearningCatalog>(apiEndpoints.career.learning.catalog, {}, token);
  },

  careerLearningCurrent(token: string) {
    return request<CareerLearningCurrent>(apiEndpoints.career.learning.current, {}, token);
  },

  submitCareerDiagnostic(token: string, input: { answers: Record<string, string>; microtask_response: string; project_context: string; project_url?: string }) {
    return request<CareerLearningCurrent>(apiEndpoints.career.learning.diagnostic, { method: "POST", body: JSON.stringify(input) }, token);
  },

  createCareerWeek(token: string) {
    return request<CareerLearningCurrent>(apiEndpoints.career.learning.weekly, { method: "POST" }, token);
  },

  careerWeekFeedback(token: string, id: number, input: { expected_plan_version: number; flag: string; note: string }) {
    return request<CareerLearningCurrent>(apiEndpoints.career.learning.feedback(id), { method: "POST", body: JSON.stringify(input) }, token);
  },

  submitCareerWeek(token: string, id: number, input: { idempotency_key: string; expected_plan_version: number; artifact_url: string; commit_sha?: string; explanation: string; verification_answer: string }) {
    return request<CareerLearningCurrent>(apiEndpoints.career.learning.submission(id), { method: "POST", body: JSON.stringify(input) }, token);
  },

  careerLearningQuality(token: string) {
    return request<CareerLearningQuality>(apiEndpoints.career.learning.adminQuality, {}, token);
  },

  careerLearningReviewQueue(token: string) {
    return request<CareerLearningReviewQueue>(apiEndpoints.career.learning.reviewQueue, {}, token);
  },

  reviewCareerDiagnostic(token: string, id: number, decision: "practiced" | "needs_work", note: string) {
    return request<{ status: string }>(apiEndpoints.career.learning.reviewDiagnostic(id), { method: "POST", body: JSON.stringify({ decision, note }) }, token);
  },

  assessCareerSubmission(token: string, id: number, input: { decision: "verified" | "needs_revision"; check_results: Record<string, boolean>; artifact_inspected: boolean; followup_understood: boolean; feedback: string }) {
    return request<{ status: string; assessment_id: number }>(apiEndpoints.career.learning.assessSubmission(id), { method: "POST", body: JSON.stringify(input) }, token);
  },

  plannerQuality(token: string) {
    return request<{
      rubric_version: string;
      rubrics: Array<{ key: string; label: string; criteria_count: number; task_count: number; review_status: string }>;
      sample_limit: number;
      active_plans_sampled: number;
      role_counts: Record<string, number>;
      criterion_state_counts: Record<string, number>;
      market_unavailable_plans: number;
      legacy_plans: number;
      connected_evidence_plans: number;
      limitations: string;
    }>(apiEndpoints.career.planner.adminQuality, {}, token);
  },

  careerMarketDashboard(token: string) {
    return request<CareerMarketDashboard>(apiEndpoints.career.market.adminDashboard, {}, token);
  },

  careerMarketObservatory(token: string, roleKey = "backend_developer", employmentType = "full_time") {
    const params = new URLSearchParams({ role_key: roleKey, employment_type: employmentType });
    return request<CareerMarketObservatory>(`${apiEndpoints.career.market.observatory}?${params}`, {}, token);
  },

  configureCareerCollector(token: string, sourceId: number, adapter: string, boardToken: string | null) {
    return request(apiEndpoints.career.market.collectorConfig(sourceId), {
      method: "POST", body: JSON.stringify({ adapter, board_token: boardToken })
    }, token);
  },

  reviewCareerCollectionRights(token: string, sourceId: number, input: { status: "approved" | "rejected"; reference_url: string; note: string }) {
    return request(apiEndpoints.career.market.collectionRights(sourceId), { method: "POST", body: JSON.stringify(input) }, token);
  },

  reviewCareerMarketSkill(token: string, id: number, status: "approved" | "rejected", note: string) {
    return request(apiEndpoints.career.market.skillReview(id), { method: "POST", body: JSON.stringify({ status, note }) }, token);
  },

  reviewCareerMarketPay(token: string, id: number, status: "approved" | "rejected", note: string, payBasis?: string) {
    return request(apiEndpoints.career.market.payReview(id), { method: "POST", body: JSON.stringify({ status, note, pay_basis: payBasis || null }) }, token);
  },

  recordCareerExtractionAudit(token: string, input: { role_key: string; skill_key: string; true_positive: number; false_positive: number; false_negative: number; note: string }) {
    return request(apiEndpoints.career.market.extractionAudit, { method: "POST", body: JSON.stringify(input) }, token);
  },

  previewCareerMarketClaim(token: string, input: Record<string, unknown>) {
    return request<CareerMarketClaimPreview>(apiEndpoints.career.market.claimPreview, { method: "POST", body: JSON.stringify(input) }, token);
  },

  publishCareerMarketClaim(token: string, input: Record<string, unknown>) {
    return request<{ id: number; status: string }>(apiEndpoints.career.market.claimPublish, { method: "POST", body: JSON.stringify(input) }, token);
  },

  revokeCareerMarketClaim(token: string, id: number, note: string) {
    return request(apiEndpoints.career.market.claimRevoke(id), { method: "POST", body: JSON.stringify({ note }) }, token);
  },

  createCareerMarketSource(token: string, input: { name: string; source_type: string; url: string; coverage_notes: string }) {
    return request(apiEndpoints.career.market.sources, { method: "POST", body: JSON.stringify(input) }, token);
  },

  reviewCareerMarketSource(token: string, id: number, status: "approved" | "rejected", note: string) {
    return request(apiEndpoints.career.market.sourceReview(id), { method: "POST", body: JSON.stringify({ status, note }) }, token);
  },

  createCareerProgramme(token: string, input: Record<string, unknown>) {
    return request(apiEndpoints.career.market.programmes, { method: "POST", body: JSON.stringify(input) }, token);
  },

  publishCareerProgramme(token: string, id: number, note: string) {
    return request(apiEndpoints.career.market.programmePublish(id), { method: "POST", body: JSON.stringify({ note }) }, token);
  },

  expireCareerProgramme(token: string, id: number) {
    return request(apiEndpoints.career.market.programmeExpire(id), { method: "POST" }, token);
  },

  analyzeCareerPlan(token: string, input: CareerPlanInput) {
    return request<CareerPlanCurrentResponse>(apiEndpoints.career.planner.analyse, {
      method: "POST",
      body: JSON.stringify(input)
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:career-plan", "candidate:career-missions");
      return result;
    });
  },

  updateCareerMilestone(token: string, planId: number, milestoneId: number, status: CareerMilestoneStatus, note = "") {
    return request<CareerPlanCurrentResponse>(apiEndpoints.career.planner.milestoneProgress(planId, milestoneId), {
      method: "POST",
      body: JSON.stringify({ status, note })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:career-plan", "candidate:career-proof");
      return result;
    });
  },

  careerMissionDashboard(token: string, onBackgroundUpdate?: (value: CareerMissionDashboard) => void) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:career-missions:v2"), () => request<CareerMissionDashboard>(apiEndpoints.career.missions.dashboard, {}, token), 60 * 1000, onBackgroundUpdate);
  },

  claimCareerMission(token: string, missionKey: string) {
    return request<{ mission: CareerMissionAssignment }>(apiEndpoints.career.missions.claim, {
      method: "POST",
      body: JSON.stringify({ mission_key: missionKey })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:career-missions", "candidate:career-proof");
      return result;
    });
  },

  submitCareerMission(token: string, assignmentId: number, input: CareerMissionSubmissionInput) {
    return request<{ mission: CareerMissionAssignment }>(apiEndpoints.career.missions.submission(assignmentId), {
      method: "POST",
      body: JSON.stringify(input)
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:career-missions", "candidate:career-proof", "candidate:career-mission-gallery");
      return result;
    });
  },

  careerMissionGallery(token: string, missionKey: string, onBackgroundUpdate?: (value: CareerMissionGallery) => void) {
    return cachedSessionRequest(scopedCacheKey(token, `candidate:career-mission-gallery:${missionKey}`), () => request<CareerMissionGallery>(apiEndpoints.career.missions.gallery(missionKey), {}, token), 45 * 1000, onBackgroundUpdate);
  },

  reviewCareerMission(token: string, submissionId: number, signal: CareerMissionReviewSignal, comment: string) {
    return request<{ review: unknown }>(apiEndpoints.career.missions.reviews(submissionId), {
      method: "POST",
      body: JSON.stringify({ signal, comment })
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:career-missions", "candidate:career-mission-gallery", "candidate:career-proof");
      return result;
    });
  },

  careerProofCard(token: string, onBackgroundUpdate?: (value: CareerProofCard) => void) {
    return cachedSessionRequest(scopedCacheKey(token, "candidate:career-proof"), () => request<CareerProofCard>(apiEndpoints.career.missions.proofCard, {}, token), 60 * 1000, onBackgroundUpdate);
  },

  updateCareerProofCard(token: string, input: Pick<CareerProofCard["settings"], "headline" | "is_public">) {
    return request<CareerProofCard>(apiEndpoints.career.missions.proofCard, {
      method: "PATCH",
      body: JSON.stringify(input)
    }, token).then((result) => {
      invalidateSharedSessionCache("candidate:career-proof");
      return result;
    });
  },

  prepareInterview(token: string, draft: PrepareDraft, resume: File) {
    const body = new FormData();
    body.append("file", resume);
    body.append("interview_type", draft.interviewType);
    if (draft.templateKey) body.append("template_key", draft.templateKey);
    if (draft.companyName) body.append("company_name", draft.companyName);
    if (draft.roleKey) body.append("role_key", draft.roleKey);
    if (draft.targetRole) body.append("target_role", draft.targetRole);
    if (draft.mode === "custom") {
      body.append("custom_title", draft.title);
      body.append("custom_details", draft.customDetails || "");
      if (draft.topics?.length) body.append("custom_topics_json", JSON.stringify(draft.topics));
    }

    return request<PrepareResponse>(apiEndpoints.interview.prepare, {
      method: "POST",
      body
    }, token);
  },

  insights(token: string, sessionId: number) {
    return request<InterviewInsights>(apiEndpoints.interview.insights(sessionId), {}, token);
  },

  finalize(token: string, sessionId: number, refresh = false) {
    const query = refresh ? "?refresh=true" : "";
    return request<InterviewInsights>(`${apiEndpoints.interview.finalize(sessionId)}${query}`, {
      method: "POST"
    }, token);
  },

  saveInterviewConfidence(token: string, sessionId: number, confidenceAfter: number) {
    return request<{ status: string }>(`${apiEndpoints.interview.finalize(sessionId).replace(/\/finalize$/, "")}/confidence`, {
      method: "POST", body: JSON.stringify({ confidence_after: confidenceAfter }),
    }, token);
  },

  chat(token: string, sessionId: number, question: string) {
    return request<ChatAnswer>(apiEndpoints.interview.chat(sessionId), {
      method: "POST",
      body: JSON.stringify({ question })
    }, token);
  },

  adminUsers(token: string) {
    return request<{ users: unknown[] }>(apiEndpoints.admin.users, {}, token);
  },

  summarizeBehavior(token: string) {
    return request<{ processed_users: number; processed_rows: number }>(apiEndpoints.internal.summarizeBehavior, {
      method: "POST"
    }, token);
  },

  refreshResumeReview(token: string, sessionId: number) {
    return request<InterviewInsights>(apiEndpoints.interview.refreshResumeReview(sessionId), {
      method: "POST"
    }, token);
  }
};
