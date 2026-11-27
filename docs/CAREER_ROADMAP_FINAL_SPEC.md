# Career Roadmap: rebuilt product and delivery plan

**Date:** 24 September 2026  
**Status:** Proposed decision plan; supersedes the earlier roadmap specification. No implementation is claimed.  
**Scope:** Career → Roadmap for Indian CSE students seeking internships or first full-time work.  
**Principle:** A roadmap is useful only if it changes a student's next decision and improves their preparation for an attainable hiring path. A larger jobs database is not the objective.

## 1. The decision we are making

Build a personal preparation and opportunity plan, not a generic list of skills and not a prediction of who will get hired. Start with a small, tested product that combines a student's verified evidence, a reviewed role standard and a real target date. Add market and campus data only when it demonstrably improves the decisions the student makes.

The central hypothesis remains **unproven**: a personalized roadmap will produce more useful actions and better intermediate outcomes than a short, reviewed checklist for the same target. We will test that before funding a broad market-data operation.

The proposed order is:

1. Fix today's planner and ship a first-party-evidence roadmap for the three existing role families.
2. Test it against a simpler reviewed checklist with students.
3. Pilot the hiring channels that matter to those students: campus drives, national fresher programmes and off-campus postings.
4. Build a recurring market-data pipeline only for channels and claims that pass coverage, quality and incremental-value gates.
5. Expand roles, campuses and integrations gradually, with permanent review ownership.

This is deliberately not a commitment to scraping every portal or showing a market percentage on every plan.

## 2. What exists, and what does not

The repository already has a Career roadmap/planner, three role templates (Junior Backend Developer, Junior Data Analyst and Entry Applied AI/ML Engineer), saved plans, readiness signals, and linked practice features. `backend/readiness/service.py` can supply signals from DSA, verified LeetCode/GitHub activity, resume and interview work. `backend/career/planner_service.py` currently returns `market: not_connected`, uses coarse text evidence, and can silently fall back from an unsupported role to Backend Developer. `backend/career/planner_routes.py` imports only limited candidate context. The candidate profile stores a free-text university name, but there is no structured university, placement-calendar, placement-outcomes or placement-cell access model. The current account roles are candidate/admin; a university partner integration is **new work**, not an existing data asset.

| Existing project area | Near-term change | Later change only if warranted |
| --- | --- | --- |
| Career planner service/graph/schemas | Explicit supported-role selection; evidence labels; reviewed rubrics; stable plan version and source notes | Channel-aware opportunity matching and qualified market findings |
| Readiness, DSA, LeetCode, GitHub, resume, interview | Project underlying evidence into role criteria; never equate an aggregate score with a skill | Calibrate evidence quality and milestone effort from outcomes |
| Career page and planner UI | Goal, next action, why it matters, completion proof, route to relevant feature | Deadline-aware opportunity cards and pathway comparison |
| Candidate profile | Ask student to confirm imported degree, graduation year and institution; ask optional eligibility inputs | Verified university membership and partner data consent |
| Data/operations | Reviewed role rubrics and versioned evidence projections | Programme/campus registry, source panel, claim publishing and operations dashboards |

No university employee should receive access to a student's private goals, resume or activity merely because the profile contains that university's name.

## 3. The product students should feel

The first roadmap screen should answer: **What am I aiming for? Am I eligible for a particular route? What should I do this week? What evidence will prove it? What date am I working toward?** It should show one priority action before a long timeline.

Example experience, not a fabricated data claim:

> “Target: backend internship, August application window. Your verified DSA practice shows consistency, but we have not assessed API testing. Build and submit one tested API endpoint this week. This supports the backend rubric. A campus drive may have a different eligibility and assessment path; confirm your college and academic constraints to see it.”

A relevant opportunity card says whether it is a **campus drive**, **national assessment programme**, or **direct posting**; who is eligible; application/test/deadline dates; the source and last-checked date; and any unknowns. If there is no trustworthy matching opportunity, the roadmap remains a preparation plan and says so.

After the student finishes a linked mission, DSA task, project, resume review or mock interview, the planner shows the new evidence and asks whether to revise the plan. It preserves completed work, annotations and previous plan versions. A score, repository link, or resume keyword is not automatically proof that a criterion has been demonstrated.

The plan can display separate assessments for preparation fit, known route eligibility, observed opportunity coverage and compensation comparability. It must not turn these into one opaque “success probability” or imply that a user will receive an offer.

## 4. Model the Indian fresher market correctly

Two independent axes prevent misleading aggregation:

| Axis | Values to start with | Why it matters |
| --- | --- | --- |
| **Hiring channel** | Campus drive; national/open fresher assessment or hiring programme; direct off-campus posting; internship programme | A drive with one exam and many hires is not represented by one job advert. Deadlines and eligibility differ by channel. |
| **Employer segment** | IT services/mass recruiter; GCC; product company; startup; other/unknown | Skill emphasis, selection stages and pay distributions differ. Segment is not itself a channel. |

Role family, location, degree/branch, graduation cohort, experience level, employment type and source/date are further dimensions. Do not pool incompatible cohorts in trends, skill frequencies or pay summaries.

[TCS's official NQT page](https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring) shows why the programme model matters: it describes a registration/application/test flow and separate Prime and Digital compensation tiers. [Wipro's official early-careers page](https://careers.wipro.com/content/Early-Careers/) lists distinct programmes including Elite and WILP. These examples support modelling routes and tiers; their dates, eligibility and amounts must be checked again before use in a student's plan.

### Source-of-truth hierarchy by claim

| Claim | Preferred evidence | Permitted fallback | Never infer from |
| --- | --- | --- | --- |
| Programme deadline, eligibility, assessment, employer pay tier | Current employer page/portal or verified placement-cell notice | Human-reviewed dated official document | Blogs, old mirrors, job-count trend |
| A student's campus drive availability | Authorized placement-cell calendar or notice for that campus/cohort | Manually verified campus notice | General employer careers page |
| Role tasks and preparation criteria | Reviewed rubric, labelled job-description sample and domain reviewer | Reviewed expert rubric marked as such | Raw LLM output or keyword frequency alone |
| Observed online posting movement | Fixed comparable source panel, deduplicated and QA-passed | No percentage; dated qualitative note | Changing source pool or broad industry index |
| Broad hiring climate | Primary industry index/report with its stated scope | Dated context only | Claim that a site's index represents all campus hiring |
| Salary | Current official programme tiers, comparable disclosed posting ranges, or campus outcomes with cohort | “Not enough comparable data” | Cross-channel blended median or self-reported anecdotes |

One authoritative source can establish an exact programme date or tier; a universal “two sources for every claim” rule would perversely reject direct employer facts. Independent corroboration is valuable for broad trend interpretation, where source coverage and denominators matter. Two sources that measure different populations are **not** agreement.

## 5. The data products worth building

### A. Reviewed role standards — build first

Start with the three existing roles. Each rubric lists criteria, why each matters, acceptable evidence, common alternative proofs, estimated effort (initially labelled **expert estimate**), and reviewer/version. Include role-adjacent paths but do not mark unsupported roles as Backend Developer. An unsupported request gets explicit nearest options and an honest “not yet supported” state.

Map student evidence to `demonstrated`, `indicated`, `self-reported`, or `not assessed`, with source, timestamp, recency and criterion-specific reasoning. Verified LeetCode activity can indicate DSA practice; it cannot demonstrate production backend engineering. Interview feedback may support a specific communication criterion, not global employability.

### B. Hiring programme and campus registry — pilot after the value test

Use structured records for employer, programme/track, channel, employer segment, role family, target cohort, degree/branch/GPA/backlog eligibility if stated, selection stages, application/test/drive dates, location, official pay tier, source URL, checked-at, status, reviewer and expiration. A programme may recur yearly; keep edition/version history rather than overwriting last year's facts.

Pilot 20–30 relevant programmes/companies and one willing campus only **if** those choices match the sampled students' actual routes. This is a pilot size, not a claim of market coverage. Manual curation is appropriate for high-impact facts such as deadlines and eligibility. Refresh open/deadline-sensitive records frequently during active windows and expire uncertain records automatically. Student-facing cards link to the authoritative application source.

The university feed begins as an optional, explicit partnership. Desired inputs are placement calendar/notices, participating companies and tracks, eligibility, programme/semester dates, curriculum timing and aggregated placement outcomes. We must first confirm whether the partner can provide each field and under what terms. Do not build an institution-wide dashboard on the assumption these data exist.

### C. Off-campus job-description panel — conditional, not foundational

Sample official employer careers and public ATS feeds (for example [Greenhouse](https://developers.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api) and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api)) for India, 0–2 years and selected role/location combinations. Record failures, duplicate/reposted jobs, source changes, requirement text, seniority ambiguity, pay basis and extraction confidence. Manually label a gold sample before automated classification. This panel measures **observed online postings**, not all fresher hiring.

An aggregator or licensed vendor may be assessed if it fills a measured gap. Require a contract/source-rights review and a representative sample scored against the gold set for fresher precision, role precision, channel coverage, duplicates, freshness, pay quality and actual India coverage. Do not buy or scrape volume based on a vendor's total-row claim. Official contextual series such as [Info Edge's JobSpeak reports](https://www.infoedge.in/InvestorRelations/NaukriJobSpeak) may contextualize conditions, but cannot be joined to ATS counts as though they share a denominator. [ILO's methodological review](https://www.ilo.org/publications/methodological-issues-related-use-online-labour-market-data) is a useful warning about online vacancy data coverage and volatility.

If the panel fails, publish dated, reviewer-labelled **role requirement notes** from the hand-labelled sample. No “backend up 15%” or skills percentage in the student product. This is a viable fallback, not a failed roadmap.

### D. Outcomes and compensation — later, with tight cohort definitions

University outcomes should, if provided, be aggregated by campus/programme, degree/branch, cohort, channel and employer segment where sample sizes permit. Alumni or student-contributed outcomes need separate opt-in, verification and bias labels. [NIRF definitions](https://login.nirfindia.org/Content/DataDefinitions/User_Manual_IR_23.pdf) are relevant for institution-level context, not a role-specific fresher salary estimator.

Show official programme tiers as tiers; disclosed posting pay as a separate distribution; campus outcome distributions as a separate cohort. Do not compute one blended “AI engineer fresher median” across mass recruiter, startup, product and campus samples. If the cohort is sparse or pay basis ambiguous (CTC versus stipend versus base), show no number. Never use salary as a hiring probability.

## 6. What “trends” can honestly mean

A line such as “backend market up 15%” is allowed only after we have a stable, same-source panel and a precisely defined metric. Example wording:

> “The 14-day average of active junior-backend postings on the same tracked employer boards in Bengaluru changed from 200 to 230 (+15%) between the two stated windows. These boards do not include campus drives or all Indian hiring.”

Those figures are an **illustration**, not an observed result. The underlying dashboard must show counts, employers, channel, role/location filters, collection completeness, taxonomy version, additions/removals, deduplication and confidence. A two-window change is not automatically a trend; call a sustained direction only after several comparable windows and review. If the panel changes, suppress percentage movement until comparable backfilled windows exist. A programme calendar uses upcoming/closed dates, not posting-growth percentages. A trend should affect a student's roadmap only if it pertains to that student's intended channel, role, location and time horizon.

## 7. Internal views, built as operations tools

1. **Pathways and deadlines:** programme/campus records due for verification, active windows, eligibility coverage and upcoming dates.
2. **Source coverage and quality:** population by channel/role/location/cohort, stale records, failed pulls, duplicate rate and gold-set precision. An apparent volume surge must show whether the source mix changed.
3. **Role requirements and online market:** reviewer-labelled recurring criteria, stable-panel online movement and gaps, with scope shown next to every chart.
4. **Pay and outcomes:** programme tiers and comparable cohort distributions; missingness and source age remain visible.
5. **Roadmap quality and impact:** unsupported requests, incorrect evidence labels, claim provenance failures, reviewer load, experiment arms, follow-up and longer-term outcomes.

These are internal quality-control views. Students receive only separately approved, relevant facts, not raw exploratory charts or unreviewed counts. The first dashboard to build after the value test is pathways/deadlines plus source quality, not a polished national jobs graph.

## 8. Roadmap-generation contract

Input is an explicitly confirmed goal: role family, internship/full-time, target date, available hours, geography, preferred channel or “help me choose,” and optional compensation aim. For campus routes, ask institution, degree/branch, graduation cohort, academic eligibility facts and known calendar constraints only when needed; permit unknown/skip. Imported profile facts are presented for confirmation. Do not silently infer eligibility from a resume.

The planner then:

1. Resolves a supported rubric, or states that the requested role is not supported.
2. Projects criterion-specific student evidence and its limits.
3. Identifies candidate hiring paths, filters only on known eligibility and labels unknown eligibility as “check,” not ineligible.
4. Prioritizes time-sensitive application/test tasks and the smallest preparation gap that can realistically be addressed next.
5. Builds sequenced milestones with estimated effort, dependency, proof, linked feature and target date. Estimates start as expert estimates and are calibrated from actual completion time.
6. Attaches only qualified, channel-matched market claims; unavailable sections remain unavailable.
7. Saves input/rubric/evidence/source versions so a later refresh does not rewrite why an old plan was made.
8. Validates that no unsupported salary, offer probability, stale deadline or unqualified trend appears.

Output separates **eligibility**, **preparation fit**, **opportunity evidence** and **pay comparability**. It can offer a less rushed date or adjacent role, but should not declare a student's aspiration impossible from sparse market data. Review and update happen through an explicit preview; completed tasks persist across revisions.

## 9. Measurement: test value, not just engagement

Run a small, consented 20–30-student directional pilot before committing to the market pipeline. Recruit students across degree year and intended channel, not only enthusiastic advanced users. Use random allocation where practical, or pre-match and report imbalances:

| Arm | What students receive |
| --- | --- |
| Comparator | Short human-reviewed role checklist with target date and links to existing tools |
| Roadmap | Same underlying rubric plus evidence-specific prioritization, milestones, explanations and return flow |

Both arms must have equal access to current tools; otherwise we measure tool access rather than roadmap value. Baseline records cover role/goal, prior evidence and channel. At 1–2 weeks assess whether students understand their next step and whether reviewers judge it appropriate; at 4 weeks measure submitted, independently assessed work and actual applications; at 8+ weeks follow up on assessment invitations, interviews and offers where feasible. Completion clicks and “evidence-bearing milestones” are process metrics, not proof of improved career outcomes. Include qualitative interviews about confusion, missed deadlines and perceived fit.

This sample cannot establish a hiring-outcome effect. A larger comparison follows only if the small pilot shows meaningful use, defensible recommendation quality and no obvious harm. Pre-register the decision rubric: what counts as a useful action, reviewer agreement, unacceptable error, student dropout and incremental value versus checklist. Set numeric thresholds with the product/career team before observing results, rather than choosing attractive gates afterwards.

## 10. Delivery gates and stop/go decisions

| Gate | Work | Continue if | If not |
| --- | --- | --- | --- |
| **0: 1–2 week pre-mortem** | Inspect real student routes, one campus's available data, primary programme sources, a hand-labelled JD set, source rights/privacy, and reviewer time | We can define a real target segment, a staffed reviewer, a safe data scope and pilot success criteria | Keep a reviewed checklist/first-party preparation product; do not start the market pipeline |
| **1: Product-value slice** | Fix role fallback, reviewed rubrics for current three roles, evidence projection, next action and tool return flow; compare with checklist | Roadmap provides useful incremental decisions without an unacceptable evidence/eligibility error rate | Simplify the product; do not solve weak value with more data |
| **2: Channel-data pilot** | Curate relevant programmes and, if authorized, one campus calendar; audit off-campus sample against actual student goals | Records are fresh, relevant, maintainable and change roadmap decisions or prevent missed opportunities | Keep dated requirement notes and explicit “opportunities unavailable” state |
| **3: Recurring data investment** | Automate qualified sources, stable-panel QA, claim publishing and internal views | Incremental value justifies collection/review cost and segment coverage is adequate for intended claims | Stop at manual/high-value records; no trend claims |
| **4: Expansion** | More roles/campuses and measured follow-up | Quality and ownership survive broader coverage | Limit availability by cohort/channel rather than generalize beyond evidence |

The Stage 0 coverage test must use a pre-agreed denominator: for the *students and paths we intend to serve*, how many relevant, current opportunities/requirements can each channel actually represent? A floor like “50 JDs from 10 employers” is only meaningful if those JDs fit the intended segment. Record both precision and missing channels. Review cost is part of the gate: time to verify a programme change, approve a rubric, label a JD, review a claim and adjudicate plan samples. If no person owns that recurring work, the relevant feature does not launch.

## 11. Privacy, source rights and university boundaries

These are release gates, not deferred polish. Define purpose and retention for goals, academic eligibility, resumes, repository/activity evidence, interviews, outcomes and telemetry. Provide data minimization, access logs, deletion/correction routes and a record of consent/notice. Separate consent for optional university matching or outcome contribution. A university partner may supply calendars and aggregate outcomes without access to private student plans. Individual sharing requires a specific student action, named recipient/purpose, limited fields, revocation path and audit trail; do not make it the default.

Have counsel review source access, storage, use in models and redisplay before scraping, licensing or vendor procurement. Internal-only scraping does not eliminate access/contract issues. The [official DPDP Rules notification](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf) sets phased commencement, so legal review should check which obligations are in force at release and which upcoming obligations design must anticipate. This document is a product gate, not legal advice.

## 12. Technical shape and ownership

Keep plan generation separate from collection jobs. The planner reads immutable, approved rubric and claim versions; a failed collector cannot block a student from generating a first-party preparation plan. Store raw source captures only where permitted, normalized records, quality flags, review decisions, published claims and plan provenance distinctly. Time-bound programme facts expire. Do not overwrite historical pay/deadline records; issue a new edition/version. Use role-based permissions for reviewers and admins, with partner-specific tenancy only if the university pilot warrants it. No schema migration or university account type should be built before the partner scope and access policy are agreed.

Named owners needed before launch: product/experiment lead, career rubric reviewer, programme/campus fact reviewer, data QA owner, engineering owner and privacy/source-rights approver. One person may hold multiple roles, but review hours and backup coverage must be explicit. Review cadence is claim-specific: active deadlines may need daily checks, rubrics periodic review, and comparable posting windows a slower publish cycle. Automate detection and expiry; keep final high-impact approvals human accountable.

## 13. First work package for this repository

The first implementation package should be small enough to test:

1. Remove the silent role fallback and expose supported/unsupported roles clearly.
2. Version and review the three existing role rubrics with criterion-specific proof.
3. Build a projection from current readiness/activity records into those criteria, with the four evidence states.
4. Add a confirmed goal, one prioritized next action, effort marked as estimate, and links into the existing Career features.
5. Preserve completed work and show an explicit revision preview when evidence changes.
6. Instrument the checklist-vs-roadmap pilot and plan-quality review, without publishing market percentages or salaries.
7. In parallel, perform the one-campus/programme/source coverage and privacy audit; do not make that pipeline a dependency of package 1.

Only after Gate 1 should the team choose the exact programme/campus schema and ingestion stack. Only after Gate 2 should it decide whether two-week rescraping and market snapshots are worth operating. A fortnightly refresh can work for *stable description analysis*, but it is too slow by itself for imminent application deadlines; those require source-specific checks and automatic expiry. The desired end state is a trustworthy, adaptive decision aid. It is acceptable for some students to see a strong preparation roadmap with no market trend at all.

## 14. Open decisions to resolve with real evidence

- Which university, if any, will provide an authorized pilot calendar and what fields can it actually share?
- Which student cohort/channel is the first release for: campus placements, national drives, off-campus internships, or a narrow combination?
- Who is accountable for rubric and programme review each week, and how many hours are available?
- What numeric quality thresholds will the team pre-register for the value pilot and the channel-data pilot?
- Which optional student data and sharing purposes are acceptable after privacy review?

These are design inputs, not reasons to postpone the first-party evidence slice. The default is to ship a bounded, honest preparation roadmap while learning whether broader data genuinely helps.
