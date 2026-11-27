/** Canonical API paths for the current Interviewer modules. */

export const API_V1_PREFIX = "/api/v1";

export const apiEndpoints = {
  auth: {
    login: `${API_V1_PREFIX}/auth/login`,
    signupCandidate: `${API_V1_PREFIX}/auth/signup/candidate`
  },
  account: {
    me: `${API_V1_PREFIX}/me`,
    interviewSessions: `${API_V1_PREFIX}/candidate/sessions`
  },
  profile: `${API_V1_PREFIX}/profile`,
  readiness: `${API_V1_PREFIX}/readiness`,
  readinessHistory: `${API_V1_PREFIX}/readiness/history`,
  readinessRefresh: `${API_V1_PREFIX}/readiness/refresh`,
  community: {
    catalog: `${API_V1_PREFIX}/community`,
    feed: `${API_V1_PREFIX}/community/feed`,
    detail: (slug: string) => `${API_V1_PREFIX}/community/${encodeURIComponent(slug)}`,
    membership: (slug: string) => `${API_V1_PREFIX}/community/${encodeURIComponent(slug)}/membership`,
    posts: (slug: string) => `${API_V1_PREFIX}/community/${encodeURIComponent(slug)}/posts`,
    post: (postId: number) => `${API_V1_PREFIX}/community/posts/${postId}`,
    bookmarks: `${API_V1_PREFIX}/community/bookmarks/posts`,
    comments: (postId: number) => `${API_V1_PREFIX}/community/posts/${postId}/comments`,
    comment: (commentId: number) => `${API_V1_PREFIX}/community/comments/${commentId}`,
    reaction: (postId: number) => `${API_V1_PREFIX}/community/posts/${postId}/reaction`,
    reports: `${API_V1_PREFIX}/community/reports`,
    moderationReports: `${API_V1_PREFIX}/community/moderation/reports`,
    moderationReport: (reportId: number) => `${API_V1_PREFIX}/community/moderation/reports/${reportId}`,
    moderationContent: (contentType: "post" | "comment", contentId: number) => `${API_V1_PREFIX}/community/moderation/${contentType}/${contentId}`,
    circles: {
      catalog: `${API_V1_PREFIX}/community/circles`,
      detail: (circleId: number) => `${API_V1_PREFIX}/community/circles/${circleId}`,
      membership: (circleId: number) => `${API_V1_PREFIX}/community/circles/${circleId}/membership`,
      invitations: (circleId: number) => `${API_V1_PREFIX}/community/circles/${circleId}/invitations`,
      acceptInvitation: (circleId: number) => `${API_V1_PREFIX}/community/circles/${circleId}/invitations/accept`,
      members: (circleId: number) => `${API_V1_PREFIX}/community/circles/${circleId}/members`,
      member: (circleId: number, candidateId: number) => `${API_V1_PREFIX}/community/circles/${circleId}/members/${candidateId}`,
      messages: (circleId: number) => `${API_V1_PREFIX}/community/circles/${circleId}/messages`,
      message: (circleId: number, messageId: number) => `${API_V1_PREFIX}/community/circles/${circleId}/messages/${messageId}`
    }
  },
  events: {
    catalog: `${API_V1_PREFIX}/events`,
    interest: (eventId: number) => `${API_V1_PREFIX}/events/${eventId}/interest`
  },
  career: {
    resumeReview: `${API_V1_PREFIX}/career/resume-review`,
    resumeReviewHistory: `${API_V1_PREFIX}/career/resume-reviews`,
    resumeReviewDetail: (reviewId: number) => `${API_V1_PREFIX}/career/resume-reviews/${reviewId}`,
    activity: `${API_V1_PREFIX}/career/activity`,
    leetcode: {
      review: `${API_V1_PREFIX}/career/leetcode/review`,
      connect: `${API_V1_PREFIX}/career/leetcode/connect`,
      verify: `${API_V1_PREFIX}/career/leetcode/verify`,
      refresh: `${API_V1_PREFIX}/career/leetcode/refresh`,
      connection: `${API_V1_PREFIX}/career/leetcode/connection`
    },
    github: {
      review: `${API_V1_PREFIX}/career/github/review`,
      connect: `${API_V1_PREFIX}/career/github/connect`,
      verify: `${API_V1_PREFIX}/career/github/verify`,
      refresh: `${API_V1_PREFIX}/career/github/refresh`,
      connection: `${API_V1_PREFIX}/career/github/connection`
    },
    planner: {
      current: `${API_V1_PREFIX}/career/planner/current`,
      analyse: `${API_V1_PREFIX}/career/planner/analyse`,
      adminQuality: `${API_V1_PREFIX}/career/planner/admin/quality`,
      milestoneProgress: (planId: number, milestoneId: number) => `${API_V1_PREFIX}/career/planner/plans/${planId}/milestones/${milestoneId}/progress`
    },
    learning: {
      catalog: `${API_V1_PREFIX}/career/learning/catalog`,
      current: `${API_V1_PREFIX}/career/learning/current`,
      diagnostic: `${API_V1_PREFIX}/career/learning/diagnostic`,
      weekly: `${API_V1_PREFIX}/career/learning/weekly`,
      feedback: (weeklyPlanId: number) => `${API_V1_PREFIX}/career/learning/weekly/${weeklyPlanId}/feedback`,
      submission: (weeklyPlanId: number) => `${API_V1_PREFIX}/career/learning/weekly/${weeklyPlanId}/submissions`,
      adminQuality: `${API_V1_PREFIX}/career/learning/admin/quality`,
      reviewQueue: `${API_V1_PREFIX}/career/learning/admin/review-queue`,
      reviewDiagnostic: (id: number) => `${API_V1_PREFIX}/career/learning/admin/diagnostics/${id}/review`,
      assessSubmission: (id: number) => `${API_V1_PREFIX}/career/learning/admin/submissions/${id}/assess`
    },
    market: {
      adminDashboard: `${API_V1_PREFIX}/career/market/admin/dashboard`,
      observatory: `${API_V1_PREFIX}/career/market/admin/observatory`,
      collectorConfig: (id: number) => `${API_V1_PREFIX}/career/market/admin/observatory/sources/${id}/configure`,
      collectionRights: (id: number) => `${API_V1_PREFIX}/career/market/admin/observatory/sources/${id}/rights`,
      skillReview: (id: number) => `${API_V1_PREFIX}/career/market/admin/observatory/skills/${id}/review`,
      payReview: (id: number) => `${API_V1_PREFIX}/career/market/admin/observatory/pay/${id}/review`,
      extractionAudit: `${API_V1_PREFIX}/career/market/admin/observatory/audits`,
      claimPreview: `${API_V1_PREFIX}/career/market/admin/observatory/claims/preview`,
      claimPublish: `${API_V1_PREFIX}/career/market/admin/observatory/claims/publish`,
      claimRevoke: (id: number) => `${API_V1_PREFIX}/career/market/admin/observatory/claims/${id}/revoke`,
      sources: `${API_V1_PREFIX}/career/market/admin/sources`,
      sourceReview: (id: number) => `${API_V1_PREFIX}/career/market/admin/sources/${id}/review`,
      programmes: `${API_V1_PREFIX}/career/market/admin/programmes`,
      programmePublish: (id: number) => `${API_V1_PREFIX}/career/market/admin/programmes/${id}/publish`,
      programmeExpire: (id: number) => `${API_V1_PREFIX}/career/market/admin/programmes/${id}/expire`
    },
    missions: {
      dashboard: `${API_V1_PREFIX}/career/missions/dashboard`,
      claim: `${API_V1_PREFIX}/career/missions/claim`,
      submission: (assignmentId: number) => `${API_V1_PREFIX}/career/missions/assignments/${assignmentId}/submission`,
      gallery: (missionKey: string) => `${API_V1_PREFIX}/career/missions/gallery/${encodeURIComponent(missionKey)}`,
      reviews: (submissionId: number) => `${API_V1_PREFIX}/career/missions/submissions/${submissionId}/reviews`,
      proofCard: `${API_V1_PREFIX}/career/missions/proof-card`
    }
  },
  companyMode: {
    catalog: `${API_V1_PREFIX}/company-mode`,
    preview: (company: string) => `${API_V1_PREFIX}/company-mode/${encodeURIComponent(company)}`
  },
  interview: {
    templates: `${API_V1_PREFIX}/interview/templates`,
    prepare: `${API_V1_PREFIX}/interview/prepare`,
    websocketBase: `${API_V1_PREFIX}/ws`,
    insights: (sessionId: number) => `${API_V1_PREFIX}/interview/sessions/${sessionId}/insights`,
    finalize: (sessionId: number) => `${API_V1_PREFIX}/interview/sessions/${sessionId}/finalize`,
    refreshResumeReview: (sessionId: number) => `${API_V1_PREFIX}/interview/sessions/${sessionId}/resume-review/refresh`,
    chat: (sessionId: number) => `${API_V1_PREFIX}/interview/sessions/${sessionId}/chat`
  },
  admin: {
    users: `${API_V1_PREFIX}/admin/users`
  },
  internal: {
    summarizeBehavior: `${API_V1_PREFIX}/internal/summarize-behavior`
  }
} as const;
