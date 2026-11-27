# Career Roadmap: evidence and data quality plan

**Date:** 24 September 2026  
**Status:** Supporting evidence methodology. [The final specification](CAREER_ROADMAP_FINAL_SPEC.md) is the canonical starting point.  
**Working assumption:** The initial audience is Indian CSE students seeking internships and their first full-time role. Role, city, employment type and experience level must remain explicit filters.

## Decision

Build several internal data views and a **published claims layer**. Collecting many jobs is useful only when we can tell which facts are fit to guide a student. The Roadmap must read approved, versioned market findings and candidate evidence; it must not infer its advice directly from a dashboard chart or an unreviewed posting.

The data programme has four different jobs:

1. Observe postings and measure what our sources cover.
2. Extract reliable requirements and compare like-for-like market segments over time.
3. Assemble credible compensation and fresher-outcome evidence, with sources kept separate.
4. Check whether the roadmaps produced from that evidence are relevant, explainable and useful to students.

The result may be a strong roadmap even when a particular market number is unavailable. A hidden or weak number is preferable to a confident but misleading one.

## What the sources can actually support

| Source family | Strongest use | Main limitation for this product |
| --- | --- | --- |
| Employer ATS feeds: [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api), [Lever](https://github.com/lever/postings-api), [Greenhouse](https://docs.greenhouse.io/job-board.html) | Detailed current descriptions, role requirements, locations and some structured employment/pay fields | Our selected employers are only a sample; pay and experience fields are often missing or inconsistent |
| Aggregated listing API such as [Adzuna](https://developer.adzuna.com/docs/search) | Wider search coverage, posting counts and some pay fields | Its documented search response contains only a description snippet; `salary_is_predicted` must be kept separate from employer-disclosed pay |
| [ESCO](https://esco.ec.europa.eu/en/use-esco) and [India NCO](https://labour.gov.in/sites/default/files/National%20Classification%20of%20Occupations%20_Vol%20I-%202015.pdf) | Stable names and mappings for occupations and skills | Taxonomies do not measure today's openings or student competence; local tech terms need curated aliases |
| [PLFS](https://mospi.gov.in/) and [NIRF](https://login.nirfindia.org/Content/DataDefinitions/User_Manual_IR_23.pdf) | Broad labour context and institution/program placement outcomes | They do not yield a current salary or hiring chance for a specific fresher CSE role in a city; NIRF's median is for the placed graduates in its reported cohort |
| College, employer and graduate outcome partnerships | Fresher offers, internships, pay basis and eventual outcomes in a defined population | Coverage, response bias and data definitions vary; they require a separate quality assessment |
| Existing product evidence | Student activity and assessed artifacts | LeetCode, GitHub, resume and interview measures each observe only part of readiness |

The [ILO's methodological review](https://www.ilo.org/publications/methodological-issues-related-use-online-labour-market-data) identifies non-representativeness and fluctuations as core issues in online labour-market data. An [ILO study using Indian vacancy data](https://www.ilo.org/publications/who-creates-jobs-broad-skillsets-crucial-role-firms) also finds substantial variation in required skill combinations among firms within the same occupation. Therefore role requirements should be described as a distribution, with a reviewed core rubric, rather than a single universal checklist.

### A live field-conflict example

On 24 September 2026, a published [Software Engineer Intern listing](https://jobs.lever.co/weekdayworks/a86efff4-1c2e-43fc-8ecb-dc8f873db2f1) had an [API record](https://api.lever.co/v0/postings/weekdayworks/a86efff4-1c2e-43fc-8ecb-dc8f873db2f1?mode=json) with a title containing “Intern,” a structured commitment of “Full-time,” an INR 300,000–600,000 **annual** salary range, and text specifying a ₹30,000–₹50,000 **monthly stipend**. These cannot be silently combined into one internship pay observation. The extractor must retain both values, flag the employment/pay conflict, and exclude it from a comparative salary dataset until it is resolved. The stipend text appeared in a different API field from the main plain description, so parsing only one description field would miss it.

A separate 24 September spot-check of one [Greenhouse employer board](https://boards-api.greenhouse.io/v1/boards/razorpaysoftwareprivatelimited/jobs?content=true) returned 24 postings, 18 with India-like locations. Six titles matched a crude “associate/junior” regex, but all six were non-engineering roles. This is a **single-board technical spot-check**, not a market estimate. It illustrates why title keywords alone cannot establish CSE role or seniority coverage.

## The four internal dashboards

| Dashboard | Questions answered | Primary checks and decisions |
| --- | --- | --- |
| **1. Source health and coverage** | Which feeds ran? What role/city/type segments do they actually contain? | Successful pulls by source/day, source-panel changes, duplicate rate, missing descriptions/experience/salary, short-lived postings, employer concentration, and segments with no usable data |
| **2. Role and skill market** | What is repeatedly requested? Which tracked role segments changed? | Daily active-posting inventory, newly detected postings, required/preferred skill frequency, seniority mix, stable-panel trends, role overlap, taxonomy and classifier quality |
| **3. Compensation and fresher outcomes** | Which pay statements are comparable? What do verified campus/graduate outcomes say? | Employer-disclosed salary versus predicted estimates versus stipend versus campus outcome, pay basis/currency/period, sample and employer counts, disclosure rate, outliers and source bias |
| **4. Roadmap quality and outcomes** | Did a market finding turn into a relevant task? Did the student produce useful proof? | Claim-to-source trace, evidence-state errors, reviewer disagreements, first-action starts, artifact quality, milestone completion, student comprehension and update stability |

The dashboards are internal tools. A role-rubric and taxonomy review workspace sits alongside them so reviewers can correct skill aliases, role classification and accepted proof. Only facts that pass the published-claim checks flow to the student-facing Roadmap.

## Data grains and lineage

Keep these units distinct:

- **Posting observation:** one source posting seen at a specific pull time, with raw fields and source status.
- **Canonical posting:** a deduplicated job linked to all its observations and possible duplicate source IDs.
- **Role/skill/pay annotations:** extracted values with source spans, method/version, confidence and review state.
- **Market segment:** role family × location × employment type × experience level × comparison period × fixed source panel.
- **Published market claim:** a specific statement and value, its denominator, period, source-panel version, quality decision and reviewer/algorithm version.
- **Student evidence item:** a dated activity, assessment or artifact with the criterion it actually supports.
- **Roadmap run:** goal, candidate-evidence version, rubric version, market-claim/snapshot IDs, scheduling assumptions and result.

This lineage lets a reviewer answer “Why did this student see this task and this 15% figure?” without reconstructing a model's prose.

## Collection and coverage methodology

Observe the selected job feeds **daily initially** and publish a reviewed snapshot every 14 days. The pull interval can change after measuring posting lifetimes and source limits. Store first seen, last seen, source-published/updated time where supplied, and consecutive successful/missing observations. A posting absent from a failed pull is not a closure. A republished job should not automatically count as a new opening.

Maintain two panels:

- **Stable comparison panel:** employers/sources with complete observations in both periods; used for change percentages and trends. New boards enter only after a full baseline period.
- **Broad coverage panel:** all usable sources; used to explore requirements and identify under-covered role/city/type segments. Its changing size is shown and it does not drive a simple “market up” percentage.

Sample employers across Indian product firms, IT services, multinational engineering teams and smaller companies, as well as locations and remote roles. Track which segments each source misses. Consider an aggregator or a partner dataset when a role's entry-level coverage remains thin. No panel of chosen online employers can be assumed to represent all Indian hiring; validate the questions the sample can answer instead of claiming a national vacancy total.

The first coverage study should report a matrix for at least the current three role families, selected cities, internship/full-time and 0–2 years of experience. Extend the taxonomy to other CSE families, then publish market-backed findings for each new segment only after its own evaluation.

## Exact rule for “backend up 15%”

Choose one metric and label it. The recommended headline metric is the **14-day mean of daily active, deduplicated postings** in the stable source panel. The secondary metric, **newly detected postings during the period**, is displayed separately and is not interchangeable with the active inventory. Neither metric counts hires or applications.

For each comparable 14-day window:

```text
daily_active_count = unique eligible canonical postings observed published that day
period_value = mean(daily_active_count over complete observed days)
latest_change_percent = 100 × (current_period_value − previous_period_value)
                        / previous_period_value
```

The card always displays both period values, absolute difference, dates, role/city/type filter, employer/board count, and “tracked sources” wording. A two-window movement is **latest change**. Calling it a **trend** requires at least four comparable fortnightly periods and review of the shape, not just the first and last point.

Suppress the percentage if the earlier value is zero, the source panel or role mapping changed without a comparable backfill, daily source completion is below the pilot's quality gate, deduplication changed materially, or one employer drives an unstable share of the difference. The pilot should examine minimum volume, employer count, run completeness and volatility before fixing publish thresholds. Candidate starting floors for testing are 50 average active postings and 10 employers per period, at least 95% eligible source-day completeness, and a disclosed concentration check. Passing those floors alone is not statistical proof of a market-wide change.

If the conditions fail, show “tracked coverage changed,” “insufficient comparable data,” or the dated count without a percentage. For a skill change, say **percentage points** and report the number of usable descriptions and employers in each period. Reprocess both windows with the same taxonomy version if classification rules change.

## Skill and role requirement checks

First classify a posting's role family, seniority, internship/full-time, location and whether the posting belongs to the target student segment. Then extract only explicit requirements and distinguish **required**, **preferred**, and **responsibilities**. Link each mapped skill to the source sentence or structured field. A language model or deep agent may propose labels and highlight disagreements; deterministic rules enforce units and schema, and human reviewers assess a stratified sample. Ambiguous cases remain unknown.

The role dashboard reports both posting-weighted frequency and the number/share of distinct employers requesting a skill; one prolific employer should not silently define the whole rubric. Keep core capabilities that are stable across the profession even if a tool name rises for one fortnight. Market recurrence can adjust priority among reviewed tasks, but it cannot by itself declare a student competent or redesign the whole learning path.

Before showing a student-facing skill percentage, the **provisional** floor is 50 unique usable descriptions from 10 employers for that exact segment, plus a held-out human review showing at least 90% precision for required-skill labels. Report recall and errors by source and role. The floor and metric must be recalibrated from the pilot; a large sample with systematic source bias still fails the claim check.

## Salary and fresher-outcome checks

Keep five channels separate: employer-disclosed full-time pay, employer-disclosed internship stipend, vendor-predicted pay, graduate self-report, and institution/college placement outcomes. Store salary minimum/maximum, currency, monthly/annual period, base/fixed/CTC/gross/take-home basis where known, location, experience requirement and source. Exclude contradictory or unparseable observations from comparison; do not convert a take-home goal into CTC without explicit assumptions.

For a descriptive posted-pay distribution, a **provisional** student-facing floor is 30 comparable employer-disclosed observations from 10 employers in the same role, geography, employment type and basis, with disclosure rate visible. Even that is a sample of employers who reveal pay, not the salary a particular student will receive. If the segment is thin, broaden geography or experience only with an explicit label; otherwise say that the pay comparison is unavailable.

NIRF and college placement data can inform a separate “graduates from this institution/program” context where the reporting year and cohort are known. They must not be presented as salary for “fresher AI engineer in Bengaluru.” Partnered campus and graduate outcome data would be a higher-value addition for that question, but needs cohort definitions, coverage and response-bias analysis.

## Student evidence checks

The planner should consume underlying evidence rather than treating the existing overall readiness score as a role-qualification score:

| Signal | Can support | Cannot establish by itself |
| --- | --- | --- |
| Verified LeetCode activity / submitted DSA attempts | Practice consistency and assessed problem-solving on the observed tasks | Backend, ML, deployment or production engineering skill |
| GitHub review and a checked mission artifact | Particular demonstrated project capabilities when files, code and explanations support them | Ownership or mastery from a repository count or profile score alone |
| Resume review | Document clarity, truthfulness checks and job-description alignment | Technical competence or eligibility for an offer |
| Interview report | Performance in the completed question set and communication under that assessment | General hiring probability |
| Student-entered projects/courses | Directional self-report and a route to request proof | Demonstrated skill without assessment |

Use **demonstrated, indicated, self-reported, not assessed** with a source, date and criterion-specific reason. “Not assessed” is not “lacks skill.” A high-stakes change to demonstrated status should have an observable artifact or assessed result, not a keyword match.

## The claim contract used by the Roadmap

| Student-facing claim | Required input | When it must abstain or soften |
| --- | --- | --- |
| “This skill is common in target postings” | Reviewed role mapping, usable description denominator, employer count, source spans, dated segment | Thin or concentrated sample; weak required/preferred extraction; outdated data |
| “Tracked backend postings rose 15%” | Daily comparable active inventory, fixed panel, complete periods, deduplication, both counts | Panel drift, zero baseline, failed pulls, taxonomy change, unstable employer contribution |
| “This salary target is within the observed range” | Comparable disclosed pay observations, basis/type/location/experience match, sample and disclosure rate | Estimated and disclosed pay mixed; stipend versus CTC; conflicting source fields; insufficient data |
| “You demonstrate API testing” | Checked artifact or assessment mapped to API testing | Skill merely mentioned in a resume, profile or repository README |
| “This preparation path fits” | Reviewed tasks, prerequisite order, effort range, date and sustainable weekly hours | Missing schedule inputs or uncertainty too high; show scenarios instead of certainty |

Each generated sentence referring to a market number or evidence state must point to a stored claim/evidence ID. An AI explanation can phrase approved facts, but it cannot invent a figure or silently upgrade a weak signal. Before release, audit generated claims against their stored records.

## Validation programme and release gates

1. **Pre-register the decisions and labels.** Choose the first role/city/type grid, define active versus newly detected postings, salary bases, role and seniority labels, and the claim contract. Reviewers agree on examples before model tuning.
2. **Run a coverage study.** Observe candidate sources daily, compare ATS-only coverage with an aggregator trial where available, and report the usable-posting and employer matrix. Include failed and empty segments. A large total row count is not a success criterion.
3. **Build a labelled gold set.** Sample several hundred postings stratified by source, role, seniority and location, including ambiguous titles and pay conflicts. Two reviewers label a subset independently, reconcile disagreements and retain the original labels. Evaluate role/type/experience classification, required-skill extraction, salary parsing, deduplication and source-field conflicts separately.
4. **Evaluate student evidence.** Audit at least 40 varied student scenarios with raw artifacts and missing-data cases. Review whether each demonstrated criterion is actually supported, and whether the next task addresses a real gap. Hold out cases during iteration.
5. **Publish only qualified segments.** The claim layer records `approved`, `limited`, or `unavailable` for each metric/segment, plus reason, sample, source panel and version. Dashboard users can inspect failures; the student sees appropriately qualified copy.
6. **Run a prospective student pilot.** Ask students and career reviewers to explain the plan, start the first task, judge its relevance, and identify unsupported advice. Measure artifact quality and completion over weeks. Later placement outcomes are useful but slow and affected by many factors beyond the roadmap.

Release gates should include: no known unsupported numerical market claims; no unresolved salary-unit conflicts entering pay distributions; no unsupported “demonstrated” evidence labels in the reviewed release set; no incompatible periods producing a trend percentage; and reviewer acceptance of next actions in a held-out sample. Report the denominators and uncertainty for every quality metric. A segment that fails its gate remains rubric-led with explicit market limits.

## Role of deeper AI analysis

A deeper agent can help extract requirements, inspect source conflicts, identify uncertain role mappings and draft explanations from approved facts. Independent passes can surface disagreements for human review. This improves throughput; it does not create ground truth. The strongest use of AI here is to **find what needs checking** and connect evidence to a requirement with traceable source spans. Final market claims and “demonstrated” student states still pass the evidence contract above.

## What changes in the existing plans

The [execution plan](CAREER_ROADMAP_V2_EXECUTION_PLAN.md) now distinguishes daily observation from fortnightly publication and sends only qualified snapshots to the planner. The [student experience](CAREER_ROADMAP_V2_STUDENT_EXPERIENCE.md) defines its +15% example as a change in the 14-day mean of daily active tracked postings. The UI can show useful role and skill movement, while suppressing a percentage or salary comparison whenever its underlying data cannot support it.
