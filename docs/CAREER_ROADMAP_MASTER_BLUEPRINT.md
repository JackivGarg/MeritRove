# Career Roadmap: master build blueprint

**Prepared:** 27 September 2026  
**Audience:** Product, engineering, career-domain reviewers, data operations and university partners  
**Status:** Proposed architecture and delivery plan; this document does not claim that the described dashboards, feeds or outcome data already exist.  
**Decision:** Build Career → Roadmap as a continuously updated *student decision system*, supported by a reviewed internal career-intelligence platform. The first reliable roadmap must work even when external market data is missing.

## Executive Summary

**What we will build.** A student chooses a target such as “backend internship by June,” confirms their profile and available time, and receives a prioritized plan tied to actual proof of skill and relevant hiring routes. It identifies the next action, why that action matters, the evidence needed to complete it, application/test deadlines where verified, and what remains unknown. Progress in the project's DSA, LeetCode, GitHub, missions, resume and interview features feeds back into plan revisions.

**What powers it.** We need eight internal workspaces, not eight decorative charts: role/rubric review, student-evidence quality, hiring programmes and campus drives, online job-market observations, compensation/outcomes, data-source health, roadmap quality, and product impact. Each view has an owner and a decision it supports. The planner reads only approved records/claims; it never invents a trend because a dashboard chart looks persuasive.

**Where data comes from.** First-party student evidence and human-reviewed role rubrics are the foundation. Official employer programme pages and authorized college placement notices capture fresher routes that job boards miss. Public employer ATS endpoints provide a separate *posted-jobs* sample. Institution outcomes, public reports and licensed providers are optional enrichments, each with a narrower claim scope. There is no single source of truth for “all Indian CSE fresher jobs.”

**How we proceed.** Build a bounded three-role vertical slice, audit the data channels against real student goals, and test the roadmap against a simple reviewed checklist. Then implement programme/campus data and automated posting collection only where coverage and decision value are demonstrated. Accurate can take time; it cannot mean keeping unverifiable information indefinitely.

---

## 1. The job the roadmap must do

The roadmap should help a student answer five concrete questions:

1. Which role and hiring route am I targeting, and what assumptions did I make?
2. Which requirements are already demonstrated, which are only suggested, and which have not been assessed?
3. What is the most valuable action I can finish next, given my target date and weekly hours?
4. Are there real programmes, campus drives or postings relevant to me, with eligibility and deadlines that I need to check?
5. What changed after I completed work, and should my plan change?

It is not a guarantee of placement, an AI-generated course list, a universal readiness percentage, or a national labour-market forecast. It can be useful without a salary number or an online-jobs trend.

### Success standard

A generated plan is good if a career reviewer and the student can both explain its top three actions, verify why they were chosen, see the evidence that would complete them, and identify material unknowns. Later success includes more assessed proof, appropriate applications, assessments/interviews and eventually offers; we will not treat clicks or milestone completions as hiring outcomes.

## 2. What the current project gives us

The repository already has a Career planner (`backend/career/planner_service.py`, `planner_graph.py`, `planner_routes.py`), plan/progress persistence, and three role templates: junior backend, junior data analyst and entry applied AI/ML. It also has readiness aggregation, DSA activity, verified LeetCode/GitHub reviews, missions with submission/review, resume review and interview capabilities. These are valuable *evidence-producing systems*.

The current planner is not yet a market-informed system: it returns `market: not_connected`; its evidence checks are largely text/token matches; and its role resolver can select Backend Developer as a fallback when a request is not genuinely supported. The planner imports degree and graduation year but not a verified campus placement identity or calendar. The existing `career_plans` and milestone tables are candidate-owned; there is no structured institution/placement-cell dataset or role. Therefore the project impact is a planner upgrade plus a new back-office data capability, not a replacement of the whole Career tab.

| Reuse now | Upgrade | New capability |
| --- | --- | --- |
| Saved plans, timeline, milestone progress | Versioned plan inputs and explanations | Approved claim and source registry |
| DSA/LeetCode/GitHub/resume/interview/missions | Criterion-specific evidence mapping and return flow | Programme/campus operations |
| Profile degree, grad year and university text | Student confirmation and optional eligibility questions | Verified campus association, only if partner data exists |
| Three role templates | Reviewed rubrics, explicit unsupported-role handling | Controlled role/taxonomy catalogue |

The prior roadmap documents are background. This file is the proposed master blueprint for what to build next.

## 3. The student experience after generation

### Before generation

The student enters or confirms: target role(s); internship/full-time; target month; preferred city/remote constraints; weekly time; hiring route preference (campus, national assessment/drive, off-campus, or unsure); and optional pay goal. The form shows imported facts and asks for confirmation rather than silently treating a profile field as verified. Campus-specific questions—branch, graduation cohort, academic cutoffs/backlogs and placement season—appear only when relevant and may be skipped. Sensitive academic details should not be demanded to obtain a general preparation plan.

### Result screen, top to bottom

1. **Your target and current path.** “Backend internship, off-campus + campus, target June.” An unsupported role is called out, with reviewed nearby alternatives; it never silently becomes backend.
2. **Your next action.** One concrete task, why it precedes alternatives, estimated hours (initially an expert estimate), proof required and a button to the relevant project feature.
3. **Evidence map.** Role criteria labelled `demonstrated`, `indicated`, `self-reported` or `not assessed`, with source and age. Aggregate readiness/LeetCode scores are visible only as context, not proof of unrelated skills.
4. **Hiring routes.** Relevant verified programme/drive/posting cards, each labelled by channel, eligibility status (`eligible`, `not eligible`, `needs confirmation`), source, last check and dates. A closed or stale record cannot be presented as open.
5. **Timeline and alternatives.** Week-level sequence aligned with semester/exam/application deadlines. If capacity is insufficient, show the trade-off: move the date, reduce scope, or choose a nearby route, not “you have a 12% chance.”
6. **Market and pay context.** Only qualified, segment-matched findings. “Unavailable” is an acceptable answer.

### Example, entirely illustrative

> **Goal:** Junior backend role, campus and national-drive routes, four months, eight hours/week.  
> **Known evidence:** Verified DSA activity indicates practice consistency; an API project is self-reported; testing has not been assessed.  
> **Next action:** Submit one tested API feature through a Career mission, with README, tests and a short design explanation.  
> **Why now:** This closes a key rubric gap and creates project evidence for resume/interview work.  
> **Route:** A verified upcoming assessment requires separate aptitude/coding preparation; check the official application page for current eligibility.  
> **Unknown:** Campus calendar and pay comparability are unavailable for this student.

The example contains no actual opportunity or market claim. Real cards are rendered only from published records.

## 4. One market, several incompatible hiring mechanisms

Our data model must keep **hiring channel** and **employer segment** separate. Channel is how a student enters; segment is what kind of employer/track it is. A mass IT services company can run a national assessment and a campus drive; a product employer can use a campus drive or a direct posting.

| Channel | Primary record | Student decision | What posting counts miss |
| --- | --- | --- | --- |
| Campus drive | Authorized placement notice/calendar edition | Am I eligible? When is the pre-placement talk, test or interview? | One drive can recruit many students without public postings. |
| National/open fresher programme | Employer programme/track edition | Should I register and prepare for the prescribed stages? | Programme may be an exam flow rather than a role-level vacancy. |
| Direct off-campus posting | Individual employer job advert | Should I apply and tailor evidence? | ATS coverage is employer-selected and may undercount mass fresher routes. |
| Internship programme | Employer or campus programme edition | Timing, cohort, stipend and conversion route | Internships are inconsistently tagged in normal job feeds. |

Employer segment begins with IT services/mass recruiter, GCC, product company, startup and unknown. Add role family, subrole, seniority, work type, location, degree/branch, graduation cohort and pay basis as distinct fields. Do not mix these axes to produce one “market strength” number.

Why this matters in real sources: [TCS's All India NQT page](https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring) describes registration, eligibility, test sections and separate compensation tracks; [Wipro's early-careers page](https://careers.wipro.com/content/Early-Careers/) lists distinct Elite, Turbo, STAR and WILP routes. These are *programme records*, not ordinary JD rows. The pages prove the need for the model, not that every programme is open to every student today.

## 5. Data source portfolio: what each can and cannot answer

| Source | Obtain it | Strongest use | Critical limitation | Initial priority |
| --- | --- | --- | --- | --- |
| Existing first-party profile, activity and assessed submissions | Internal APIs/database | Student state and demonstrated proof | Self-reports and scores require evidence labels | Foundation |
| Reviewed role rubrics and labelled example JDs | Career-domain reviewers; maintain versions | Requirements and task design | Expert judgment; not a live market statistic | Foundation |
| Employer programme/careers pages | Manual review first; permitted monitoring later | Eligibility, assessment, dates and official tiers | Edition-specific, changes rapidly | High |
| Authorized university placement calendar/notices | Partner export/upload/API with named data owner | Campus eligibility, date and company/track | Not currently in the project; variable completeness | High if partner exists |
| Employer ATS public job boards | Per-employer Greenhouse/Lever/Ashby connectors | Posted roles, descriptions and some pay | Non-representative fresher coverage, ambiguous level | Pilot |
| Industry indices/reports | Primary publisher reports | Context and sanity checks | Different population/denominator; not role-level truth | Context only |
| Institution/NIRF outcomes | College records and [NIRF definitions](https://login.nirfindia.org/Content/DataDefinitions/User_Manual_IR_23.pdf) | Cohort outcomes | Often institution/program level, not role or track pay | Later |
| ESCO / India occupation taxonomy | [ESCO](https://esco.ec.europa.eu/en) and relevant official classification | Naming, aliases and grouping | Taxonomy is not demand evidence | Support |
| Paid aggregator/vendor | Contracted evaluation sample | Breadth if measured gaps remain | License, freshness, India-fresher precision unproven | Conditional |

[Greenhouse's Job Board API](https://docs.greenhouse.io/job-board.html) exposes public GET job-board data; [Lever's Postings API](https://github.com/lever/postings-api) documents published posting fields; [Ashby's public postings documentation](https://docs.ashbyhq.com/using-the-lightweight-job-posting-api-to-list-openings-on-your-site) describes its lightweight feed. These make a technical pilot feasible. They do **not** establish India fresher representativeness or grant a blanket right to store and reuse content. Source-rights review is a separate go/no-go. Online job data also has known coverage limitations; use the [ILO's methodological review](https://www.ilo.org/publications/methodological-issues-related-use-online-labour-market-data) to frame such data as observed online vacancies.

### A source-of-truth rule, not a source popularity contest

Use the employer's current page or an authorized placement notice for a specific programme fact. Use first-party assessment for a student's completed proof. Use a reviewed rubric for preparation criteria. Use a stable job-source panel only for *observed posting* metrics. A public industry index may contextualize the climate, but cannot independently verify a programme deadline or convert our ATS sample into national hiring.

Two independent observations are useful for broad trends, but two sources measuring different populations do not validate one another. Exact employer programme pay/date can be based on one authoritative current employer source, checked and versioned. Every claim stores `claim_type`, source, scope, observed date, reviewer, freshness rule and display wording.

## 6. How we create and maintain the data

### Step A — human-labelled reference set

Before a crawler or LLM extracts requirements, assemble a labelled set from the actual target segments: campus notices, programme pages and early-career JDs across the first three roles. Reviewers mark channel, role, seniority, location, eligibility, required/preferred skill, assessment stage, pay basis and ambiguity. Keep disagreements and adjudications. This set becomes the evaluation target for parsers, vendor samples and later model versions. The selection log records what kinds of employers/routes were deliberately included and omitted.

### Step B — source registry

Each source has owner, access method, permission/terms status, expected fields, refresh cadence, last success, acceptable use, retention, geographic and employer-segment scope, and reviewer. Board tokens or URLs are not discovered ad hoc during plan generation. A record is not publishable because it was fetched; it must pass the source policy and data-quality rules.

### Step C — channel-specific collection

- **Programmes:** Start with manually reviewed employer editions. Monitor for changes more frequently near opening/closing/test dates. Human approve changes to eligibility, deadline, selection stages or pay before student display. Auto-expire unconfirmed open status.
- **Campus:** Accept authorized structured exports or reviewed notice uploads from one pilot institution. Capture notice edition, campus, audience/cohort, branch, date/time zone, owner and change history. If no partner exists, do not infer campus availability from a public employer page.
- **Direct postings:** Poll selected official boards on a cadence based on observed posting lifetime (likely more often than a fortnight for live cards). Save source ID, first/last seen, source-published date if present, collection status, content hash, text and normalized annotations where permitted. A failed poll is not evidence that a job closed.
- **Reports/outcomes:** Ingest as dated publications or authorized aggregated exports, never as live vacancy inventory.

### Step D — normalize, deduplicate and validate

Keep raw capture or permitted excerpt plus source/version; standardized canonical record; extraction evidence spans; and reviewer decision separately. Deduplicate exact source IDs and likely cross-board reposts without erasing provenance. Normalize salary to currency, frequency, basis (CTC/base/gross/stipend), experience band and location without guessing missing components. Flag contradictory fields—for example, intern in title but full-time commitment, or annual pay field versus monthly stipend in description—for review. Use a taxonomy of aliases, but let reviewers resolve ambiguous roles.

Automated tests cover required fields, allowed values, date ordering, impossible pay, source staleness, duplicate keys, collector failure, changed source schema, and join integrity. Quality metrics are segmented by source, channel, role, city and time; overall percentages can hide a broken fresher segment. New records enter `observed → parsed → QA-passed → reviewed/approved → published → expired/retracted`; student plans read only published versions.

### Step E — immutable snapshots and claim publication

Separate exploratory observations from student-facing claims. Every published claim is a versioned small object with exact cohort and metric definition, sample counts, source panel, time window, caveat, expiration and approved copy. Roadmap generation reads a published snapshot, not a live scraper. A source outage leaves the preparation roadmap operational while stale opportunity cards or market claims are hidden.

### Is “rescrape every two weeks” feasible?

Yes for an **analytical snapshot** of stable descriptions, after source coverage is proven. No as the only refresh for an upcoming application deadline or a live vacancy. Use source-specific collection: deadline-sensitive programme/campus records reviewed near active windows; direct postings polled frequently enough to avoid showing closed jobs; aggregate market claims considered on a slower fortnightly cycle. Calibrate the cadence from observed change rates and reviewer capacity instead of fixing one interval for all data.

## 7. Eight internal dashboards/workspaces

These are internal staff tools. Each earns its existence by enabling a distinct operational decision; they may be implemented in one admin product with separate tabs, not eight independent applications. Access is role-scoped. Each dashboard displays source date, coverage, missingness and uncertainty beside headline numbers.

### 7.1 Role and rubric studio — “What should students prove?”

**Owner:** Career-domain lead. **Sources:** Reviewed role standards, gold-labelled JDs, programme assessment patterns, ESCO alias support. **Refresh:** On review/change, with periodic scheduled audit.

It lists supported role families; criterion priority and acceptable proof; differences by hiring route; mapped learning tasks; disputed or stale criteria; rubric versions; and reviewer sign-off. It lets reviewers compare a proposed change to actual labelled source examples and existing student plans before publication. Its key metric is not the number of skills in a role; it is reviewed criterion coverage for supported paths and adjudication agreement. The planner may only use approved rubric versions. Expansion beyond the three current roles requires a complete rubric and task set, not just an LLM-generated description.

### 7.2 Student evidence quality — “What do we actually know about this student?”

**Owner:** Career product + assessment reviewers. **Sources:** Existing profile, DSA/LeetCode/GitHub, missions, resume and interviews. **Refresh:** On relevant activity and nightly reconciliation.

It shows the count and age of evidence by type, origin and criterion, verification failures, self-report share, assessment coverage, contradictory evidence, and samples where labels were challenged. Individual student detail is restricted to legitimate support/review purposes; aggregated metrics are the default. A mission submission may demonstrate an assessed criterion, whereas a GitHub link without review remains self-reported or indicated. The output is criterion-level evidence records with source IDs and assessor/version, never a raw global “ready/not ready” flag.

### 7.3 Hiring pathways and deadline desk — “Which real routes are usable?”

**Owner:** Programme/campus data editor. **Sources:** Current employer programme pages, authorized placement notices and official application links. **Refresh:** More frequent in active windows; verify at publication and before deadline alerts.

It tracks programme editions, campus-specific availability, eligibility fields, open/closed/unknown status, application and assessment dates, pay track, source age, pending fact changes and records due for recheck. Filters: campus, degree/branch, cohort, channel, role, employer segment and geography. It highlights “deadline soon but last verified too old” and forbids alerts from such records. The operational action is approve/expire a record or request clarification from its owner. This dashboard is the highest-value new data workspace for Indian freshers if a real campus partner participates.

### 7.4 Online role and skills observatory — “What do tracked postings actually show?”

**Owner:** Market-data analyst. **Sources:** Fixed official ATS/employer panel and labelled extraction set. **Refresh:** Collection daily or as justified; analytical snapshots roughly fortnightly after quality review.

It shows active-posting inventory, newly observed postings, unique employers, usable descriptions, entry-level precision, required versus preferred skill frequency, role/city cuts and comparable change windows. Always show panel coverage and collector completeness. Example metric: *14-day mean daily active junior-backend postings among the same tracked Bengaluru boards*, not “all backend jobs in India.” A “+15%” may be published only with comparable source panel, taxonomy and filters, both period counts, adequate coverage, and a clear “tracked postings” label. If any basis changes, suppress the percentage. Skill-share claims need a denominator of usable descriptions and a reviewer audit of extraction precision. This view cannot infer national hiring volume.

### 7.5 Pay and outcomes lab — “What compensation can we compare?”

**Owner:** Compensation/outcomes analyst. **Sources:** Official programme tiers, disclosed postings, authorized campus outcome aggregates; reports for context. **Refresh:** On programme edition/new cohort, plus periodic QA.

Separate panels show CTC tracks, internship stipends, posted ranges and campus outcome distributions. Comparisons require compatible cohort, channel, location, degree, experience and pay basis. Missingness is a headline statistic. Show distributions/tiers, not one blended fresher median, because mass-recruiter, product and GCC paths can be materially different. Do not convert stipend to annual CTC or CTC to take-home without explicit components. If sample size or basis fails, withhold numbers from student plans. This workspace also investigates outliers and apparent salary movement due to source mix.

### 7.6 Source reliability and coverage control — “Can we trust the pipeline?”

**Owner:** Data engineering/QA. **Sources:** Collector runs, source registry, schema checks, dedup audit and gold-set evaluation. **Refresh:** Per run, with weekly review.

It shows last successful fetch, fetch failures, changed schemas, freshness lag, duplicate rate, parsed-field nulls, role/seniority precision, unique-employer breadth, segment coverage and rights/review status. A traffic-light status blocks publication when critical checks fail. Coverage is compared to the *intended student population*, not total web rows. This dashboard is built alongside any automated feed, before market charts are shown to students.

### 7.7 Roadmap decision audit — “Did the planner use evidence correctly?”

**Owner:** Planner product lead and career reviewers. **Sources:** Plan versions, input/evidence/rubric/claim provenance, reviewer samples, student feedback. **Refresh:** On generation and scheduled sampling.

It records unsupported-role routing, missing sources, invalid eligibility conclusions, stale opportunities, unrealistic schedules, task ordering disputes, unlinked actions, unsupported salary/trend wording and post-update regressions. Reviewers score sampled plans against a rubric: relevance, factual correctness, feasibility, specificity, evidence honesty and student comprehension. Critical errors quarantine a rubric/claim or roll back a planner version; they are not averaged away by a high overall quality score.

### 7.8 Product impact and experiment view — “Is a roadmap better than a checklist?”

**Owner:** Product/research lead. **Sources:** Consented experiment assignment, exposure, assessed submissions, applications and follow-up outcomes. **Refresh:** Weekly during pilots; longer-term outcomes at their natural cadence.

Compare a personalized roadmap with a simple reviewed checklist on the same role and tool access. Primary near-term outcome: independently assessed, target-relevant work completed per eligible participant within a specified follow-up window, together with blinded reviewer judgment that the next action was appropriate. Secondary: understanding, applications, assessments/interview invitations, offers where observed. Guardrails: confusion, missed deadlines, privacy incidents, harmful eligibility errors and drop-off. Segment by initial preparation and hiring channel; do not claim causal hiring impact from 20–30 students. The dashboard must show assignment balance, missing follow-up and denominators.

### Who sees which dashboard?

| Role | Access principle |
| --- | --- |
| Student | Their own roadmap/evidence and approved opportunity/market summaries only |
| Career reviewer | Approved rubrics and limited assigned student cases; audit access |
| Data operations | Source records and aggregate quality; no routine need for full student resumes |
| University placement staff | Campus calendar and approved aggregate outcomes; **no automatic access** to private goals/evidence |
| Administrator | Least-privilege operational access, logged and periodically reviewed |

## 8. The roadmap creation engine

Use deterministic decision rules for eligibility, dates, evidence states, priority ordering and calculations. Use an LLM only for constrained explanation or extraction proposals that can be checked against source text and schemas; it must not manufacture programme facts, salary numbers or hiring likelihood.

### 8.1 Inputs and their trust levels

| Input | Example | Trust treatment |
| --- | --- | --- |
| Confirmed student goal | Backend internship by July, eight hours/week | Student preference, not market fact |
| Academic/availability facts | Graduation year, branch, exams | Confirmed or unknown; eligibility not inferred from missing facts |
| Assessed evidence | Reviewed mission, scored mock interview | May demonstrate a specific criterion |
| Verified activity | Connected LeetCode/GitHub history | Indicates activity; skill conclusion depends on assessment |
| Self-report | Resume keyword, project link | `self-reported` until assessed |
| Reviewed role rubric | Criteria, proof, priority, effort | Versioned expert standard |
| Published opportunity/claim | Programme edition or market finding | Use only within its scoped audience and validity period |

### 8.2 Generation sequence

```text
confirmed goal + consented student context
  → resolve supported role and intended hiring channels
  → load immutable approved rubric edition
  → project first-party evidence to each criterion
  → retrieve only relevant approved programmes, campus notices and/or postings
  → evaluate eligibility as eligible / ineligible / unknown with cited rules
  → select constraints: deadlines, semester dates, hours, dependencies
  → score candidate actions for importance, gap, urgency and feasibility
  → schedule milestones with completion proof and deep links
  → attach qualified market/pay notes only if comparable
  → validate wording, source dates, contradictory facts and required disclosures
  → save plan + all input/source versions
```

The scoring function should be explainable, not a black box. A candidate task's priority can combine rubric importance, an unproven gap, deadline urgency, dependency unlock and expected evidence value, penalized by effort that exceeds available time. The weights start as reviewed product judgments, are versioned, and are adjusted only after offline review and pilot data. A deadline can outrank a general skill task, but only when eligibility is known or clearly marked to verify. Some learning can run in parallel; the plan should show why tasks are ordered.

### 8.3 Feasibility is multidimensional

- **Preparation feasibility:** Can the student complete the essential proof and practice before the target date at their stated capacity? Show hours needed as an estimate, not measured truth.
- **Eligibility:** Does a specific programme/drive's rule match confirmed facts? Unknown facts trigger a check task; they are not negative answers.
- **Opportunity evidence:** Are relevant, current pathways known? “We do not have enough data” differs from “few jobs exist.”
- **Compensation comparability:** Does a comparable official tier/distribution exist? A pay aspiration is a preference, not a salary guarantee.
- **Risk/uncertainty:** Which assumptions could change the route (exam dates, academic cutoffs, review of self-reported projects, market coverage)?

Never collapse these into a numerical hiring probability. The system can explain that a target date is too tight for a preparation sequence while admitting it cannot judge placement odds.

### 8.4 Generation may take time, but should remain reproducible

The heavy work happens before a student presses Generate: collection, parsing, annotation, review and claim publication. Generation should load a consistent snapshot and be deterministic for the same input versions. If a slow reasoning pass improves milestone sequencing, run it asynchronously with a visible job state and validate its output before saving. Preserve previous valid plan if generation fails. Each plan stores goal version, evidence cutoff, rubric version, opportunity/claim IDs, planner version, reviewer overrides and generation timestamp. A later data refresh offers a *change preview*; it does not silently rewrite completed milestones.

## 9. Connecting the roadmap to the rest of Career

| Existing feature | Roadmap sends | Feature returns | What changes in the plan |
| --- | --- | --- | --- |
| DSA / LeetCode | Topic, practice cadence, target assessment | Verified activity and assessed performance where available | DSA criterion may move from not assessed to indicated/demonstrated, depending on evidence |
| GitHub / projects | Rubric-aligned build and review checklist | Repository/activity plus assessed project artifact | Specific engineering criterion, never blanket skill proof |
| Career missions | Task brief, completion proof, due date | Submission and review | Milestone completion with assessor/source |
| Resume review | Target role/route and evidence bullets to validate | Feedback and revised artifact | Resume presentation gap may close; underlying skill does not automatically change |
| Mock interview | Role/route-specific questions and project claims | Assessed feedback | Communication/design-defence criterion and next practice task |
| Readiness page | Current goal and criterion gaps | Underlying signals/summary | No circular “readiness score proves roadmap” loop |

Use typed deep-link context and a return event (`plan_id`, `milestone_id`, `criterion_id`, `evidence_id`) so the product can bring a student back to the exact task. Do not let one tool mark a task complete solely because it was opened. Review and evidence rules decide completion. The Career landing page should show the active goal and “Continue next action” above the general tool directory.

## 10. Metric definitions and publication rules

Keep a short, controlled metric catalogue rather than allowing arbitrary dashboard calculations to become product text.

| Metric | Exact unit and denominator | Where usable | Guardrail |
| --- | --- | --- | --- |
| Applicable current pathway coverage | Published, in-date records matching a sampled student's channel/cohort / sampled student goals | Pilot coverage decision | Track unmatched goals and false matches; no national claim |
| Programme freshness | Hours/days since required source fact last verified, by fact type | Deadline desk | Auto-expire critical fields at policy threshold |
| Entry-level precision | Human-confirmed relevant early-career JDs / sampled classified JDs | Source QA | Separate by board/employer/role |
| Usable-description rate | Descriptions with enough extractable requirements / scoped JDs | Skills observatory | Do not report skill share on snippets as though full JDs |
| Active posting inventory | Daily count of unique active postings in fixed boards/filters | Online observatory | Failed fetch does not close a post |
| Comparable period change | Difference in 14-day mean daily active inventory / earlier mean | Qualified online claim | Same panel, taxonomy, filters and collection completeness |
| Skill frequency | JDs where skill is reviewed as required / usable JDs in the exact cohort | Qualified requirement note | Required vs preferred separated; sample count shown |
| Pay-observed share | Comparable records with disclosed, interpretable pay / all scoped records | Pay lab | Hide distribution if too sparse or basis mixed |
| Plan factual error rate | Plans with reviewer-confirmed critical factual error / reviewed plans | Roadmap audit | Zero-tolerance categories require rollback, not average score |
| Appropriate-action rate | Blinded reviewers judging top next action appropriate / reviewed participant plans | Pilot product outcome | Compare checklist arm; reviewer agreement shown |

Publication thresholds—minimum usable samples, employer breadth, acceptable precision, required collector uptime and freshness—must be set *per claim type and segment* from a coverage pilot, then frozen before producing public numbers. A broad “50 JDs from 10 employers” floor is not enough if none are campus/fresher backend routes. Store both value and numerator/denominator, sample definition, missingness, panel version and dates. If a metric fails its gate, the display says unavailable and points to the missing evidence.

## 11. Compensation and salary honesty

Salary must not be the headline of a preparation roadmap. For an individual programme, show its official track/degree/experience tier and date, not an aggregated role median. For direct postings, show only disclosed pay ranges for comparable role/location/experience/employer segment. For campus outcomes, use authorized cohort distributions where sample size and publication rights permit. Keep base, gross, CTC, stipend and take-home separate. Do not auto-convert a monthly stipend to annual CTC or imply that a “highest package” is typical.

The default salary state is `not comparable`. Another honest state is `published programme tier`, where the tier is real but not necessarily attainable by this student. If the student enters a goal such as 25 LPA, the planner can show which verified routes disclose pay in that range, what track and eligibility they require, and how sparse the evidence is. It cannot call the goal impossible or likely based on a small biased sample.

## 12. Privacy, permissions and source rights

Student goals, academic details, resumes, repository activity and interview results are personal data. Before launch, define notice/consent, purpose, optional fields, access controls, retention, correction/deletion, audit logs and incident response. University participation is **data supply by default**, not permission to inspect individual plans. Sharing a student's plan or evidence with placement staff requires a separate explicit action naming recipient, fields and purpose, with revocation and an audit trail. Aggregated outcome dashboards must be designed against re-identification in tiny cohorts.

Source collection also needs a rights review: access method, rate limits, retention, whether full text may be stored, whether derived statistics may be used, and whether details can be redisplayed. “Internal only” does not settle those questions. An alternate licensed feed should be assessed by sample quality before purchase. India's [Digital Personal Data Protection Rules, 2025 notification](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf) sets phased commencement; counsel should check the applicable position at each release. This blueprint is not legal advice.

The project currently uses candidate-owned planner tables in a Supabase migration and FastAPI server access. Any new student-facing tables in an exposed schema require explicit row-level access design and verification; internal ingestion/review data should not become anonymously accessible through the Data API. Keep service credentials server-side. The exact schema and access policies should be designed and reviewed before migration, not inferred from these entity names.

## 13. Logical architecture and data objects

```text
first-party Career activity ───────────────┐
reviewed role rubrics ─────────────────────┤
employer programmes + campus notices ──┐  │
ATS observations + reports ─────────────┤  │
                                      normalize / QA / review
                                              │
                                    approved versioned catalogue
                                              │
                             roadmap planner + validator + provenance
                                              │
                         student plan → linked tools → assessed evidence
                                              │
                           revision preview and product outcome study
```

Logical objects (not an instruction to create every table immediately): `source`, `source_run`, `source_capture`, `programme_edition`, `campus_notice`, `job_posting_observation`, `role_rubric_version`, `criterion`, `evidence_projection`, `market_claim_version`, `pay_observation`, `review_decision`, `plan_version`, `plan_action`, `plan_source_link`, `experiment_assignment` and `followup_outcome`. Every object that can affect a student plan needs ownership, status, created/observed/verified dates and version lineage. Personally identifiable student evidence is separated from shared market source data and from aggregate dashboards.

The ingestion service can be a scheduled worker; the planner remains a normal backend service; dashboards are an internal UI over reviewed tables/views. Avoid a vector database until a concrete retrieval task outperforms simple indexed structured filters plus text search. Retrieval must be constrained by exact channel, cohort, role, location and validity; semantic similarity alone can match an irrelevant senior/global job to a fresher.

## 14. Quality gates and failure behavior

| Failure | System response |
| --- | --- |
| Unsupported role | Explain unsupported state and offer reviewed alternatives; do not silently map to backend |
| No partner campus data | Give preparation plan and national/off-campus routes if verified; say campus availability unknown |
| Programme deadline unverified/stale | Hide “open”/alert state; show source link and request verification |
| Collector fails | Keep last observation with stale marker; never infer every post closed |
| JD classifier uncertain | Queue review or exclude from metrics; do not lower the standard to get a number |
| Thin salary sample or mixed pay basis | Show no pay comparison |
| Changed source panel | Reset or reconstruct comparable baseline; suppress percent movement |
| Conflicting source facts | Prefer governing primary source, log conflict, quarantine high-impact claim |
| Planner validation fails | Preserve prior plan or return first-party rubric plan without market claims |
| Reviewer capacity absent | Freeze expansion and time-sensitive publication; do not waive the gate |

Test with seeded adversarial cases: unknown role, student ineligible for a drive, missing GPA, stale deadline, contradictory salary units, intern title/full-time field, failed crawl, duplicate repost, self-reported project with no tests, overly ambitious target and a student changing goals mid-plan. Review old-plan reproducibility after sources change.

## 15. How we know it is better

Start with a small, consented student pilot. Compare the new personalized roadmap to a short, equally reviewed checklist for the same roles, dates and feature access. Randomize if operationally feasible; otherwise match cohorts and disclose selection bias. A 20–30-student pilot tests comprehension, recommendation quality, workflow friction and dangerous errors; it cannot prove offer-rate improvement. Pre-register the primary outcome, follow-up windows and stopping criteria before seeing results. At 1–2 weeks, ask whether the next action was understood and judged appropriate; at four weeks, inspect assessed work and real applications; at eight or more weeks, follow assessment invitations/interviews/offers where students consent. Record dropout and missing outcomes.

The dashboard must not make self-generated activity its only success measure. If the roadmap induces extra busywork but not better proof or better-timed applications than the checklist, simplify it. Estimate reviewer hours per rubric, programme record, JD sample and audited plan during the pilot; those hours are part of the unit economics and determine how many roles/campuses can be supported truthfully.

## 16. Build sequence, in concrete releases

### Release 0 — decision and coverage audit (one to two weeks)

Confirm the first student cohort and hiring routes. Inspect a sample of real goals; a pilot university's actual calendar/export availability; 20–30 relevant employer programmes; and a hand-labelled off-campus JD sample. Record source coverage, freshness, rights constraints and review minutes. Define product comparison and data-quality thresholds **before** building charts. Deliver a source registry draft, gold sample, first rubric review and go/no-go note. This is an audit, not a national dataset.

### Release 1 — trustworthy preparation roadmap

Fix role fallback, review the current three rubrics, map existing feature evidence to criteria, build next-action prioritization and proof requirements, connect deep links/return evidence, version plans and add reviewer audit. Do not wait for job scraping. Run the checklist comparison. Acceptance: reviewers can explain sampled plans and identify source/assumption for each top action; critical factual errors block release.

### Release 2 — verified hiring pathways

Implement programme editions, review workflow and source expiry. Add one campus pilot only with explicit partner authorization and data owner. Connect eligible/unknown routes, application and test tasks into roadmap scheduling. Build the pathway and source-health dashboards first. Acceptance: audited high-impact facts are current, alerts do not rely on stale status, and the routes materially change decisions for the pilot cohort.

### Release 3 — observed online market

Add selected employer ATS connectors, deduplication, gold-set evaluation, fixed panel and skills observatory. Publish only scoped findings that pass gates. Do not promise every student a trend. Acceptance: sufficient relevant coverage/precision for the specific role-city-level combinations served and demonstrable incremental roadmap value. Otherwise retain dated role-requirement notes from reviewed examples.

### Release 4 — pay/outcomes, more roles and universities

Add comparable programme tiers and, if authorized, placement outcomes. Expand one role/campus at a time with reviewed rubrics, owner capacity and privacy boundaries. Larger impact study measures application/assessment/interview outcomes over longer windows. Vendor feeds are considered only for proven coverage gaps with sample testing and source-rights approval.

### Release dependencies

The internal views can be developed incrementally, but they are not substitutes for their underlying reviewed data. A source-health dashboard is a dependency of automated collection; a compensation dashboard is useless before cohort/pay normalization; the product-impact view begins with Release 1 instrumentation. The full eight-workspace architecture is the destination, not eight simultaneous UI builds.

## 17. Staffing and operating cadence

The minimum named responsibilities are product decision owner; career-rubric reviewer; programme/campus fact checker; data-quality analyst; ingestion/backend engineer; frontend/product designer; and privacy/source-rights approver. Some can be combined, but the number of review hours and backup owner cannot be implicit. Weekly operations should examine expiring programme records, collector failures, student-facing claim changes, sampled plans and pilot feedback. Monthly review should assess role taxonomy changes, model/extraction accuracy, coverage by segment and whether dashboards are actually changing decisions. If review staffing falls away, freeze claims that require review and keep the first-party preparation plan available.

## 18. Decisions required from the team

1. Which exact student cohort and first hiring route will we serve? The answer determines the data denominator and the first campus/employer sample.
2. Is there a university willing to provide authorized calendar/notices and, later, aggregated outcomes? A free-text university field is not a partnership.
3. Who will own and review role rubrics and programme facts each week?
4. What error and coverage thresholds will we pre-register for each publication type after the initial audit?
5. Which student facts are optional, and when would a student explicitly share anything with a university partner?

None of these should block the immediate engineering work to make the three-role planner honest and evidence-led. They do block claims that require campus, national market or salary evidence.

## Source notes and interpretation boundaries

This plan is based on the inspected repository and current primary documentation: [TCS NQT](https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring), [Wipro Early Careers](https://careers.wipro.com/content/Early-Careers/), [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html), [Lever Postings API](https://github.com/lever/postings-api), [Ashby public postings](https://docs.ashbyhq.com/using-the-lightweight-job-posting-api-to-list-openings-on-your-site), [ESCO](https://esco.ec.europa.eu/en), [ILO online-vacancy methodology](https://www.ilo.org/publications/methodological-issues-related-use-online-labour-market-data), [NIRF definitions](https://login.nirfindia.org/Content/DataDefinitions/User_Manual_IR_23.pdf) and the [notified DPDP Rules](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf). Source examples demonstrate available *types* of data, not measured coverage or an endorsement of unrestricted reuse. All counts, comparisons and dates in illustrative UI examples must remain labelled as examples until collected and reviewed for the target segment.
