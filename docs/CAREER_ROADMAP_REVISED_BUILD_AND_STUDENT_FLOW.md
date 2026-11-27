# Career roadmap: revised build, student flow, and expected result

**Decision draft — 29 September 2026.** This describes the proposed change to the Career tab and its internal data tools. It is **not** a claim that the features below are already implemented or that the projected benefits have been measured. It supersedes the phase order and untested volume estimates in the earlier consolidated plan; implementation details and release gates still require review with the product, career-content, data, and privacy owners.

## The decision in one paragraph

Build an evidence-led, role-agnostic roadmap that repeatedly helps a student **learn something specific, apply it in a practical task, prove what they can do, and receive the next feasible week of work**. Begin with one thoroughly reviewed Junior Python/FastAPI Backend journey, then use a second role to prove the system is not hardcoded. Build real internal market-data dashboards and a controlled source-collection pilot **in parallel** with the student learning loop. The dashboards and planning system share versioned, quality-checked data; agents consume approved records, not charts or unreviewed job descriptions. Use LangGraph to coordinate short planning and assessment runs, while the application database owns durable state and deterministic services enforce rules.

## What exists today, and what changes

The current code has three explicit role templates, five largely fixed milestones per role, capacity estimates, self-reported or related-activity evidence labels, saved plans, Career missions, and an admin interface with eight dashboard sections. As recorded in [implementation status](CAREER_ROADMAP_BUILD_STATUS.md), the sections for posting trends, comparable pay, and product impact are unavailable; there is no collected market or salary feed. The [27 September database inventory](SUPABASE_DATA_INVENTORY_2026-09-27.md) found zero registered market sources and programmes in that dated snapshot. These counts are a historical baseline, not a fresh live-database measurement.

| Area | Current behavior | Target behavior |
| --- | --- | --- |
| Starting point | Profile terms and related activity suggest possible gaps. | A short diagnostic and source-linked evidence establish a provisional competency baseline. |
| Learning sequence | Fixed milestones are scheduled by available hours. | Prerequisites, demonstrated work, target date, capacity, mistakes, and feedback select the next objective. |
| Weekly work | A plan points to broad tasks and existing tools. | One accepted weekly plan contains a learning objective, approved resources, practical task, proof contract, time estimate, and fallback/extension. |
| Progress | A milestone can be marked complete. | Submission and assessment are separate from task completion; competency claims change only under a reviewed rubric. |
| Adaptation | Regeneration largely preserves the same template. | Success, revision, missed weeks, and student feedback produce a versioned next-week decision without erasing completed work. |
| Market intelligence | Market context is `not_connected`; market/pay panels have honest empty states. | A recurring, reviewed source panel populates internal demand and compensation views. Only approved, scoped findings can influence a plan. |
| Feasibility | Hours and deadline produce a broad preparation band. | Preparation feasibility is explained from the actual remaining work and weekly capacity; hiring probability is never inferred from it. Salary comparability is a separate, evidence-gated question. |
| Operations | Admin views show partial coverage and placeholders. | Source quality, curriculum coverage, task quality, assessment disputes, agent reliability, and student outcomes have actionable internal views. |

The existing planner and dashboard sections are starting assets. This is an incremental replacement of their decision logic and data, not a request to discard working Career features.

## The end-user experience

### 1. Choose a goal and constraints

The student selects a supported target role, location, employment type, hiring channel, target date, and realistic hours per week. An income goal is optional and must record its unit and basis (for example, annual CTC versus monthly stipend). The student may connect a repository or describe an existing project, but project access is optional and consent-based. The interface shows which role paths are currently supported. An unsupported role is never silently converted into Backend Engineer; it receives an honest exploration/unsupported state.

### 2. Establish a baseline

The student completes a short role-specific diagnostic: self-report, a few focused questions, a micro-practical task, and an explanation of one decision. Existing platform activity can be included with its actual provenance. A self-report, course completion, GitHub snapshot, or completed mission is **not** automatically demonstrated mastery. If the diagnostic is skipped or incomplete, the student can see a clearly provisional orientation and a small next diagnostic action; the product must not present a verified personalized roadmap it cannot support.

The diagnostic may place a student directly at an advanced level when the evidence warrants it. It does not force every student through `introduced → practiced → applied` first.

### 3. Show the roadmap and its feasibility

The student sees a long-term route with ordered phases and an immediately actionable **current week**. Each phase explains the competency being built, its prerequisites, the evidence needed, and why it matters for the chosen role. Preparation feasibility compares estimated work with the student's available time and target date, with a buffer and uncertainty note. If the goal does not fit, the student can adjust the date, hours, scope, or role target and preview the consequences. This is planning feasibility, not an offer prediction.

### 4. Give a concrete weekly learning-and-application contract

Each week contains a small number of tasks that fit the declared hours. The primary task has:

- one named learning objective and the reason it comes next;
- an approved resource or resource sequence selected by registry ID;
- a practical task selected from a reviewed template and tailored to the student's verified project context where possible;
- expected artifact, acceptance checks, rubric, estimated effort, and due date;
- a smaller fallback if time or difficulty becomes a problem, and an extension if the student finishes early.

When no accessible project exists, the task uses an approved starter repository or realistic scenario. The interface says so; it never pretends to have inspected the student's code. Resource opens and checkbox clicks can indicate activity but do not prove learning.

### 5. Submit work and receive trustworthy feedback

The student submits an artifact suitable for the task: for example, a commit and tests, a reproducible SQL analysis, a small report, or a structured interview response. The backend checks the artifact against the task contract. Code is inspected or executed only in an isolated environment with resource limits, secret scanning, and no arbitrary command execution in the application API process. Student text and repository contents are untrusted data, including any instructions embedded in a README.

Assessment combines checks that can be verified mechanically, a criterion-specific rubric, limited semantic review where needed, and a short follow-up question about the student's own work. The follow-up checks understanding; it cannot establish authorship with certainty, and allowed AI assistance should be stated in the task policy. Ambiguous or disputed results go to a human reviewer. Passing a task means its task contract passed; it does not automatically demonstrate every competency named by that task.

### 6. Adapt the next week

The student receives feedback explaining what passed, what remains uncertain, and what to do next. A demonstrated skill can unlock its dependent objective. A partial result receives a focused revision or smaller prerequisite task. If the student reports “too hard,” “irrelevant,” or “I cannot access this resource,” the next plan uses that signal. Repeated failure or abandonment changes the support strategy and may invite a mentor review; it must not create an endless loop of equivalent tasks. Completed work stays completed when a new plan is accepted.

The long-term roadmap changes only when the goal, verified evidence, constraints, or approved curriculum materially change. A new weekly plan is **not** automatically a new major roadmap version.

### 7. Add market context only where it is supportable

When an approved market claim matches the student's role, geography, experience band, employment type, hiring channel, and time period, the plan may explain that a competency recurs in the **tracked source panel**. This can break ties between feasible next objectives or explain why a reviewed competency matters. It cannot override prerequisites, claim to represent all hiring, or say that learning a skill ensures an offer.

Salary context is even narrower: show employer-disclosed observations only when pay basis, currency, period, geography, experience, and employment type are comparable, with sample size and disclosure rate. Keep CTC, gross pay, take-home, and internship stipends separate. If the data is thin or incompatible, show **“salary comparison unavailable”** and say why. A student's stated salary goal never becomes a hiring-probability score.

### Illustrative first-week view

This is a **design example, not current product output or a measured market claim**:

> **Goal:** Junior Python Backend Engineer; six hours available this week.  
> **Baseline:** Python functions practiced; API input validation introduced; testing not assessed.  
> **This week's objective:** Validate inputs and handle one failure path before adding database work.  
> **Why now:** The diagnostic found an API validation gap, and reliable endpoints are a prerequisite for the next project step.  
> **Learn:** Two reviewed resources from the approved registry, about one hour total.  
> **Apply:** Add input validation to a starter FastAPI endpoint; write one success and two failure tests; explain a status-code choice.  
> **Proof:** Submit the commit, passing test output, and a short answer about a failure case.  
> **Estimated effort:** Five hours, leaving a one-hour buffer.  
> **If blocked:** Implement one validation rule and one failure test, then request help.  
> **If completed:** Move to test design or database modelling according to the assessment.  
> **Market context:** Unavailable until a relevant source panel produces an approved claim.

## How the system makes the decision

There are three operational loops:

1. **Market and curriculum intelligence (scheduled):** Approved source → collection → normalization and deduplication → role/skill/pay mapping → quality checks → reviewer approval → versioned snapshot/claim. Standard scheduled workers handle collection. A model may propose classifications but cannot publish claims.
2. **Student planning and assessment (event-triggered):** Typed student snapshot → prerequisite-eligible objective candidates → objective selection → reviewed task customization → deterministic validation → one accepted weekly plan. A submission triggers a separate short assessment run, evidence update, and replan decision. The graph does not wait days for the student's return.
3. **Human exceptions (asynchronous):** Disputes, ambiguous artifacts, unsafe content, repeated failures, low-confidence market mappings, and role-pack changes enter a reviewer queue with ownership and resolution records.

LangGraph coordinates the short, inspectable branching in loop 2. It is not the curriculum, permanent memory, data warehouse, or a reason to turn deterministic checks into model agents. Context assembly, eligibility, schema validation, idempotency, and persistence are backend services. Only the orchestrating application service commits approved plan or assessment transitions. Model inputs and outputs are versioned and bounded; retries cannot create duplicate active student-weeks.

| Component | Responsibility | May write durable student state? |
| --- | --- | --- |
| Context/evidence service | Assemble a typed, minimal snapshot from consented student records and approved claims. | No |
| Learning Architect agent | Choose and explain the next objective from eligible competencies, evidence, time, and feedback. | No |
| Practical Task agent | Select a reviewed task template and customize its permitted fields for the student's verified context. | No |
| Validation service | Enforce prerequisites, approved resource IDs, effort, task contract, role fit, and duplication limits. | No |
| Assessment service | Run safe artifact checks and rubric evaluation; request a verification answer or human review when needed. | No direct write |
| Orchestrating application service | Apply validated, version-checked plan and assessment transitions and emit the next event. | Yes |
| Human reviewer | Resolve exceptions and approve role packs or market claims through authorized backend actions. | Only through the application service |

### State and evidence rules

- **Competency level:** unassessed, introduced, practiced, applied, or demonstrated. A diagnostic or later assessment can place a student at the level supported by evidence; progression is not artificially sequential.
- **Evidence provenance:** self-reported, platform-observed, externally verified, or directly assessed, with source, rubric version, assessor, and timestamp. A provenance label is not a competency level.
- **Freshness and support need:** tracked separately from competency level. A configurable “review due” reminder prompts reinforcement or reassessment; elapsed time alone does not erase demonstrated evidence. Any stronger decay rule requires pilot calibration.
- **Task state:** planned, accepted, in progress, submitted, needs revision, verified, abandoned, blocked, or superseded. Task verification and competency demonstration remain separate decisions.
- **Plan identity:** one long-term roadmap, explicit accepted roadmap versions, and at most one active weekly plan per student/week. Writes use idempotency keys and version checks; a failed generation run leaves the last accepted plan usable.

## Internal data and dashboards included in the build

The first release includes real dashboard surfaces and their underlying measurement definitions. “Included” does **not** mean every panel can truthfully show a salary or trend on day one.

| Internal view | First useful data | Decision it supports |
| --- | --- | --- |
| Source health and coverage | Registered sources, collection runs, freshness, parse failures, duplicates, role/location coverage, rights status | Is the tracked panel working and relevant enough to analyze? |
| Role demand and skills | Eligible postings, distinct employers, required/preferred skill labels, extraction quality, segment and period | Which reviewed role requirements recur in this panel? |
| Compensation | Disclosed, comparable pay observations; pay basis; disclosure rate; employer count; distribution and limitations | Is a *scoped* salary comparison supportable? |
| Curriculum and resources | Reviewed competencies, prerequisites, approved links, task/rubric coverage, broken resources | Can this role pack safely produce learn-and-prove weeks? |
| Roadmap execution and task quality | Accepted plans, submissions, revisions, abandonment, effort estimates, feedback, reviewer agreement | Do students act on the plan, and which tasks need repair? |
| Agent reliability and human review | Runs, invalid outputs, retries, fallbacks, cost/latency, exceptions and resolution time | Is the workflow dependable and reviewable? |
| Outcomes and comparison | Pilot assignment, independently verified artifacts, week-four use, later applications/interviews where available | Does the new system outperform the existing experience? |

Market and salary views are **internal data products**. The planning workflow reads approved, machine-readable claims from the same governed layer, never pixels from those dashboards or thousands of raw postings. Each claim carries its segment, numerator/denominator, employer count, period, source-panel version, extraction version, reviewer status, and limitations. A dashboard can show exploratory data with warnings while the student-facing claim remains unavailable.

The market collector starts with a curated panel of relevant official employer boards and programme sources that the team has rights to use. A working target for the pilot is **10–20 relevant employer boards**, adjusted to the selected cohort and reviewer capacity; that is a source-selection target, not a promise of postings. Published-job APIs exist for [Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api), and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api), but fields, coverage, and permitted reuse must be checked source by source. Online vacancies are not a representative census of hiring; the [ILO methodological review](https://www.ilo.org/publications/methodological-issues-related-use-online-labour-market-data) explains the coverage and fluctuation problem.

We will **measure**, not pre-promise, the number of relevant postings, changes, skill labels, and comparable salary observations produced by that panel. Store canonical postings with first/last-seen and real change events, rather than an unchanged full row every day. A first month can produce useful source-health and descriptive inventory views; reliable trends require several comparable periods, and approved salary claims may still be zero. The earlier first-month and 60–90-day row-count forecasts remain unvalidated planning scenarios and are not success criteria.

The initial implementation uses the existing Supabase/Postgres project rather than one database per agent. Student-owned records, restricted market/review records, and uploaded artifacts have different access and retention policies. Internal records should live outside exposed API schemas where appropriate; any exposed tables need explicit grants and ownership-aware RLS. The number of new tables is a schema-review outcome, not a fixed “20–25 tables” promise. No service credential is sent to the browser. See [Supabase's API security guidance](https://supabase.com/docs/guides/api/securing-your-api).

## Build order and release gates

**Gate 0 — agree the contracts.** Name the first student cohort and career reviewer. Specify the diagnostic, initial competency subset, task/rubric contract, accepted evidence, allowed AI assistance, privacy/retention rules, market segment, source rights, and pilot comparator. Freeze API/state versions and test fixtures before large schema work. Pick numerical quality thresholds *before* seeing pilot results.

**Track A — complete one student learning loop.** Build one Junior Python/FastAPI Backend path with a small fully reviewed subset—illustratively around 8–12 assessable competencies with enough approved tasks and resources to cover prerequisites, fallback, and extension. The exact counts are content-review outputs, not quotas. Deliver diagnostic → weekly plan → approved learning material → practical submission → safe assessment → student feedback → replan. Add curriculum, execution, task-quality, reliability, and exception views as these records are created. Use a second role pack as an acceptance test for role-agnostic architecture before broad expansion.

**Track B — collect and display market evidence in parallel.** Create the source registry, collector adapters, canonical posting/change model, skill/pay normalization, source-quality view, demand view, and compensation view for the relevant panel. Start with operational and descriptive data. Publish a student-facing skill or salary claim only after segment-specific coverage, extraction validation (including precision, recall, and uncertainty), employer concentration, comparability, and human review pass. Thresholds such as “50 postings / 10 employers” are provisional minimum candidates, not proof of representativeness. Source or pay gaps leave an explicit limited/unavailable state and do not block the learning loop.

**Gate 1 — functional and safety acceptance.** A new student can complete the full weekly loop; another student with different evidence receives a justified different objective or scope; task validation blocks unsupported resources and prerequisites; submission content cannot issue agent instructions; a failed model or collector cannot remove the accepted plan; retries do not duplicate plans or assessments; reviewers can resolve exceptions. The market dashboards show real provenance and honest empty states. Test these properties with synthetic fixtures and human-reviewed real cases.

**Gate 2 — small student pilot.** Compare the adaptive flow with the existing reviewed checklist/prototype under equal access to other tools and the same independent assessment standard. A small, consented cohort (for example, 20–30 students) can test usability, task appropriateness, effort accuracy, and serious failure modes. It cannot establish a hiring effect or a precise large uplift. Pre-register the primary measure as the **share of all assigned students who submit at least one independently verified, role-relevant artifact by week four**; report week-four retention separately. Review differences by starting skill and available hours. Later, a larger comparison can test learning and application outcomes.

**Gate 3 — expand only where evidence supports it.** Add role packs, sources, and advanced personalization in waves. Keep source-panel scope and pay limitations visible. Evaluate whether market-informed prioritization actually changes useful student decisions before paying for broad collection. Do not activate a role without reviewed prerequisites, task/rubric coverage, resources, and a reviewer owner; a role can still provide a strong preparation plan while market claims are unavailable.

## What we should expect from this change

**Expected product capability:** Instead of a mostly fixed list, a student should receive a justified, feasible next week with learning material, applied work, proof requirements, understandable feedback, and a changed next step when their evidence or constraints change. The internal team should see why that decision was made and which part of the system or data needs correction.

**Expected market capability:** The first dashboards should establish what our *tracked* sources contain and whether they can support skill and pay claims. In well-covered segments, reviewed skill observations can inform roadmap priority and explanation. Salary may remain unavailable in many segments. Neither posting counts nor pay samples justify a claim about all Indian hiring or a student's chance of being hired.

**What is not yet known:** We have not run the source panel, measured pay disclosure for the target cohort, validated the proposed content volume, or compared student outcomes against the current product. We should expect a substantial change in *actionability and auditability* if the complete loop works, but we cannot promise a large learning, interview, salary, or placement improvement until the pilot measures it.

**Non-negotiable release expectation:** When evidence, a resource, a collector, or an AI call is unreliable, the student still receives a safe reviewed next action or their last accepted plan, with the limitation made visible. The system must never fill a dashboard or roadmap with invented market numbers just to avoid an empty state.
