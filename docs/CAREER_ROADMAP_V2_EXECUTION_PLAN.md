# Career Roadmap v2: execution plan from the current product

**Date:** 24 September 2026  
**Status:** Supporting execution detail. [The final specification](CAREER_ROADMAP_FINAL_SPEC.md) is the canonical starting point; no application code or database migration is included here.  
**Scope:** Career tab → Roadmap, its internal job-market dashboard, and integration with existing student evidence and practice features.

## 1. Product outcome

When a student builds a roadmap, the product should answer five questions:

1. What target role, employment type, location, pay goal, and deadline did the student mean?
2. What can the platform actually verify about the student's present skills and work?
3. What do recent, relevant job postings repeatedly ask for, and how strong is that sample?
4. Which preparation tasks fit the student's available weeks and hours?
5. What is the next task, how will its completion be demonstrated, and what would change the plan?

The output is an actionable preparation plan with a dated market context. Feasibility means whether the **preparation path** fits the student's constraints, whether there is enough observed market evidence for the target, and whether a pay comparison can be supported. It is not a hiring probability.

## 2. What exists and what must change

| Existing component | Current state | v2 action |
| --- | --- | --- |
| `backend/career/planner_schemas.py` | Role, income, and explore modes; target date, location, work preference, weekly hours, salary basis, manual evidence | Add employment type and explicit student confirmation of imported facts; make role and income intent unambiguous |
| `backend/career/planner_service.py` | Three static roles; keyword matching; fixed tasks and hours; market is `not_connected` | Use versioned role rubrics, verified evidence, market snapshots, gap ranking, and three distinct feasibility assessments |
| `backend/career/planner_graph.py` | Small synchronous build/validate graph | Keep deterministic analysis and validation; add context assembly and claim checks before saving |
| `backend/readiness/service.py` | Resume, interview, DSA, verified LeetCode and GitHub signals | Expose role-relevant underlying evidence to the planner; avoid relying on the single readiness score |
| `backend/career/mission_service.py` | Missions use the active plan's role track and record completion evidence | Link suitable missions to roadmap requirements and update evidence after review |
| `backend/career/planner_models.py` | Saved plan, manual evidence, milestones, progress events; one active plan | Save market/evidence/rubric version references and preserve progress across replans |
| `frontend/src/components/CareerDirectionPlanner.tsx` | Form, feasibility card, salary placeholder, timeline and evidence map | Prefill known facts, show market coverage and reasoning, actionable milestones, and change summaries |
| `frontend/src/pages/CareerPage.tsx` | Planner is one of several tool cards | Put current target and one next action above the tool directory; use the roadmap to route into practice |

Two current behaviours need early correction: an unrecognised role can silently fall back to Backend Developer, and a keyword in a student-supplied project description can be labelled `documented`. Neither is strong enough for a personalised feasibility decision.

The older `docs/CAREER_DIRECTION_PLANNER_FEATURE_PLAN.md` is a broad design reference. This document is the build order for the currently implemented slice.

## 3. The intended data flow

```text
Scheduled job observation (daily initially)
  → normalized postings → quality checks → role/location/type aggregates
  → versioned market snapshot (published every 14 days) → internal market dashboard
                                      ↓
Student goal + confirmed profile + verified activity/evidence
  → role rubric → evidence gap map + market comparison
  → preparation, market-evidence and salary feasibility
  → milestone schedule + alternatives + next action
  → practice/missions/resume/interviews → new evidence → proposed plan update
```

Roadmap creation reads a completed market snapshot. It does not wait for a new collection run. A stale or missing snapshot degrades the market and salary portions explicitly; the student can still receive a preparation roadmap based on the reviewed role rubric and their evidence.

## 4. Internal market dashboard and data pipeline

### Pilot scope

Start with the three roles already supported: junior backend developer, junior data analyst, and entry applied ML engineer. Collect India-relevant internship and entry-level postings for a short, explicit list of cities and remote roles. Start with a manually maintained company-board list and adapters for Greenhouse, Lever, and Ashby. Add an aggregator only if the pilot shows important role or location gaps. Do not label sampled posting counts as total market vacancies.

Expand later in batches: frontend/full-stack, data engineering, cloud/DevOps, QA/SDET, cybersecurity, mobile, and other CSE tracks based on student demand and observed source coverage. Each role needs its own reviewed rubric and task templates; new job titles alone do not create a usable roadmap track.

### Collection and normalization

Observe selected feeds daily at first, with retries and per-source run logs; calibrate the pull interval after measuring how long postings remain visible. Publish a reviewed market snapshot every 14 days. Keep `source`, `source_posting_id`, URL, employer, title, description, location, remote status, employment type, experience requirement, first/last seen, posting status, salary amount/currency/period/basis, and collected time. Preserve raw responses for extraction QA and store normalized fields for querying. A fortnightly-only pull misses short-lived postings and cannot support a trustworthy opening-flow trend.

Normalize title aliases into role families; classify internship versus full-time and junior versus experienced; identify required versus preferred skills. Deduplicate within and across sources using source IDs plus an employer/title/location/content fingerprint. Map skill synonyms to canonical skills; retain the quoted description span or source field that supports each extracted requirement. Run a manual review sample every collection cycle because job descriptions often mix requirements, preferences, and generic company text.

Create versioned aggregates for role × location × employment type × seniority: unique postings, distinct employers, top required and preferred skills, experience distribution, salary disclosure rate, and salary distribution where comparable. Every aggregate carries snapshot time, sample size, sources, and quality status.

### Internal dashboard

The dashboard has two views:

1. **Market view:** sample counts and trends by role/location/type, top skills and changes between snapshots, experience requirements, salary disclosure and comparable pay ranges.
2. **Data health view:** source failures, last successful run, new/removed postings, duplicate rate, missing fields, skill extraction review accuracy, and thin segments.

The dashboard is an operations tool. Roadmap generation consumes the versioned aggregates through a backend service rather than reading dashboard components or raw postings directly.

### Confidence rules to pilot and calibrate

Every student-facing market claim needs a published quality decision for its exact role/location/type/seniority segment. The pilot's **provisional** floors are 50 usable unique descriptions from 10 employers for a student-facing skill percentage, and 30 comparable employer-disclosed salaries from 10 employers for a descriptive pay distribution. Counts alone do not prove representativeness: review extraction accuracy, employer concentration, and selection bias before publication. Trend cards additionally require daily observations, a stable source panel, comparable classification, and sufficient baseline volume. Thin segments show limited evidence or a clearly labelled broader region. Posted pay, predicted pay, stipend and full-time CTC remain separate. The full claim rules are in [the evidence quality plan](CAREER_ROADMAP_EVIDENCE_QUALITY_PLAN.md).

If collection fails, the last completed snapshot remains available with its date. At 14–30 days old, mark it stale; after 30 days, stop making current-market claims. The daily observation log can check whether an individual posting remains published, but a listing shown to students as active still needs an explicit recent-status rule.

## 5. Student evidence and role requirements

Create a `CandidateCareerEvidence` projection from existing profile, resume review, interview reports, DSA attempts, verified LeetCode and GitHub snapshots, submitted missions, and manually entered work. Each evidence item records its source, timestamp, skill/criterion mapping, and one of these states:

- **Demonstrated:** a specific artifact or assessed result supports the criterion.
- **Indicated:** a verified activity signal supports part of the criterion, but does not prove mastery.
- **Self-reported:** the student asserted it without assessment.
- **Not assessed:** there is no useful evidence yet.

Examples: LeetCode can indicate DSA practice and consistency; it cannot prove API design or ML deployment. A GitHub repository can support project ownership when the review identifies relevant code and artifacts; a profile score alone cannot prove a particular skill. A missing result means **unknown**, not that the student lacks the skill.

Make role rubrics versioned and inspectable. Each requirement needs a canonical skill, importance, prerequisite links, acceptable proof, suggested task/mission, and initial effort range. Market frequency may change its priority, but a single noisy posting cannot rewrite the rubric.

## 6. Planning and feasibility logic

### Goal handling

- **Role-first:** resolve the requested role to a supported family. If the match is uncertain or unsupported, ask the student to choose from likely matches; never silently assign Backend Developer.
- **Income-first:** compare a small set of supported role paths after normalizing amount, period, currency, pay basis, location and employment type. Return alternatives when pay evidence is thin.
- **Explore:** compare two or three tracks using interests, demonstrated evidence, requirements and market coverage. Begin with short role-sampling tasks, then let the student choose a direction.

Add internship/full-time to intake, as it materially changes requirements and pay. Prefill profile and previously assessed evidence, allow corrections, and ask only for missing or uncertain facts. Preserve target date, weekly hours, constraints and work preference already collected.

### Three feasibility results

1. **Preparation feasibility:** estimate work for the highest-priority gaps and prerequisites; compare low/central/high effort ranges with `(weeks until target × sustainable weekly hours)` and a buffer. Show whether the proposed work fits, is tight, or needs a changed date/scope. Initial effort estimates are assumptions, calibrated from real milestone completion.
2. **Market-evidence feasibility:** show how much relevant entry-level/internship evidence exists for the selected role and location, and whether the segment is broad enough to guide choices. This is observed sample coverage, not the student's chance of receiving an offer.
3. **Salary feasibility:** compare like with like only: stipend with stipend, and matching currency, period and pay basis for full-time pay. Show the observed range and disclosure count where supported; otherwise report that the comparison is unavailable.

When the original goal does not fit, give concrete scenarios: later date, more weekly hours, smaller proof-of-work scope, adjacent role, broader location, or an exploration phase. Recalculate the schedule for each scenario; do not display generic motivational text as an alternative.

### Roadmap construction

Rank tasks using requirement importance, observed market recurrence, evidence gap, prerequisite order, and task value. Select a small number of tasks that produce visible artifacts. Every milestone has: the reason it appears, required input, completion proof, estimated effort range, target week, associated criterion, and a route to an existing feature or an external project task.

The first screen shows one next action. The full timeline shows dependencies and a small number of phases. The student can mark work in progress, but a completed mission/interview/resume/DSA task updates the criterion only when the corresponding evidence actually supports it.

## 7. Replanning and product integration

Save the versions of the role rubric, candidate evidence snapshot, market snapshot, and planning algorithm used for each plan. Keep historical plans so a result can be explained later. On a new market snapshot or new student evidence, show **"Your plan can be updated"** and a short change preview. Preserve completed milestones and notes when generating the replacement plan; remap matching criterion keys and ask before dropping unmatched work.

Connect the Career landing page to the active goal and next action. Route roadmap tasks into LeetCode/DSA practice, GitHub/project review, resume analysis, interviews, and missions where applicable. Use the readiness recommendation when there is no active plan. Completion data and student corrections feed the next plan update. Do not automatically treat a click or a self-marked milestone as verified competence.

## 8. Storage and API boundaries

Add internal records for source configuration, collection runs, normalized postings, extracted skill mentions, and published market snapshots. Keep candidate evidence and plan history separate from market data. New market tables should be server-controlled and inaccessible to candidate-facing Data API roles; the existing FastAPI layer exposes only the aggregate and plan fields students need. The source/run/snapshot IDs and algorithm version are persisted with each generated plan for reproducibility.

Recommended service contracts:

```text
MarketSnapshotService.get(role, location, employment_type, seniority)
CandidateCareerEvidenceService.get(candidate_id)
RoleRubricService.get(role_key, version)
RoadmapService.generate(goal, evidence, rubric, market_snapshot)
RoadmapService.preview_replan(active_plan, changed_inputs)
```

Keep the existing candidate planner endpoints and expand their response contract. Add an internal market-summary and health API for the dashboard. The user-facing `analyse` request should operate on cached, completed evidence and market snapshots; it should not fan out to job sources.

## 9. Delivery sequence and release gates

Time estimates assume one full-stack engineer with part-time product/data review; parallel staffing can shorten calendar time. They are planning estimates, not a commitment.

| Batch | Estimated effort | Deliverable | Gate |
| --- | --- | --- | --- |
| 0. Define and measure | 3–5 days | Three role rubrics, 20–30 student personas, source-board shortlist, labelled job-description sample, baseline current-roadmap review | Reviewers agree on role criteria and what counts as demonstrated evidence |
| 1. Personalization foundation | 1–2 weeks | Evidence projection, imported/confirmed profile facts, employment type, correct role resolution, v2 result contract | Plans for contrasting personas differ for defensible reasons; unsupported roles never silently map to Backend |
| 2. Market pipeline pilot | 2 weeks plus second refresh | Source adapters, normalization, deduplication, source health, internal dashboard, published snapshots | Two collection cycles complete; coverage and extraction review show which segments are usable |
| 3. Feasibility and roadmap engine | 1–2 weeks | Three feasibility results, ranked gaps, capacity-aware milestones, scenarios, snapshot provenance | Every numerical claim resolves to stored inputs; missing market/pay data falls back cleanly |
| 4. Career experience | 1–2 weeks | Improved intake/results, one next action on Career, deep links to features, update preview and progress preservation | Student can start, complete, and understand a task on desktop and mobile |
| 5. Pilot and calibration | 2 weeks | Reviewer audit, student pilot, effort adjustment, coverage expansion decision | No critical factual/schedule errors; students understand and start the recommended task |

Batch 1 and the source coverage experiment in Batch 2 can proceed together. Do not expand to every CSE role until the first three tracks have enough data and their plans pass the pilot.

Batch 2 can establish a first role/skill snapshot after a reviewed collection period. A sustained trend card needs at least four comparable fortnightly periods (roughly eight weeks of observations), so its release gate is later. Salary comparisons may take longer if disclosed pay is sparse.

## 10. Evaluation and decisions

Use a held-out set of student personas and job descriptions to check role resolution, required/preferred skill extraction, evidence-state precision, salary units, and generated-plan reasoning. Test thin market segments, missing salary, stale snapshots, income-first and explore modes, impossible deadlines, duplicate postings, and replanning after milestone completion. Have two reviewers inspect a sample of roadmap outputs for relevance and unsupported claims.

Track product outcomes: percentage of students who start the first recommended task within seven days, complete an evidence-bearing milestone, return after an update, and report that the plan was clear and realistic. Track data quality separately: unique usable postings and employers per target segment, freshness, duplication, salary disclosure, and extraction precision. Avoid using vacancy count or readiness score as the sole success measure.

At the end of the first two market collections, decide which role/location segments deserve a market-backed claim, which need an aggregator or another source, and which should remain rubric-led. At the end of the student pilot, revise task order and effort estimates using observed completions and reviewer feedback.

## 11. First implementation backlog

1. Freeze v2 plan and market snapshot response shapes with sample personas and clear missing-data states.
2. Correct role fallback and evidence-state semantics in the current planner.
3. Build the candidate evidence projection from existing readiness and activity records.
4. Add employment type and confirmed imported facts to the planner intake.
5. Run the job-source coverage experiment; normalize and review a labelled sample.
6. Build the internal market snapshot and data-health dashboard.
7. Replace the market placeholder with snapshot-backed gap and feasibility logic.
8. Wire milestones to practice/missions and implement progress-preserving replans.
9. Run the reviewer and student pilot before expanding role coverage.

## Source documentation used for the feed pilot

- [Lever Postings API](https://github.com/lever/postings-api)
- [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- [Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api)

These documents establish available posting endpoints and fields. Actual India entry-level coverage and field completeness must be measured in Batch 2.
