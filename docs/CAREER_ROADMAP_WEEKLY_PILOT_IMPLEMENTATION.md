# Career roadmap weekly pilot — implementation and release status

Updated 29 September 2026. This is an implementation record for the first slice of [the revised roadmap plan](CAREER_ROADMAP_REVISED_BUILD_AND_STUDENT_FLOW.md), **not** a claim that the full market-intelligence platform or student-outcome pilot is complete.

## What students can do in the pilot

An enrolled Junior Backend Developer student can keep the existing long-term Career Direction plan and additionally:

1. See an eight-competency prerequisite path and a **pilot-subset-only** time estimate. It is not a full job-readiness or hiring forecast.
2. Complete six baseline questions and a short practical explanation. Correct answers set at most `introduced`; a reviewer can mark the microtask `practiced`, never `demonstrated` from that diagnostic alone.
3. Receive one current-week learning objective selected from eligible prerequisites, official resource links selected from the closed registry, a bounded task contract, fallback/extension, checks, and a follow-up question. A student-described project is never presented as inspected code; there is a neutral task-tracker fallback.
4. Report a task as too hard, blocked, irrelevant, or inaccessible. Difficulty reduces the task and its rubric. Reduced tasks may earn `practiced` but not full demonstrated competency.
5. Submit a reviewable public artifact, explanation, and follow-up answer. A human admin reviews the artifact and every criterion; a submission cannot mark itself verified. The next week uses the updated competency state. Concurrent generation is serialized by candidate and constrained to one plan per student/week; submissions use version and idempotency checks.

The implementation uses a **short, deterministic LangGraph run** for objective selection, task customization, and validation. The application service alone persists state. There is no LLM assessment, autonomous browsing, code execution, or long-running graph paused between weeks. This is deliberate: the content and assessment contract need real pilot validation before an LLM is allowed to make semantic claims.

## Data created

The migration `supabase/migrations/20260929120000_career_learning_loop.sql` adds **six tables to the existing Postgres database**, not six new databases:

| Table | Pilot-scale expectation | Use |
| --- | --- | --- |
| `career_diagnostics` | Up to one row per student per role-pack version | Audit the baseline and review state. |
| `career_competency_states` | Up to eight rows per enrolled student for this pack | Current evidence level and a 90-day review reminder for demonstrated work. |
| `career_weekly_plans` | At most one row per student per calendar week | Preserve the accepted task and its version. |
| `career_weekly_submissions` | Zero or more per weekly plan, including revisions | Preserve submitted evidence and deduplicate retries. |
| `career_weekly_assessments` | At most one per submission | Record the rubric, reviewer and decision. |
| `career_learning_events` | Several per active student/week | Audit diagnostic, task, feedback and review transitions. |

For illustration only, 100 enrolled students completing four weeks could create around 100 diagnostics, at most 800 competency rows, up to 400 weekly plans, and a variable number of submissions, assessments and events. Those are cardinalities derived from the contract, **not measured adoption or actual database counts**. There are currently no new posting, skill-frequency, or salary observations from this slice.

The tables enable RLS and revoke direct `anon` and `authenticated` Data API access. FastAPI authorizes student-owned and admin-only routes. Pilot access is **closed by default**; after role-content, privacy, and reviewer-capacity sign-off, enroll explicit candidate IDs in `CAREER_LEARNING_PILOT_CANDIDATE_IDS`. Do not put broad IDs there as a substitute for review. The migration was authored and locally checked against model-based SQLite tests; it has **not been applied or exercised against the hosted Postgres project** in this work.

## Internal views

The Admin page now includes a live weekly-learning operations section with counts of diagnostics, reviewer backlog, weekly plans, submitted/verified work, revisions, and feedback events, plus the human review queue. These are operational counts, not learning-impact metrics.

The existing market admin view still has a source/programme registry and reviewed hiring-path records. Its role-demand and comparable-pay panels remain explicitly unavailable without a source panel and validated observations. Agents do **not** read the dashboard UI. The eventual planner must read only approved, versioned machine-readable claims from the governed layer, scoped to role, geography, experience, employment type and period. No such demand/pay claims were created here.

## Release gates and remaining work

- Review the eight competencies, prerequisite order, tasks, fallback rubrics, quiz wording, and seven resource links with a named backend-career expert; set allowed AI-assistance and evidence rules.
- Add a reviewer-assessed baseline challenge or equivalent prior-work assessment for advanced placement. The current introductory quiz cannot safely skip foundational prerequisites, so its first-week personalization is intentionally conservative.
- Approve the consent, retention, deletion and reviewer-access policy for student explanations and linked code; enroll a small cohort only after that sign-off.
- Apply and smoke-test the migration in a staging Postgres/Supabase project, including RLS/grants, concurrency and indexes. Then test the complete browser flow with a non-admin and reviewer account. The local SQLite tests are not a substitute.
- Check real reviewer workload and inter-reviewer agreement. A checkbox alone cannot establish authenticity or authorship; manual review is provisional until a calibrated rubric and safe artifact checks are in place.
- Add a second reviewed role pack and prove the graph is not effectively hardcoded to backend. Add retention/reinforcement, mentor escalation and explicit task abandonment rules based on pilot feedback.
- In parallel, approve market-source reuse, build a scheduled collector and canonical posting/change model, validate skill extraction with labelled examples, then publish scoped claims only after coverage, precision/recall, employer-concentration, freshness and pay-comparability gates. No posting volume or salary disclosure rate has been measured yet.
- Set up a consented comparison cohort with a pre-registered week-four verified-artifact outcome. Do not promise learning, application, salary or hiring uplift from functional tests or dashboard counts.

## Verification performed locally

`python -m unittest backend.tests.test_career_learning backend.tests.test_career_planner backend.tests.test_career_market -q` passed 24 focused tests, including an HTTP authorization/diagnostic smoke test. `python -m unittest discover backend/tests -q` passed 110 tests before that last test was added. `npm run build` passed with the existing Vite large-chunk warning. The tests cover the diagnostic evidence ceiling, reduced-task ceiling, prerequisites, idempotency, plan refresh, admin-review gate, closed pilot allowlist, and existing planner/market behavior. Hosted database migration and live browser review remain unverified.
