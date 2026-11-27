# Career roadmap platform — implementation and release gates

Updated 29 September 2026. This records what the code now does, what was validated locally, and what remains unavailable. It is not a claim of live market coverage or proven student benefit.

## End-user flow

1. A student creates a Career Direction goal with role, target date, location, opportunity type, weekly hours, constraints, and optional prior work. The long-term plan distinguishes self-reported information from connected activity and assessed proof; capacity and salary feasibility are separate.
2. An explicitly enrolled Junior Backend Developer pilot student takes a six-question diagnostic and writes a short practical explanation. Correct answers introduce concepts; they do not demonstrate mastery. A human reviewer can mark the explanation practiced. The student may describe an accessible project; otherwise tasks use a neutral task-tracker scenario.
3. Each week a short LangGraph run selects a prerequisite-eligible objective, chooses a closed-registry learning resource, customizes a practical task to available hours and project context, and validates the task contract. The application service alone persists one versioned student-week plan. A small fallback cannot be counted as a fully demonstrated competency.
4. The student applies the concept, submits a public artifact and an answer explaining their own work. A human reviewer inspects the artifact, scores every check, and verifies understanding before granting demonstrated evidence. Submitted text and links remain untrusted; the platform never executes student code.
5. Feedback such as too hard, blocked or irrelevant changes the current unsubmitted task. Two difficult/blocked weeks in 28 days flag mentor support. Demonstrated competencies become **effectively stale for planning after 90 days**; they stay historically recorded in the database but require a reinforcement task before they unlock later prerequisites again.
6. If a reviewed, fresh, properly scoped market claim exists, its skills may break ties between equally eligible objectives. A published claim can provide bounded salary context only for the same role, India, entry experience, full-time/internship type, pay period and pay basis. Without one, the roadmap says market data is unavailable. The student sees denominators and limitations, not a market-wide promise.

## Data and dashboards

This uses **one existing Postgres database**, not multiple new databases. The previous market registry migration adds 2 tables, the weekly-loop migration adds 6, and the market-observatory migration adds 7: **15 additional career-focused tables across these three migrations**, plus the pre-existing planner tables. These migrations were authored but **not applied to a hosted Postgres project** in this work.

The seven observatory tables contain collection runs, one canonical posting per source/external ID, posting change events, reviewed skill mentions, reviewed pay observations, extraction audits, and published claims. Descriptions are parsed transiently and stored only as a hash/presence bit. Repeated daily collection updates `last_seen_at` rather than making a daily snapshot row. A source needs an approved access review, separately approved collection/reuse rights, a configured fixed-host board adapter, and the global disabled-by-default switch. A scheduler invokes one short collection run per source/day; no student request initiates collection.

Admin dashboards now have:

| View | Actual inputs | Can it influence a roadmap? |
| --- | --- | --- |
| Role and skill observatory | Active scoped canonical postings and reviewer-approved skill mentions; counts and denominator | Only after a separate scoped claim passes gates and is published. |
| Posting pay | Reviewed employer-disclosed observations, pay basis/period and panel coverage | Only a comparable, published pay claim; no general fresher median. |
| Collection health | Registered/rights-approved sources, latest run outcomes, new/changed/closed records and review backlog | No direct influence; a failed/stale panel prevents claim use. |
| Claim review | Source-panel quality, employer concentration, description coverage, labelled precision/recall confidence bounds, review coverage and pay coverage | Reviewer publishes or revokes; claims expire and are rechecked at read time. |
| Weekly learning and assessment | Diagnostics, competency review dates, tasks, submissions, revisions, mentor support signals | The next week uses assessed competency state and feedback. |
| Hiring pathways | Manually reviewed programme editions and application/deadline facts | Only fresh, published, role-compatible programme cards. |
| Product impact | No comparison cohort yet | None. Usage counts are not causal evidence. |

The dashboard UI is **not an agent tool**. The plan service reads only approved claim records, and the weekly planner receives only the vetted claim payload. Raw posting text and pending extraction do not become instructions or student advice.

## Data volumes: planning bounds, not measured data

At deployment start the expected new market counts are **zero** until authorized employers are configured and the scheduler runs. There is no validated source panel, observed salary-disclosure rate, or honest live posting forecast yet. The first skill-claim gate requires at least 10 approved, fresh sources, 50 comparable described postings, 10 employers, no employer above 25% of the segment, 90% description coverage, 95% of detected mentions reviewed, and a 100-label independent audit whose Wilson lower bounds reach 0.80 precision and 0.75 recall. Pay additionally needs 30 comparable reviewed disclosures, 30% panel coverage, 10 employers, and 95% review coverage. These are minimum publication gates, not targets or guarantees that enough Indian entry-level pay data will exist.

For an **illustrative** panel of 10 boards and 500 unique postings, storage would be about 10 source rows, 500 canonical posting rows, 500 initial creation events, a variable number of later change events, and skill/pay rows proportional to what is actually detected. It would **not** create 500 new posting rows each day. If all 10 boards change 5 jobs daily, roughly 50 change events/day would be created; that is arithmetic, not a measured rate. For 100 enrolled students over four active weeks, the weekly loop allows at most 400 student-week rows, up to 800 competency rows for the one backend pack, plus actual submissions/assessments/events. Reviewer workload is potentially large: every candidate skill/pay observation used for a claim needs review. Do not enable a broad panel without staffing and measured throughput.

## Quality and safety boundaries

- Supported collection adapters are Greenhouse, Lever and Ashby public board formats, after source-specific rights review. Official API format references: [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html), [Lever Postings API](https://github.com/lever/postings-api), [Ashby public job posting API](https://developers.ashbyhq.com/docs/public-job-posting-api). API availability is **not** permission to collect or reuse a particular employer's data. The collector uses fixed API hosts, HTTPS, no redirects, response-size/time limits, an idempotency key, and a volume-drop safety check.
- Role, location and entry-level classification are intentionally conservative. Unknown classifications are excluded from comparable claims. Alias extraction is deterministic and reviewed; the audit endpoint currently records a reviewer's aggregate labels and method note, **not** a machine-verifiable label manifest. Audit quality still depends on a trustworthy independent review process.
- Skill share describes mentions among scoped descriptions, not importance or likelihood of hiring. Pay range-midpoint medians describe disclosed postings only, not salaries paid. At read time, claims are withheld if the source panel is stale/revoked, any gate fails, denominators drift by over 10%, skill share by over 10 percentage points, or pay midpoint median by over 20%. An older saved plan also drops its displayed market/salary context if the underlying claims no longer qualify; the historical record is retained for audit.
- The curriculum pack is closed and marked `pilot_content_review_pending`; the pilot allowlist is empty by default. There is no automatic LLM artifact assessment, autonomous browsing, or claim generation. A human is required for demonstration and claim publication.
- Source/grant tables use RLS with direct `anon`/`authenticated` table access revoked; FastAPI enforces student ownership and admin review. This must still be checked on the deployed project.

## Deployment and validation sequence

1. Assign a named career-content reviewer, student-work reviewers, market-data rights approver, and market-claim reviewer. Approve the backend pack, artifact rubric, privacy notice, retention/deletion policy and provider treatment of student work. Without these, leave `CAREER_LEARNING_PILOT_CANDIDATE_IDS` empty.
2. Apply the foundation, weekly-loop, and observatory migrations **in timestamp order** to a staging Postgres project. The updated market source model requires the observatory source columns before deploying the new backend. Verify schema constraints, indexes, RLS, grants, admin routes, student isolation and rollback in staging. SQLite unit tests are insufficient for this gate.
3. Configure only rights-reviewed employer boards. Keep `CAREER_MARKET_COLLECTION_ENABLED=false` until source-specific access and reuse reviews are recorded. Schedule `python -m backend.career.market_collect --source-id ID` externally once per source/day. Monitor failed runs, volume drops, classification coverage, duplicate rates and pay disclosures before interpreting any chart.
4. Independently label a real extraction sample, review mentions/pay, inspect claim previews, then publish only scopes that pass. Do not backfill artificial counts or infer pay where the source omits it. Revoke a claim when terms, feed quality or extraction validity changes.
5. Pilot the weekly loop with a small consented cohort and a staffed reviewer queue. Pre-register a week-four outcome such as independently verified practical artifacts per student-hour and compare against the existing static roadmap/checklist under comparable starting conditions. Instrument assignment and follow-up **before** claiming a product uplift. No such experiment has been run here.
6. Add a second expert-reviewed role pack and a reviewer-assessed prior-work challenge before opening weekly learning to the other roles. The existing long-term planner names three roles, but the guided weekly pack currently covers backend only. Campus outcomes need separate authorized university data and identity checks.

## Verification performed here

Synthetic SQLite tests cover board normalization, intervals/change events, rights/feature switches, claim gates and revocation, weekly task prerequisites, human assessment, feedback/idempotency, reinforcement and mentor signals. The frontend TypeScript/Vite production build passes. No live board collection, hosted Postgres migration, browser end-to-end review, independent market audit, consented outcome comparison, or measured uplift has been completed. Those are release gates, not optional polish.
