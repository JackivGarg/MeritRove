export type InterviewType = "normal" | "leetcode" | "hybrid" | "company";

export type UserRole = "candidate" | "admin";

export interface AuthResponse {
  access_token: string;
  token_type: string;
  role: UserRole;
}

export interface InterviewTopic {
  topic: string;
  level?: string;
  difficulty?: string;
  threshold?: number;
  round_name?: string;
  round_type?: string;
  evaluation_focus?: string;
}

export interface InterviewTemplate {
  id: number;
  template_key: string;
  title: string;
  interview_type: InterviewType;
  company?: string | null;
  role_label?: string | null;
  description?: string | null;
  topics?: InterviewTopic[];
  editable?: boolean;
}

export interface CompanyItem {
  company: string;
  display_name: string;
  round_count: number;
  style?: string;
}

export interface RoleOption {
  role_key: string;
  label: string;
  question_count?: number;
}

export interface CompanyCatalog {
  mode: "company";
  companies: CompanyItem[];
  roles: RoleOption[];
  company_interviews_are_roundwise: boolean;
}

export interface CompanyPreview {
  company: string;
  company_display_name: string;
  style: string;
  role_label?: string | null;
  role_key?: string | null;
  rounds: InterviewTopic[];
  round_statuses?: Array<Record<string, unknown>>;
  role_question_preview?: Array<Record<string, unknown>>;
  leetcode_preview?: Record<string, unknown[]>;
}

export interface SessionSummary {
  id: number;
  title?: string | null;
  interview_type: InterviewType;
  company?: string | null;
  target_role?: string | null;
  status: string;
  created_at?: string | null;
  started_at?: string | null;
  ended_at?: string | null;
  has_report?: boolean;
  report_status?: "not_generated" | "ready" | "insufficient_evidence" | "generation_failed";
}

export interface PrepareDraft {
  mode: "company" | "predefined" | "custom";
  interviewType: InterviewType;
  title: string;
  templateKey?: string;
  companyName?: string;
  roleKey?: string;
  targetRole?: string;
  customDetails?: string;
  topics?: Array<{ name: string; difficulty: string }>;
}

export interface PrepareResponse {
  status: string;
  resume_profile: Record<string, unknown>;
  resume_review: ResumeReviewPayload;
  resume_review_id: number;
  question_file: Record<string, unknown>;
  interview_session_id: number;
}

export interface ResumeReviewPayload {
  ats_score?: number;
  summary?: string;
  job_fit?: string;
  overall_resume_quality?: string;
  ats_notes?: string;
  suggestions?: string[];
  what_to_add?: string[];
  what_to_remove?: string[];
  what_to_shorten?: string[];
  keyword_gaps?: string[];
  strengths?: string[];
  interview_resume_risks?: string[];
  rewrite_examples?: Array<{ before?: string; after?: string }>;
  action_items?: Array<{
    action?: string;
    section?: string;
    current_text?: string;
    recommended_text?: string;
    reason?: string;
    priority?: string;
  }>;
  score_label?: string;
  score_confidence?: string;
  alignment_basis?: string;
  dimension_notes?: Record<string, string>;
  parseability_checks?: Array<{ check?: string; status?: string; evidence?: string }>;
  requirements_match?: Array<{ requirement?: string; importance?: string; status?: string; resume_evidence?: string }>;
  top_priorities?: string[];
  section_feedback?: Array<{ section?: string; status?: string; what_works?: string; problems?: string[]; edits?: string[]; priority?: string }>;
  deterministic_checks?: Record<string, boolean>;
  section_model_reviews?: Record<string, { quality?: string; issues?: string[]; suggestions?: string[]; characters?: number }>;
  analysis_mode?: "review" | "alignment";
  alignment_requirements?: {
    title?: string;
    must_have?: string[];
    preferred?: string[];
    responsibilities?: string[];
    keywords?: string[];
    experience_expectations?: string[];
    source?: string;
  } | null;
  extracted?: Record<string, unknown>;
}

export interface InterviewInsights {
  session: {
    id: number;
    title?: string | null;
    target_role?: string | null;
    interview_type: InterviewType;
    company?: string | null;
    status: string;
    final_report?: Record<string, unknown>;
    report_status?: string;
  };
  resume_review?: {
    ats_score?: number;
    target_role?: string | null;
    extracted?: Record<string, unknown>;
    suggestions?: string[];
    raw_review?: ResumeReviewPayload;
    created_at?: string | null;
  } | null;
  dsa_attempts?: Array<Record<string, unknown>>;
  behavior_summary?: Record<string, unknown>;
  finalize?: { status: string; message: string };
}

export interface ChatAnswer {
  answer: string;
  referenced_sections?: string[];
  expires_in_minutes?: number;
}

export interface ReadinessDimension {
  key: "resume" | "communication" | "technical" | "dsa" | "behavioral" | "consistency" | "portfolio";
  label: string;
  score: number | null;
  evidence_count: number;
  explanation: string;
}

export interface PlacementReadiness {
  snapshot_id: number;
  overall_score: number | null;
  confidence: "not_enough_evidence" | "low" | "medium" | "high";
  confidence_progress?: number;
  resume_insights?: {
    review_id?: number;
    score?: number | null;
    passed: string[];
    missing: string[];
    fresher_project_path?: boolean;
  } | null;
  algorithm_version?: string;
  evidence_cutoff_at?: string;
  generated_at: string;
  evidence: {
    completed_interviews: number;
    ready_interview_reports: number;
    resume_reviews: number;
    submitted_dsa_attempts: number;
    verified_leetcode_profiles?: number;
    verified_github_profiles?: number;
    leetcode?: {
      connected: boolean;
      verified: boolean;
      username?: string | null;
      snapshot_id?: number | null;
      profile_score?: number | null;
      total_solved?: number | null;
      last_synced_at?: string | null;
    };
    github?: {
      connected: boolean;
      verified: boolean;
      username?: string | null;
      snapshot_id?: number | null;
      profile_score?: number | null;
      owned_public_repos?: number | null;
      active_repos?: number | null;
      last_synced_at?: string | null;
    };
    memory_patterns_available: boolean;
    total: number;
    sources?: {
      interviews: Array<{ id: number; completed_at: string }>;
      resume_reviews: Array<{ id: number; created_at: string }>;
      dsa_attempts: Array<{ id: number; created_at: string }>;
      leetcode?: Array<{ username: string; snapshot_id: number; last_synced_at?: string | null }>;
      github?: Array<{ username: string; snapshot_id: number; owned_public_repos?: number | null; active_repos?: number | null }>;
    };
  };
  dimensions: ReadinessDimension[];
  missing_evidence: string[];
  trend: {
    delta: number | null;
    direction: "up" | "down" | "steady" | "new";
    previous_score: number | null;
  };
  recommendation: {
    dimension: ReadinessDimension["key"];
    title: string;
    action: string;
    route?: AppRouteId;
    reason: string;
  };
  methodology: string;
}

export type AppRouteId = "landing" | "home" | "dashboard" | "community" | "readiness" | "hackathons" | "events" | "career" | "resume" | "hiring" | "profile" | "company" | "predefined" | "custom" | "prepare" | "interview" | "reports" | "admin";

export interface ReadinessHistoryPoint {
  snapshot_id: number;
  overall_score: number | null;
  confidence: PlacementReadiness["confidence"];
  evidence_count: number;
  algorithm_version: string;
  generated_at: string;
}

export interface CandidateProfile {
  id: number;
  name: string;
  email: string;
  phone: string;
  university: string;
  degree: string;
  graduation_year: number | null;
  target_roles: string[];
  skills: string;
  experience: string;
  linkedin_url: string;
  github_url: string;
  bio: string;
  completion_percent: number;
  private_by_default: boolean;
  created_at: string;
}

export type CandidateProfileUpdate = Partial<{
  name: string | null;
  phone: string | null;
  university: string | null;
  degree: string | null;
  graduation_year: number | null;
  target_roles: string[];
  skills: string | null;
  experience: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  bio: string | null;
}>;

export interface CareerActivityItem {
  id: string;
  type: "interview" | "resume" | "dsa" | "readiness";
  title: string;
  summary: string;
  status: string;
  route: AppRouteId;
  occurred_at: string;
  source_id: number;
}

export interface CareerActivity {
  activity: CareerActivityItem[];
  latest_incomplete_interview: { session_id: number; title: string; status: string } | null;
}

export interface LeetCodeDifficultyStat {
  difficulty: "Easy" | "Medium" | "Hard";
  solved: number;
  accepted_submissions: number;
  total_submissions: number;
}

export interface LeetCodePattern {
  key: string;
  label: string;
  status: "demonstrated" | "developing" | "unexplored";
  score: number;
  evidence_count: number;
  recent_failure_count: number;
  explanation: string;
}

export interface LeetCodeRecommendation {
  position: number;
  kind: string;
  title: string;
  question_id: string | null;
  difficulty: string | null;
  reason: string;
  action: string;
}

export interface LeetCodeReview {
  connected: boolean;
  source_note: string;
  connection: {
    username: string;
    verified: boolean;
    verification_required: boolean;
    verification_expires_at: string | null;
    last_synced_at: string | null;
    last_source_error: string | null;
  } | null;
  review: {
    snapshot_id: number;
    generated_at: string;
    profile_score: number;
    score_confidence: "low" | "medium" | "high";
    profile: {
      username: string;
      real_name: string;
      avatar_url: string;
      rank: number | null;
      websites: string[];
      primary_language: string | null;
      contest: { attended: number; rating: number | null; global_ranking: number | null; top_percentage: number | null; badge: string };
    };
    stats: {
      total_solved: number;
      acceptance_rate: number | null;
      current_streak: number;
      longest_streak: number;
      active_days: number;
      active_last_28_days: number;
      recent_success_rate: number | null;
    };
    difficulty: LeetCodeDifficultyStat[];
    components: Array<{ key: string; label: string; score: number | null; weight: number }>;
    calendar: Array<{ date: string; count: number }>;
    languages: Array<{ name: string; solved: number }>;
    recent_submissions: Array<{ title: string; slug: string; status: string; language: string; submitted_at: string | null }>;
    milestones: Array<{ target: number; reached: boolean }>;
    patterns: LeetCodePattern[];
    recommendations: LeetCodeRecommendation[];
    sheets: Array<{ key: string; title: string; status: "not_configured"; solved: number; total: number }>;
  } | null;
}

export interface LeetCodeConnectResponse {
  review: LeetCodeReview;
  username: string;
  verification_code: string | null;
  snapshot_id: number;
}

export interface GitHubReview {
  connected: boolean;
  source_note: string;
  connection: {
    username: string;
    verified: boolean;
    verification_required: boolean;
    verification_expires_at: string | null;
    last_synced_at: string | null;
    last_source_error: string | null;
  } | null;
  review: {
    snapshot_id: number;
    generated_at: string;
    profile_score: number;
    score_confidence: "low" | "medium" | "high";
    profile: {
      username: string;
      github_user_id: string;
      name: string;
      avatar_url: string;
      has_bio: boolean;
      company: string;
      location: string;
      website_url: string;
      profile_url: string;
      created_at: string;
    };
    stats: {
      public_repositories: number;
      repositories_analyzed: number;
      repository_sample_truncated: boolean;
      original_repositories: number;
      forked_repositories: number;
      maintained_repositories: number;
      active_repositories_90_days: number;
      active_repositories_365_days: number;
      total_stars: number;
      total_forks: number;
      account_age_years: number;
      profile_context_fields: number;
      showcase_ready_projects: number;
    };
    components: Array<{ key: string; label: string; score: number; weight: number; evidence: string }>;
    portfolio_stage: "No maintained originals" | "Needs a current signal" | "Building" | "Showcase-ready";
    portfolio_summary: string;
    project_signals: Array<{ key: string; label: string; completed: number; total: number; detail: string }>;
    focus_projects: Array<{ name: string; missing: string[]; url: string }>;
    public_activity: {
      events_observed: number;
      active_days_observed: number;
      repositories_touched: number;
      window_start: string | null;
      window_end: string | null;
      by_type: Array<{ key: string; label: string; count: number }>;
      recent_events: Array<{ kind: string; label: string; repository: string; created_at: string; action: string }>;
    } | null;
    languages: Array<{ name: string; repositories: number; percent: number }>;
    top_repositories: Array<{
      name: string;
      full_name: string;
      url: string;
      description: string;
      homepage: string;
      created_at: string;
      updated_at: string;
      pushed_at: string;
      stars: number;
      forks: number;
      primary_language: string | null;
      topics: string[];
      license: string | null;
      is_fork: boolean;
      is_archived: boolean;
      is_disabled: boolean;
      is_template: boolean;
      is_empty: boolean;
      portfolio_signals: string[];
    }>;
    recommendations: Array<{ position: number; component_key: string; title: string; reason: string; action: string }>;
  } | null;
}

export interface GitHubConnectResponse {
  review: GitHubReview;
  username: string;
  verification_code: string | null;
  snapshot_id: number;
}

export type CareerGoalMode = "role_first" | "income_first" | "explore";
export type CareerEvidenceType = "project" | "course" | "certificate" | "experience" | "assessment" | "other";
export type CareerMilestoneStatus = "not_started" | "in_progress" | "completed";

export interface CareerEvidenceInput {
  evidence_type: CareerEvidenceType;
  title: string;
  details?: string;
  link_url?: string;
}

export interface CareerPlanInput {
  goal_mode: CareerGoalMode;
  target_role: string;
  target_date: string;
  location: string;
  work_preference: "any" | "remote" | "hybrid" | "on_site";
  employment_type: "internship" | "full_time" | "either";
  hiring_channel: "campus" | "national_programme" | "off_campus" | "unsure";
  weekly_hours: number;
  desired_salary_amount?: number;
  salary_frequency?: "monthly" | "annual";
  salary_basis?: "ctc" | "gross" | "take_home" | "stipend";
  interests: string[];
  constraints: string;
  evidence: CareerEvidenceInput[];
}

export interface CareerPlanMilestone {
  id: number;
  key: string;
  phase: string;
  title: string;
  description: string;
  completion_condition: string;
  action_route?: AppRouteId | null;
  effort_hours: number;
  planned_week: number;
  status: CareerMilestoneStatus;
}

export interface CareerDirectionPlan {
  id: number;
  created_at: string;
  updated_at: string;
  is_active: boolean;
  analysis_version: string;
  goal: {
    mode: CareerGoalMode;
    requested_role?: string | null;
    selected_role_key: string;
    selected_role_label: string;
    target_date: string;
    location: string;
    work_preference: string;
    employment_type?: string;
    hiring_channel?: string;
  };
  role_reality: { summary: string; track_status: string };
  preparation: {
    weeks_remaining: number;
    declared_hours_per_week: number;
    planning_buffer_percent: number;
    effective_capacity_hours: number;
    planned_effort_hours: number;
    preparation_band: "fits_with_buffer" | "fits_with_adjustments" | "stretch" | "does_not_fit";
    summary: string;
  };
  confidence: { level: "low" | "medium" | "high"; reason: string };
  salary: {
    entered: boolean;
    amount?: number;
    frequency?: string;
    basis?: string;
    annualized_amount?: number;
    comparison_status: string;
    message: string;
  };
  market: {
    state: string; title: string; message: string; last_updated?: string | null;
    claims?: Array<{
      id: number; type: "skill_share" | "pay_range"; skill_key: string | null;
      posting_count: number; employer_count: number; period_end: string; valid_until: string;
      payload: { numerator: number; denominator: number; share?: number | null; disclosure_rate?: number;
        median_disclosed_midpoint?: number | null; period?: string; basis?: string; limitation: string };
    }>;
  };
  pathways?: Array<{
    id: number;
    employer: string;
    name: string;
    edition: string;
    channel: string;
    eligibility_status: "needs_confirmation";
    eligibility_text: string;
    assessment_text: string;
    closes_at?: string | null;
    verified_at?: string | null;
    application_url?: string | null;
    source_url: string;
    source_name: string;
  }>;
  criteria: Array<{ key: string; label: string; importance: string; state: "demonstrated" | "indicated" | "self_reported" | "not_assessed"; reason: string; source_ids?: string[] }>;
  observed_evidence?: Array<{ id: string; kind: string; label: string; detail: string; observed_at?: string | null; role_key?: string | null; criterion_keys: string[] }>;
  evidence_summary: { demonstrated: number; indicated: number; self_reported: number; not_assessed: number };
  milestones: CareerPlanMilestone[];
  next_action: Omit<CareerPlanMilestone, "id"> | null;
  alternatives: Array<{ role_key: string; label: string; reason: string }>;
  assumptions: string[];
  sources: Array<{ type: string; label: string; state: string }>;
}

export interface CareerPlanCurrentResponse {
  plan: CareerDirectionPlan | null;
}

export interface CareerLearningCatalog {
  role_key: string;
  pack_version: string;
  review_status: string;
  diagnostic_questions: Array<{ id: string; competency: string; prompt: string; options: Array<{ id: "a" | "b" | "c"; label: string }> }>;
  microtask_prompt: string;
  competency_count: number;
}

export interface CareerWeeklyTask {
  template_key: string;
  competency_key: string;
  title: string;
  objective: string;
  instructions: string;
  context_note: string;
  fallback: string;
  extension: string;
  checks: string[];
  verification_question: string;
  estimated_hours: number;
  is_fallback: boolean;
  resources: Array<{ id: string; title: string; provider: string; url: string; minutes: number }>;
  assessment_mode: string;
}

export interface CareerLearningCurrent {
  ready: boolean;
  message?: string;
  supported?: boolean;
  needs_career_plan?: boolean;
  diagnostic?: { id: number; score: Record<string, boolean>; needs_review: boolean; created_at: string } | null;
  weekly_plan?: { id: number; career_plan_id: number; week_start: string; competency_key: string; reason: string; task: CareerWeeklyTask; status: string; feedback_flag: string | null; version: number } | null;
  weekly_needs_refresh?: boolean;
  latest_submission?: { id: number; revision: number; status: string; created_at: string; assessment: { decision: string; feedback: string; created_at: string } | null } | null;
  competencies?: Array<{ key: string; label: string; level: string }>;
  mentor_signal?: { recommended: boolean; recent_difficult_weeks: number; message: string } | null;
  learning_path?: {
    steps: Array<{ key: string; label: string; level: string; prerequisites: string[]; estimated_hours: number; unlocked: boolean }>;
    remaining_pilot_hours: number; effective_weekly_hours: number; estimated_pilot_weeks: number;
    weeks_to_target: number; fits_pilot_subset: boolean; limitation: string;
  } | null;
  catalog?: { pack_version: string; review_status: string };
}

export interface CareerLearningQuality {
  ready: boolean;
  message?: string;
  pack_version?: string;
  pack_review_status?: string;
  competencies?: number;
  diagnostics?: number;
  diagnostics_awaiting_review?: number;
  weekly_plans?: number;
  submissions_awaiting_review?: number;
  verified_submissions?: number;
  revision_requests?: number;
  feedback_events?: number;
  stale_competencies?: number;
  limitations?: string;
}

export interface CareerLearningReviewQueue {
  diagnostics: Array<{ id: number; candidate_id: number; microtask_response: string; score: Record<string, boolean>; created_at: string }>;
  submissions: Array<{ id: number; candidate_id: number; artifact_url: string; commit_sha: string | null; explanation: string; verification_answer: string; checks: string[]; verification_question: string; created_at: string }>;
  mentor_recommendations?: Array<{ candidate_id: number; recent_difficult_weeks: number; message: string }>;
  limitations: string;
}

export interface CareerMarketSourceRecord {
  id: number;
  name: string;
  source_type: string;
  url: string;
  access_status: "pending" | "approved" | "rejected";
  access_review_note: string;
  coverage_notes: string;
  last_checked_at?: string | null;
  collection_adapter?: "none" | "greenhouse" | "lever" | "ashby";
  collection_token?: string | null;
  collection_rights_status?: "pending" | "approved" | "rejected";
  collection_rights_reference_url?: string | null;
}

export interface CareerMarketObservatory {
  ready: boolean;
  message?: string;
  health?: {
    source_count: number; collection_approved_sources: number; active_postings: number;
    eligible_entry_backend_india: number; pending_skill_reviews: number; pending_pay_reviews: number;
    latest_runs: Array<{ source_id: number; status: string; discovered: number; created: number; changed: number; closed: number; started_at: string; error: string | null }>;
    limitations: string;
  };
  scope?: string;
  posting_count?: number; description_count?: number; description_coverage?: number | null;
  employer_count?: number; approved_pay_observations?: number; pay_disclosure_rate?: number | null;
  skill_counts?: Array<{ skill_key: string; reviewed_postings: number; denominator: number }>;
  pending_skills?: Array<{ id: number; skill_key: string; matched_alias: string; posting_title: string; posting_url: string }>;
  pending_pay?: Array<{ id: number; minimum: number; maximum: number; currency: string; period: string; basis: string; posting_title: string; posting_url: string }>;
  claims?: Array<{ id: number; type: string; status: string; role_key: string; skill_key: string | null; posting_count: number; employer_count: number; valid_until: string }>;
  limitations?: string;
}

export interface CareerMarketClaimPreview {
  claim_type: "skill_share" | "pay_range";
  scope: { role_key: string; country_code: string; experience_band: string; employment_type: string; period_start: string; period_end: string };
  skill_key?: string;
  source_count: number; posting_count: number; employer_count: number;
  denominator: number; numerator: number; share?: number | null;
  disclosure_rate?: number; median_disclosed_midpoint?: number | null;
  gates: Record<string, boolean>; publishable: boolean; limitation: string;
}

export interface CareerProgrammeRecord {
  id: number;
  source_id: number;
  employer: string;
  name: string;
  edition: string;
  channel: string;
  publication_status: "draft" | "published" | "expired";
  verified_at?: string | null;
  closes_at?: string | null;
  pay_min?: number | null;
  pay_max?: number | null;
  pay_currency?: string;
  pay_basis?: string | null;
  source_name: string;
  source_url: string;
}

export interface CareerMarketDashboard {
  ready: boolean;
  message: string;
  sources: CareerMarketSourceRecord[];
  programmes: CareerProgrammeRecord[];
}

export type CareerMissionStatus = "assigned" | "in_progress" | "completed" | "expired";
export type CareerMissionVerificationState = "needs_attention" | "evidence_ready";
export type CareerMissionReviewSignal = "working" | "impressive" | "helpful" | "needs_attention";

export interface CareerMissionContract {
  required_artifacts: string[];
  required_paths: string[];
  minimum_declared_files: number;
  required_checks: string[];
}

export interface CareerMissionVerification {
  state: CareerMissionVerificationState;
  checks: Array<{ key: string; label: string; passed: boolean; detail: string }>;
  execution: { state: "not_configured" | string; detail: string };
  limitations: string[];
}

export interface CareerMissionSubmission {
  id: number;
  repository_url: string;
  commit_sha: string;
  deployment_url: string | null;
  demo_url: string | null;
  reflection: string;
  declared_files: string[];
  verification_state: CareerMissionVerificationState;
  verification: CareerMissionVerification;
  is_public: boolean;
  submitted_at: string;
  updated_at: string;
}

export interface CareerMissionAssignment {
  id: number;
  mission_key: string;
  track: string;
  track_label: string;
  title: string;
  competency: string;
  duration_days: number;
  cadence?: "weekly" | "biweekly";
  mission_type?: string;
  mission_type_label?: string;
  status: CareerMissionStatus;
  instructions: { summary?: string; steps?: string[] };
  contract: CareerMissionContract;
  started_at: string;
  due_at: string;
  submitted_at: string | null;
  submission: CareerMissionSubmission | null;
}

export interface CareerMissionCatalogItem {
  key: string;
  track: string;
  track_label: string;
  title: string;
  competency: string;
  duration_days: number;
  cadence: "weekly" | "biweekly";
  mission_type: string;
  mission_type_label: string;
  summary: string;
  instructions: string[];
  contract: CareerMissionContract;
  claim_locked: boolean;
}

export interface CareerMissionReviewRequirement {
  required: number;
  completed: number;
  remaining: number;
  unlocked: boolean;
  message: string;
}

export interface CareerMissionDashboard {
  track: string;
  track_label: string;
  plan_id: number | null;
  plan_role: string | null;
  active_mission: CareerMissionAssignment | null;
  mission_catalog: CareerMissionCatalogItem[];
  review_requirement: CareerMissionReviewRequirement;
  proof_summary: { completed_missions: number };
}

export interface CareerMissionGalleryReview {
  id: number;
  reviewer_name: string;
  signal: CareerMissionReviewSignal;
  comment: string;
  is_qualified: boolean;
  created_at: string;
  updated_at: string;
}

export interface CareerMissionGallerySubmission extends CareerMissionSubmission {
  assignment_id: number;
  author_name: string;
  is_owner: boolean;
  review_count: number;
  positive_count: number;
  reviews: CareerMissionGalleryReview[];
}

export interface CareerMissionGallery {
  mission: { key: string; title: string; track: string };
  submissions: CareerMissionGallerySubmission[];
}

export interface CareerProofCard {
  identity: { name: string; target_role: string | null; track: string | null };
  settings: { headline: string; is_public: boolean; sharing_note: string };
  signals: {
    completed_missions: number;
    peer_reviews_received: number;
    completed_roadmap_milestones: number;
    leetcode: { total_solved: number; profile_score: number; verified: boolean } | null;
  };
  active_mission: CareerMissionAssignment | null;
  proofs: Array<{
    assignment_id: number;
    mission_key: string;
    title: string;
    competency: string;
    completed_at: string | null;
    review_count: number;
    submission: CareerMissionSubmission;
  }>;
  roadmap_milestones: Array<{ id: number; title: string; phase: string; completed_at: string | null }>;
}

export interface CareerMissionSubmissionInput {
  repository_url: string;
  commit_sha: string;
  deployment_url: string;
  demo_url: string;
  reflection: string;
  declared_files: string[];
  is_public: boolean;
}

export interface CommunitySummary {
  id: number;
  slug: string;
  name: string;
  description: string;
  category: string;
  accent_color: string;
  member_count: number;
  post_count: number;
  joined: boolean;
  member_role?: "member" | "moderator" | null;
}

export interface CommunityPost {
  id: number;
  community_id: number;
  community_slug: string | null;
  community_name: string;
  community_accent_color: string;
  author_id: number;
  author_name: string;
  title: string;
  body: string;
  created_at: string;
  updated_at: string;
  comment_count: number;
  like_count: number;
  liked: boolean;
  bookmarked: boolean;
  tags: string[];
  is_owner: boolean;
  viewer_joined: boolean;
  feed_reason?: "following" | "suggested";
}

export interface CommunityComment {
  id: number;
  post_id: number;
  author_id: number;
  author_name: string;
  body: string;
  created_at: string;
  updated_at: string;
  is_owner: boolean;
}

export interface CommunityDetail {
  community: CommunitySummary;
  posts: CommunityPost[];
  next_cursor: number | null;
}

export interface CommunityFeedDetail {
  posts: CommunityPost[];
  next_cursor: number | null;
}

export interface CommunityCircleRequirements {
  target_roles: string[];
  skills: string[];
  degrees: string[];
  min_graduation_year: number | null;
  max_graduation_year: number | null;
  min_readiness_score: number | null;
  min_leetcode_score: number | null;
  min_leetcode_solved: number | null;
  min_github_score: number | null;
  min_github_repositories: number | null;
}

export interface CommunityCircleEligibility {
  eligible: boolean;
  reasons: string[];
  missing_profile_fields: string[];
  match_percent: number;
  fulfilled_conditions: number;
  total_conditions: number;
  readiness_score: number | null;
  leetcode_profile_score: number | null;
  leetcode_total_solved: number | null;
  github_profile_score: number | null;
  github_public_repositories: number | null;
  requirements: CommunityCircleRequirements;
}

export interface CommunityCircleSearch {
  mode: "browse" | "semantic" | "relevance";
  query: string;
}

export interface CommunityCircleCatalog {
  circles: CommunityCircle[];
  search: CommunityCircleSearch;
}

export interface CommunityCircle {
  id: number;
  name: string;
  motto: string;
  description: string;
  visibility: "public" | "private";
  owner_name: string;
  member_count: number;
  created_at: string;
  requirements: CommunityCircleRequirements;
  requirement_labels: string[];
  eligibility: CommunityCircleEligibility;
  member_role: "owner" | "member" | null;
  is_owner: boolean;
  invited: boolean;
  can_join: boolean;
  can_leave: boolean;
  can_collaborate: boolean;
}

export interface CommunityCircleMember {
  candidate_id: number;
  name: string;
  member_role: "owner" | "member";
  joined_at: string;
}

export interface CommunityCircleMessage {
  id: number;
  circle_id: number;
  author_id: number;
  author_name: string;
  body: string;
  created_at: string;
  updated_at: string;
  is_owner: boolean;
}

export interface CommunityCircleDetail extends CommunityCircle {
  members: CommunityCircleMember[];
  messages: CommunityCircleMessage[];
  can_manage_members: boolean;
}

export interface CommunityCircleInput {
  name: string;
  motto: string;
  description: string;
  visibility: "public" | "private";
  requirements: CommunityCircleRequirements;
}

export interface PlatformEvent {
  id: number;
  slug: string;
  title: string;
  description: string;
  event_type: string;
  starts_at: string;
  ends_at?: string | null;
  location?: string | null;
  is_virtual: boolean;
  status: "upcoming" | "past";
  interested: boolean;
}

export interface StandaloneResumeReview {
  resume_review_id: number;
  review: ResumeReviewPayload;
}

export interface ResumeReviewHistoryItem {
  id: number;
  target_role?: string | null;
  ats_score: number;
  created_at: string;
  standalone: boolean;
  session_id?: number | null;
}

export interface ResumeReviewDetail extends ResumeReviewHistoryItem {
  extracted: Record<string, unknown>;
  suggestions: string[];
  review: ResumeReviewPayload;
}

export interface DsaQuestion {
  question_id?: string;
  title?: string;
  difficulty?: string;
  topics?: string[];
  content?: string;
  signature?: string;
  examples?: Array<{ input?: string; output?: string; explanation?: string }>;
  constraints?: string[];
  starter_code?: Record<string, string>;
  followup?: string;
  test_cases_available?: boolean;
  visible_test_cases?: Array<Record<string, unknown>>;
}
