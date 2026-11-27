# Career Direction Planner — Full Feature Plan

**Feature question:** “What should I do next?”  
**Placement:** Career tab  
**Plan date:** 18 September 2026  
**Status:** Revised technical specification; implementation has not started. Product judgments and provider access require validation through the pilot.

**Revision 2:** Adds LangGraph execution, durable jobs, evidence contracts, salary methodology, feasibility rules, and release gates. Sections 21–30 govern implementation wherever earlier conceptual examples are less specific.

---

## 1. Product decision

Build a new Career feature called the **Career Direction Planner**.

It will take a student’s goal, constraints, education, experience, projects, courses, certificates, uploaded evidence, current skills, preferred location, available time, and deadline. It will combine that profile with a dated market snapshot and return:

1. A realistic interpretation of the goal.
2. A transparent feasibility assessment.
3. A visual, milestone-based roadmap from today to the target date.
4. Expected role reality: work, hiring requirements, competition, location, and compensation.
5. A gap analysis tied to evidence, not only self-reported skills.
6. A small number of next actions.
7. Alternative routes if the original target is currently unrealistic.
8. Source links, sample size, freshness, limitations, and confidence for market claims.

This should become the decision layer of the Career tab. Existing interview modes, resume analysis, reports, readiness, and community then become tools launched from a student’s roadmap.

```text
Student profile + evidence + goal + constraints
                       ↓
           Normalise and confirm facts
                       ↓
             Current market snapshot
                       ↓
     Gap analysis + feasibility + alternatives
                       ↓
       Visual roadmap + one next useful action
                       ↓
 Resume / project / interview / community activity
                       ↓
        New evidence updates the roadmap
```

---

## 2. The three goal modes

The feature must not assume that every student already knows the correct job title.

### Mode A — Role-first

Examples:

- “I want to become an ML Engineer.”
- “I want a backend internship in Bengaluru.”
- “I want to become a data analyst after graduation.”

Required fields:

- Desired role or role family.
- Target date.
- Preferred location and remote/hybrid/on-site preference.
- Desired employment type: internship, apprenticeship, part-time, or full-time.
- Optional salary goal.

### Mode B — Income-first

Examples:

- “I want to earn ₹40,000 per month by June 2027.”
- “I want a 6 LPA role within one year of graduation.”

Salary input must distinguish:

- Currency.
- Monthly or annual.
- In-hand, gross salary, fixed pay, or total CTC.
- Minimum acceptable amount versus aspirational amount.
- Location and work arrangement.
- Target date.

The output should suggest two or three plausible role paths based on the student’s current evidence and preferences. It must not invent a single “best career.”

### Mode C — Exploration

Examples:

- “I know I want a technical career but do not know the role.”
- “I like Python and statistics; what should I explore?”

The planner should compare a small set of role families using:

- Existing skills and project evidence.
- Activities the student enjoys and dislikes.
- Preferred work style.
- Willingness to code, communicate, analyse data, work with customers, or study mathematics.
- Current market access for a fresher in the selected locations.
- Time and budget constraints.

The result is a **short exploration sprint**, not an irreversible role assignment. The student completes two or three small role-sampling tasks and then revisits the choice.

---

## 3. Detailed student intake

The intake should be progressive. Import known profile/resume data first, ask the student to confirm it, and only then request missing details.

### Step 1 — Goal definition

| Field | Why it matters |
|---|---|
| Goal mode | Selects role-first, income-first, or exploration logic |
| Target role or salary | Defines the outcome |
| Target date | Determines available preparation time |
| Employment type | Avoids comparing internships with full-time roles |
| Location preferences | Salary and opportunity volume vary materially by location |
| Work model | Remote-only can change competition and opportunity volume |
| Backup flexibility | Indicates whether adjacent roles may be recommended |

If the selected target date has already passed, the interface must stop and ask for a new date. “ML Engineer by 2026” is ambiguous in September 2026; the student must choose an exact future month and year.

### Step 2 — Education and availability

- Degree, branch, university, and graduation month/year.
- Current semester/year.
- GPA or percentage, optional unless relevant to an opportunity.
- Coursework completed and currently studying.
- Hours available per week.
- Exam periods and other known unavailable periods.
- Monthly learning budget.
- Device/internet limitations.
- Accessibility needs and language preference.

### Step 3 — Experience and evidence

- Internships and work experience with dates and responsibilities.
- Projects, GitHub repositories, demos, documentation, and individual contribution.
- Hackathons, research, freelancing, clubs, volunteering, and leadership.
- Courses and certificates.
- Existing resume.
- Interview reports and DSA activity already in this platform.
- Optional LinkedIn, GitHub, portfolio, or coding profile links.

Evidence statuses:

| Status | Meaning |
|---|---|
| Observed in platform assessment | Produced under recorded assessment conditions; does not independently verify identity, authorship, or real-world experience |
| Document supplied | Certificate, transcript, offer letter, or completion proof uploaded |
| Link supplied | External public artifact exists but is not independently verified |
| Self-reported | Student stated it without supporting evidence |
| Not assessed | No conclusion should be drawn |

The system must not silently convert a course certificate into proof of job-ready skill.

### Step 4 — Preferences and constraints

- Topics and activities the student likes or dislikes.
- Interest in coding, mathematics, research, design, communication, or customer-facing work.
- Preferred company size and domain.
- Relocation willingness.
- Immediate financial pressure.
- Need for a paid internship before a full-time role.
- Constraints the student chooses to disclose.

Do not collect protected or highly sensitive information unless a clear feature requires it. Do not use protected traits in feasibility scoring.

### Step 5 — Extraction confirmation

Resume, photo, and certificate extraction must produce an editable confirmation screen:

```text
We found:
✓ Python course — completed March 2026
✓ Sales forecasting project — GitHub link supplied
? Internship dates appear to be May–July 2025
! No evidence attached for “advanced TensorFlow”
```

Nothing extracted by OCR or an LLM becomes a confirmed fact until the student accepts or corrects it.

---

## 4. What the result page must answer

The result must lead with decisions, not a long AI essay.

### Result reading order

1. **Goal interpretation** — the exact outcome the system analysed.
2. **Feasibility band** — feasible, stretch, unlikely without changes, or insufficient evidence.
3. **Why** — the strongest supporting and limiting factors.
4. **Visual roadmap** — milestones, dependencies, dates, checkpoints, and branches.
5. **Next useful action** — one action that can begin now.
6. **Role reality** — what the work and hiring process generally look like.
7. **Market snapshot** — demand, salary evidence, common skills, experience expectations, location, and freshness.
8. **Gap table** — required, evidenced, practised, missing, and not assessed.
9. **Alternative paths** — adjacent roles or a revised timeline.
10. **Sources and assumptions** — every market-derived claim remains inspectable.

---

## 5. Feasibility methodology

### Do not show a fake hiring probability

The feature must not say “You have an 87% chance of becoming an ML Engineer.” There is no defensible dataset connecting this student, future effort, employer decisions, and a specific deadline with that precision.

Use a categorical band plus component evidence:

| Band | Product meaning |
|---|---|
| Feasible on current path | Evidence, timeline, constraints, and market access broadly align |
| Feasible with important changes | Achievable if named gaps are addressed |
| Stretch target | Possible, but current timeline or gaps leave little margin |
| Unlikely without changing scope | Role, salary, timeline, or constraints need revision |
| Insufficient evidence | The system lacks enough reliable data to assess |

### Feasibility components

| Component | Questions answered | Example evidence |
|---|---|---|
| Foundation fit | Does the student have the prerequisites? | Education, projects, assessed fundamentals |
| Demonstrated capability | Can the student show role-relevant work? | Projects, project defence, interviews, tasks |
| Gap size | How much is missing or unassessed? | Role rubric versus evidence map |
| Timeline capacity | Can the work fit into available weeks? | Deadline, hours/week, milestone estimates |
| Market accessibility | Are fresher/entry routes present? | Experience requirements and entry-level postings |
| Salary realism | Is the requested compensation within observed ranges? | Comparable disclosed salaries by role/location |
| Constraint compatibility | Do location, budget, schedule, and work model fit? | Student constraints versus path requirements |

An internal score may help ordering, but the UI should show the band, component states, and reasons. The score must not be presented as scientific certainty.

### Confidence is separate from feasibility

A plan can be optimistic but low-confidence, or difficult but high-confidence.

Confidence depends on:

- Profile completeness.
- Amount and quality of evidence.
- Market sample size.
- Percentage of postings that disclose salary.
- Source agreement.
- Data age.
- Role-title ambiguity.
- Location specificity.

Display **high, medium, or low confidence**, plus the reason.

### Salary comparison rules

- Compare like with like: internship stipend, monthly gross, monthly in-hand, fixed annual pay, and CTC are separate values.
- Show a range or distribution, never only an average.
- Show how many relevant records disclosed salary.
- Separate observed salary from provider-estimated salary.
- Do not publish a precise range when the sample is too small.
- Label geography, experience level, work model, and data period.
- Let the user see how changing location, role, or deadline changes feasibility.

---

## 6. Market-data strategy

### Important boundary

Do not build this feature by scraping Indeed, Internshala, LinkedIn, Naukri, or other portals without permission. Scrapers are brittle, may violate terms, can be blocked, and make “high accuracy” impossible to defend.

The Indeed documentation reviewed describes partner/ATS and employer workflows; it does not establish access to a general market-wide search feed for this product. A suitable official Internshala API was not verified during research; its site blocked the research browser. Treat both integrations as unconfirmed. Use supported links, user-supplied descriptions, or approved data access until coverage and usage rights are established.

### Prototype source stack

| Layer | Prototype use | Limitation |
|---|---|---|
| Permitted jobs API | Search current ads, disclosed salaries, titles, locations, and descriptions | Coverage and licensing must be tested for India |
| Published labour-market reports | Validate broad salary and hiring trends | Less granular and not live |
| Direct employer job descriptions | Build role requirements from real openings | Biased toward selected employers |
| User-pasted job descriptions | Analyse a student’s actual target opportunities | User-selected, not market-representative |
| Platform outcomes later | Calibrate which plans lead to interviews/offers | Not available at prototype launch |

Adzuna is a viable provider to evaluate because its official API documents job search, salary distributions, historical salary, vacancy counts, and company data. Its default limits and licence terms mean it is suitable for a controlled evaluation, not automatically approved for an ongoing commercial product. Attribution and commercial licensing must be resolved before launch.

### Source adapters

Use a provider-neutral interface:

```text
MarketDataProvider
  ├── search_postings(role, aliases, location, date_range)
  ├── salary_distribution(role, level, location, date_range)
  ├── demand_summary(role, location, date_range)
  └── health_and_coverage()
```

This avoids coupling the product to one vendor. A provider can be replaced without rewriting the planning engine.

### Market snapshot, not live page blocking

Market data should be refreshed in the background and stored as versioned snapshots. Opening the Career tab should read the latest valid snapshot immediately.

- Refresh common role/location snapshots daily or weekly depending on source terms and limits.
- Cache source responses and deduplicate equivalent role queries.
- Record `collected_at`, source, query, date range, geography, sample size, salary disclosure count, and quality flags.
- Keep the last valid snapshot if a provider is temporarily unavailable.
- Show “last updated” and live/stale/partial states.
- Never blank the roadmap while waiting for a market provider.

### Accuracy hierarchy

Every statement should carry one of these internal provenance labels:

1. **Observed** — directly counted from permitted records.
2. **Published** — reported by a named source with date and methodology.
3. **Calculated** — deterministically derived from observed data.
4. **Estimated** — provider or system estimate with method disclosed.
5. **Inferred** — model interpretation; must be phrased cautiously.

The LLM may explain and summarise structured evidence. It must not generate market counts, salary ranges, dates, or source claims from memory.

### Primary references evaluated for this plan

- [Adzuna API overview](https://developer.adzuna.com/overview)
- [Adzuna salary and vacancy history](https://developer.adzuna.com/docs/historical)
- [Adzuna salary histogram](https://developer.adzuna.com/docs/histogram)
- [Adzuna API terms and default limits](https://developer.adzuna.com/docs/terms_of_service)
- [Indeed Partner API overview](https://docs.indeed.com/indeed-plus/)
- [National Career Service overview](https://dge.gov.in/ncs)
- [Foundit 2025 salary trends report](https://www.foundit.in/career-advice/wp-content/uploads/2025/11/Salary-Trends-Report.pdf)

---

## 7. Analysis pipeline

The system should be deterministic where possible and use the language model only for bounded interpretation.

### Stage 1 — Profile assembly

Combine:

- Candidate profile.
- Confirmed resume extraction.
- Uploaded and linked evidence.
- Existing interview reports.
- Existing readiness signals.
- Student constraints and preferences.

Conflicting facts must be flagged rather than silently resolved.

### Stage 2 — Goal normalisation

- Resolve title aliases to a controlled role family.
- Resolve level: intern, fresher, junior, or experienced.
- Normalise location and work model.
- Normalise salary basis.
- Convert deadline into weeks available.
- Preserve the original user wording alongside the normalised target.

### Stage 3 — Role rubric

For the prototype, maintain reviewed rubrics for only a few roles. Each rubric includes:

- Foundation knowledge.
- Practical skills.
- Portfolio/project evidence.
- Typical interview evidence.
- Common tools.
- Entry-route expectations.
- Tasks representative of the work.

Rubrics should be versioned and reviewed by a human subject expert. They must not be generated fresh for every user.

### Stage 4 — Market snapshot

Query by role aliases, level, location, work model, and recent time window. Deduplicate postings before calculating:

- Posting volume.
- Entry-level share where determinable.
- Common required skills.
- Experience distribution.
- Salary disclosure rate and distribution.
- Common employers and sectors where permitted.

### Stage 5 — Evidence mapping

Map confirmed evidence to rubric criteria:

```text
Criterion: Deploy and monitor an ML model
Evidence: None
State: Not demonstrated
Recommended proof: deploy one small model API and record latency/error checks
```

Course completion can support “exposed to topic” but does not automatically satisfy “demonstrated capability.”

### Stage 6 — Feasibility and alternatives

Calculate component states and explain the limiting factors. Generate at least:

- Primary route.
- Lower-risk adjacent route.
- Revised-deadline route if the target date is the main constraint.

### Stage 7 — Roadmap generation

Use rule-based milestone templates for each role family, then adapt them to existing evidence and available time. The LLM may rewrite descriptions, but it cannot remove mandatory dependencies or invent completed work.

### Stage 8 — Validation

Before publishing a plan:

- Dates must fit the target window.
- Weekly workload must not exceed declared availability.
- Mandatory dependencies must occur in order.
- Salary values must have a source and basis.
- Every gap must map to a rubric criterion.
- Every milestone must have an observable completion condition.
- Low-quality or stale market data must lower confidence.

---

## 8. Visual roadmap specification

### Analytical job and artifact family

The main analytical job is **schedule plus dependency**, with secondary comparison and uncertainty views.

Primary artifact:

- A milestone pathway/timeline showing now, target date, dependencies, checkpoints, and alternative branches.

Supporting artifacts:

- A salary target versus observed-market range plot.
- A role-evidence gap matrix.
- A source-backed market table.

Fallback:

- A fully ordered milestone table containing the same information when visual rendering is unavailable or for screen readers/export.

### Large-screen layout

```text
┌──────────────────────────────────────────────────────────────────────┐
│ ML Engineer · Dec 2027 · Bengaluru/Hybrid                           │
│ Feasibility: STRETCH · Confidence: MEDIUM · Market updated 14 Sep   │
│ Main reason: good Python base; production ML evidence is missing     │
├──────────────────────────────────────────────────────────────────────┤
│ NOW       FOUNDATION       PROOF OF WORK       MARKET TEST    TARGET │
│  ●──────────●──────────────────●──────────────────●──────────────◎    │
│ Profile   Math/ML gap      Deploy project     5 applications   Role  │
│ confirmed [checkpoint]     [project defence]  [interview test]       │
│                 ╲                                                    │
│                  ╲ Alternative: Data Analyst → ML transition         │
├───────────────────────────────┬──────────────────────────────────────┤
│ NEXT USEFUL ACTION            │ SALARY REALITY                      │
│ Audit one existing ML project │ observed range ├──────●────┤ target │
│ 60–90 minutes                 │ disclosed sample: n · period · area │
├───────────────────────────────┴──────────────────────────────────────┤
│ GAP MATRIX · ROLE REALITY · MARKET SOURCES · ASSUMPTIONS             │
└──────────────────────────────────────────────────────────────────────┘
```

### Mobile portrait layout

- Goal and feasibility summary first.
- Next useful action second.
- Vertical milestone path third.
- Alternative route as a collapsible branch after the point of divergence.
- Salary range and gap matrix below the roadmap.
- Source and caveat block remains visible and reachable.
- No hover-only content; tap/focus opens milestone details.
- Primary controls use at least comfortable touch targets.

Do not shrink the desktop timeline horizontally on mobile.

### Visual encoding

| Role | Treatment |
|---|---|
| Completed with evidence | Green check and solid node |
| In progress | Primary blue/teal accent and progress ring |
| Planned | Neutral outlined node |
| Blocked dependency | Amber with explicit blocker text |
| Target at risk | Red reserved for a named risk, never general decoration |
| Alternative route | Dashed line plus text label |
| Uncertainty | Interval/band and confidence text, not opacity alone |

Essential information must be directly labelled. Colour must never be the only status signal.

### Interaction and persistence

- Selecting a milestone opens its evidence, completion condition, time estimate, and launch action.
- “What if?” controls allow changing deadline, hours/week, location, salary, or role.
- A comparison shows what changed from the current saved plan before replacement.
- Save each accepted revision as a new plan version.
- Use a compact URL such as `?plan=<id>&view=roadmap`; never put private profile data in the URL.
- Remote storage owns accepted plans across devices. Local storage may remember collapsed panels only.
- Keep last-known plan data visible during refresh with a stale indicator.

### Rendering recommendation

For the prototype, use React with semantic HTML and a small SVG layer for the milestone connectors and salary interval. The expected scale is one main roadmap with fewer than 20 milestones and two small supporting visuals, so D3, Canvas, WebGL, and 3D are unnecessary.

The DOM owns labels, focus order, tables, buttons, and details. SVG owns only lines, nodes, and simple intervals. A semantic table provides the accessible and export fallback.

---

## 9. Text and table outputs

### Goal interpretation

| Item | Example |
|---|---|
| Original goal | “ML Engineer by December 2027 at ₹8 LPA” |
| Normalised target | Entry-level ML/Applied AI Engineer |
| Location | Bengaluru or hybrid |
| Time available | 15 months |
| Weekly capacity | 8 hours |
| Salary basis | Total annual CTC |

### Role reality

| Topic | Content |
|---|---|
| Typical work | What the role actually does day to day |
| Entry routes | Direct fresher role, internship conversion, adjacent role, or postgraduate route |
| Common hiring stages | Resume/project screen, assessment, project discussion, technical interviews |
| Common misconceptions | For example, model training alone is not end-to-end ML engineering |
| Working conditions | Typical collaboration, ambiguity, on-call/deployment expectations where relevant |
| What may be difficult | Competition, experience requirements, mathematics, production systems, location |

### Gap analysis

| Requirement | Importance | Student state | Evidence | Next proof action |
|---|---|---|---|---|
| Python fundamentals | Required | Demonstrated | Interview + project | Maintain through project |
| SQL | Required | Practised | Course only | Complete role-specific SQL task |
| Model deployment | Required | Not assessed | None | Deploy model API with monitoring |
| MLOps | Preferred | Missing | None | Add versioning and experiment tracking |

### Market snapshot

| Metric | Value | Confidence | Evidence note |
|---|---|---|---|
| Relevant recent postings | Count/range | Medium | Deduplicated source records, period shown |
| Fresher-accessible share | Value or unavailable | Low/Medium | Only when level can be classified |
| Salary range | Distribution | Medium | Number of disclosed salaries shown |
| Common skills | Ranked frequencies | Medium | Extracted from relevant descriptions |
| Trend | Rising/stable/falling or unavailable | Low/Medium | Requires comparable historical periods |

### Plan assumptions

Every result ends with an assumptions table. The student can edit an assumption and regenerate a new version.

---

## 10. Example outcome: ML Engineer target

Assume a third-year student has Python, one notebook-based ML project, a completed online course, no internship, no deployed model, eight hours per week, and a target of an ML Engineer role in three months.

A responsible result would say:

- **Feasibility:** Stretch or unlikely without changing scope, depending on local entry-level market evidence.
- **Why:** The student has useful foundations but lacks production/deployment evidence, deeper project ownership, and enough market-testing time.
- **Primary revised route:** Build and defend one deployable ML system, pursue applied-AI/data internships, and extend the full-time ML Engineer date.
- **Adjacent route:** Data Analyst or Python/Backend internship with an ML transition plan, if supported by the student’s preferences and market data.
- **Next action:** Convert the existing notebook into a reproducible project audit: data pipeline, baseline, evaluation, failure cases, and deployment plan.

The system must not tell every ML aspirant to become a data analyst. Alternatives are conditional and must explain why they were selected.

---

## 11. Data model direction

Do not overload the existing `candidates` row or store the entire feature as one mutable JSON blob.

### Core records

| Record | Purpose |
|---|---|
| `career_goals` | Goal mode, role/salary, deadline, location, constraints, and status |
| `career_evidence_items` | Projects, courses, experience, assessments, links, and evidence status |
| `career_evidence_files` | Private file metadata, extraction state, and storage object path |
| `role_rubric_versions` | Human-reviewed role criteria and version history |
| `market_snapshots` | Normalised, dated, source-backed market aggregates |
| `career_plan_versions` | Immutable generated/accepted plan versions and confidence |
| `career_plan_milestones` | Ordered milestones, dependencies, dates, status, and completion condition |
| `career_plan_sources` | Claim-to-source provenance and quality flags |
| `career_plan_events` | User corrections, acceptances, milestone completion, and recalculation events |

Use explicit columns for fields used in filtering, ownership, dates, and joins. Use JSON only for provider-specific payload fragments or bounded analysis details.

### Ownership and privacy

- All student records are private by default.
- Candidate ownership is enforced by the FastAPI backend for every read and mutation.
- If tables are exposed through Supabase’s Data API, enable RLS and use policies that reflect the application’s actual identity model.
- The current application uses its own candidate identity; do not copy an `auth.uid()` policy until Supabase Auth identity mapping is explicitly designed.
- Service-role credentials remain server-side only.
- University and employer access is separate, purpose-limited, audited, and consent-controlled.
- Accepted plans are immutable; recalculation creates a new version.

### File storage

- Store uploads in a private Supabase Storage bucket, not as database blobs.
- Use candidate-scoped object paths with generated identifiers, not original filenames as identifiers.
- Validate extension, MIME type, and file signature.
- Set size/page limits.
- Generate short-lived signed access only after backend authorization.
- Keep OCR/extraction status separate from the original document.
- Let students delete uploaded evidence and derived extraction data.

---

## 12. API and service boundaries

Suggested API shape for implementation planning:

```text
POST   /career/goals
GET    /career/goals/{goal_id}
PATCH  /career/goals/{goal_id}

POST   /career/evidence
POST   /career/evidence/files
PATCH  /career/evidence/{evidence_id}/confirm
DELETE /career/evidence/{evidence_id}

POST   /career/plans/analyse
GET    /career/plans/{plan_id}
POST   /career/plans/{plan_id}/recalculate
POST   /career/plans/{plan_id}/accept
POST   /career/plans/{plan_id}/milestones/{milestone_id}/progress

GET    /career/roles/{role_key}/market?location=...&level=...
POST   /career/scenarios/compare
```

Service boundaries:

- `career_profile_service` — assemble confirmed student context.
- `career_goal_service` — validate and normalise goals.
- `role_taxonomy_service` — map aliases to reviewed role families.
- `market_data_service` — provider adapters, deduplication, snapshots, and quality.
- `career_feasibility_service` — deterministic component assessment.
- `career_plan_service` — milestone templates, dependencies, versions, and next action.
- `career_explanation_service` — bounded LLM explanations from supplied structured facts.

Keep provider API credentials in backend environment configuration. Never call job-data providers directly from the browser.

---

## 13. Caching and performance

- Career page shell and latest accepted plan should render immediately from the existing client cache pattern.
- Cache market snapshots by normalised role, level, location, and time window.
- Use Upstash Redis for shared short-lived snapshot/result caching where useful; Postgres remains the source of truth.
- Deduplicate in-flight analysis requests.
- Plan generation runs asynchronously when it requires OCR, several provider calls, or an LLM explanation.
- Return progress states such as `extracting`, `collecting_market`, `analysing`, `validating`, and `ready`.
- Preserve the previous accepted plan during regeneration.
- Market provider failure should produce a partial result with lower confidence, not a blank Career tab.
- Invalidate the personal plan summary after confirmed evidence, goal, or milestone changes.

---

## 14. Accuracy, safety, and trust rules

1. Every numerical market claim has a source, date, geography, and sample basis.
2. Every student claim records whether it is observed under assessment conditions, documented, linked, self-reported, or not assessed; none automatically proves authenticity.
3. The LLM cannot create facts, salary values, credentials, completion states, or job counts.
4. A course is learning evidence, not automatic capability evidence.
5. “Not assessed” is different from “weak.”
6. Feasibility is guidance, not a hiring guarantee.
7. Low market coverage lowers confidence and may suppress a numerical result.
8. Students can inspect and correct extracted profile facts.
9. Students can compare plan versions and see why feasibility changed.
10. Recommendations cannot use protected traits.
11. Sponsored courses or employers cannot secretly influence ranking.
12. The product should disclose affiliate or sponsored relationships.

Add a visible feedback control:

- Incorrect profile fact.
- Incorrect market mapping.
- Unrealistic workload.
- Missing route.
- Salary basis wrong.
- Other explanation issue.

These reports should feed rubric and provider-quality review, not automatically retrain a model.

---

## 15. Implementation sequence

### Iteration 0 — Product contract

Before code:

1. Choose the feature name and exact first role family.
2. Approve large-screen and mobile visual concepts.
3. Define the first reviewed role rubric.
4. Decide the market provider evaluation and licensing boundary.
5. Define evidence/privacy rules and deletion behaviour.
6. Lock feasibility bands and confidence rules.

Deliverable: approved UX/data contract with no ambiguity about what the score means.

### Iteration 1 — Goal and evidence intake

Build:

- Goal modes and validation.
- Progressive intake.
- Reuse of existing profile/resume/interview evidence.
- Evidence item records.
- Private document/photo upload and confirmation.
- Draft persistence.

Definition of done: a student can create a complete, confirmed goal and evidence profile without generating a roadmap.

### Iteration 2 — One-role planning engine

Start with one role family, preferably **Junior Backend/Full-stack Developer**, because the current product already has relevant interview, DSA, resume, and project-adjacent foundations. Add ML Engineer after the planning system is validated, unless the pilot audience strongly requires ML first.

Build:

- Versioned role rubric.
- Evidence-to-rubric mapping.
- Timeline capacity calculation.
- Rule-based milestones and dependencies.
- Feasibility bands and confidence.
- Primary and alternative route.
- Structured plan payload.

Definition of done: reviewed test personas produce understandable, deterministic plans without live market data.

### Iteration 3 — Market snapshot

Build:

- Provider-neutral adapter.
- One permitted provider integration or manually curated evaluation dataset.
- Role aliases and posting deduplication.
- Salary basis and disclosure handling.
- Snapshot storage, freshness, quality flags, and source display.
- Background refresh and failure fallback.

Definition of done: market statements are sourced, dated, inspectable, and absent when evidence is inadequate.

### Iteration 4 — Visual roadmap and scenario comparison

Build after concept approval:

- Desktop milestone pathway.
- Mobile vertical pathway.
- Salary interval.
- Gap matrix and all text tables.
- Milestone details and launch actions.
- What-if comparison for deadline, hours, location, salary, and role.
- Accessible table/export fallback.

Definition of done: the same claim, caveats, milestones, and sources survive desktop, mobile, keyboard navigation, reduced motion, and a static screenshot.

### Iteration 5 — Closed pilot and calibration

Pilot with 20–30 students and several human reviewers:

- Compare system gap mapping with mentor review.
- Ask students whether the next action was clear and achievable.
- Track roadmap completion and abandonment.
- Test salary-basis understanding.
- Review incorrect extraction and market-source reports.
- Record how often reviewers change feasibility bands.

Do not expand to many roles until the first rubric and feasibility system are calibrated.

### Iteration 6 — Connect the existing product

- Launch resume alignment from a roadmap milestone.
- Launch the relevant interview mode from a milestone.
- Send project-defence evidence back to the plan.
- Update readiness using demonstrated evidence.
- Create task-linked Community help requests.
- Later match verified opportunities against accepted plan/evidence.

---

## 16. Testing strategy

### Deterministic tests

- Salary basis normalisation.
- Past/invalid deadline rejection.
- Hours-per-week capacity calculations.
- Role alias mapping.
- Dependency ordering.
- Evidence status rules.
- Feasibility band thresholds.
- Confidence degradation for stale/small/partial market data.
- Plan version immutability.
- Cross-account authorization.

### Golden persona tests

Maintain reviewed personas such as:

- Third-year student with projects but no internship.
- Graduate with internship but weak interview evidence.
- Salary-first student with no role preference.
- Student requesting an unrealistic deadline.
- Student with incomplete OCR extraction.
- Strong student in a low-coverage location.
- Career switcher with adjacent experience.

Expected outputs should focus on invariants and reasons, not exact LLM wording.

### Market-data tests

- Duplicate posting detection.
- Salary disclosed versus estimated separation.
- Location and currency validation.
- Provider timeout/rate-limit fallback.
- Small-sample suppression.
- Stale snapshot behaviour.
- Source attribution and licence-required labels.

### UX and visualization tests

- 360–430 px mobile widths.
- Keyboard-only milestone navigation.
- Screen-reader ordered table path.
- Dark and light mode contrast.
- No information available only on hover.
- Long role names and translated text.
- Offline/stale/partial states.
- Plan visible while a new version is generating.

---

## 17. Acceptance criteria for the first usable prototype

A student can:

1. Choose role-first, income-first, or exploration mode.
2. Enter an exact future deadline and realistic constraints.
3. Import and confirm profile/resume data.
4. Add projects, courses, certificates, photos, and links with clear evidence status.
5. Receive a plan for one reviewed role family.
6. See feasibility band and confidence with understandable reasons.
7. See a visual roadmap and equivalent table.
8. See one next useful action.
9. Inspect dated market sources and limitations.
10. Change an assumption and compare the revised plan before accepting it.
11. Return later without the roadmap loading from scratch.
12. Keep the previous plan visible if live market refresh fails.

The prototype is not complete if it merely sends the profile to an LLM and renders the returned prose.

---

## 18. Success metrics

| Layer | Metric |
|---|---|
| Intake quality | Percentage completing and confirming profile facts |
| Decision value | Percentage who say the plan clarified what to do next |
| Actionability | Percentage starting the recommended first action |
| Follow-through | Milestone completion and plan return rate |
| Accuracy | Student corrections and reviewer disagreement rate |
| Market trust | Source-detail opens and salary-basis comprehension |
| Plan quality | Human reviewer band agreement and reason agreement |
| Outcome | Applications, interviews, internships, and offers after sufficient time |
| Performance | Cached plan render time and analysis completion time |

Do not optimise primarily for time spent on the page. The goal is a better decision followed by useful action.

---

## 19. What to defer

- Hundreds of automatically generated role tracks.
- A precise “chance of placement” percentage.
- Unauthorised scraping of job portals.
- Fully autonomous course purchasing recommendations.
- Public student rankings.
- Employer access to private plans by default.
- Automatic certificate authenticity claims.
- A complex graph/3D roadmap.
- Real-time provider calls on every Career page visit.
- Using early platform outcomes as a universal employability model.

---

## 20. Final recommendation

Proceed with this feature, but build it as an **evidence-and-market decision system**, not an AI career horoscope.

The differentiating experience should be:

> “Tell us where you want to reach—or only what income and deadline you need. We will show what your existing evidence supports, what the current market data can and cannot tell us, the most realistic routes, and the next piece of work that would materially improve your position.”

The immediate product sequence is:

```text
Approve UX and scoring meaning
        ↓
Build detailed goal/evidence intake
        ↓
Implement one reviewed role rubric
        ↓
Generate deterministic plan + feasibility
        ↓
Add compliant, versioned market snapshots
        ↓
Build visual roadmap after concept approval
        ↓
Pilot, calibrate, then add more roles
```

This feature directly strengthens the broader career-evidence direction: it tells the student what to do, sends them into the correct resume/interview/project/community activity, and uses the resulting evidence to update the plan.
saved per signed-in user; the evidence itself remains generated from platform records.


Edited files, ran commands
The old Proof Card route/tab is now removed from Career, Readiness, navigation, and the account-menu route. I’ve replaced it with the overlay entry points; I’m compiling this UI pass now before adding the demo account data.


Designing career plan creation logic
Designing career plan creation logic
## 21. Code cross-check and chosen architecture
z
The following observations were checked against the working tree for this revision. Existing uncommitted application changes were read, not modified.

| Existing component | Observed setup | Planner decision |
|---|---|---|
| `frontend/src/pages/CareerPage.tsx` | React tool directory with profile and recent activity | Add a planner entry and saved-plan workspace; keep tools accessible below it |
| `frontend/package.json` | React 19, TypeScript, Vite; no chart library | Semantic HTML/CSS and small SVG visuals initially |
| `backend/graph/graph.py` | LangGraph `StateGraph` and `MemorySaver` for interview turns | Separate career graph; persistent checkpoints for restart recovery |
| `requirements.txt` | `langgraph>=0.4.0`, Pydantic 2, SQLAlchemy, psycopg, pdfplumber | Verify installed versions and pin a tested compatible graph/checkpointer set before adding code |
| `backend/services/llm_client.py` | Shared Groq/Cerebras routing | Add planner task routing through this abstraction; evaluate models before choosing defaults |
| `backend/api/dependencies.py` | Custom JWT authentication resolves a Candidate row | Backend derives owner; browser cannot select another candidate or graph thread |
| `backend/services/cache_service.py` | Optional Upstash HTTP cache | Reuse for disposable cached results, not durable execution state |
| `frontend/src/api/client.ts` | Account-scoped session cache and request deduplication | Reuse for plan summaries with logout invalidation; avoid raw documents in browser cache |
| Candidate model | Graduation year and text fields; no detailed goal/evidence records | Add planner-specific records and exact date precision without guessing graduation month |

LangGraph coordinates ordinary Python functions and bounded model calls. A separate LangChain agent framework is optional; direct provider calls through the existing LLM adapter plus Pydantic validation are sufficient. A vector database is unnecessary for a small reviewed role catalog.

The proposed deployment unit for the local prototype is the existing API plus one separately launched Python worker. PostgreSQL stores accepted plans, jobs, and graph checkpoints. Redis failure must not lose a plan or an active job.

## 22. LangGraph execution contract

### State and graph boundaries

Create `backend/career/planner/` with `graph.py`, `state.py`, `schemas.py`, `nodes.py`, `jobs.py`, `scheduler.py`, `feasibility.py`, `provenance.py`, and provider adapters under `market/`.

Use a typed graph state holding identifiers and small validated values:

```text
run_id, owner_id, goal_revision_id, profile_revision_id
evidence_revision_ids[], rubric_version_ids[], market_snapshot_ids[]
normalized_goal, clarification_requests[], eligible_paths[]
criterion_findings[], preparation_assessment, market_assessment
candidate_schedule, claims[], validation_errors[], result_version_id
schema_version, policy_version, model_and_prompt_versions, input_hash
```

Do not put uploads, secrets, full resumes, or complete provider responses into every checkpoint. Store references to authorized records; checkpoints and logs have their own retention and deletion handling.

| Node | Implementation | Output and failure behavior |
|---|---|---|
| Load frozen inputs | Owner-scoped database reads | Immutable input revision set; reject missing or foreign references |
| Normalize goal | Pydantic + alias catalog + deterministic conversions | Canonical role/date/pay basis; ambiguity produces a question |
| Clarify blocking facts | Conditional graph interrupt | Persist waiting state; release worker until student responds |
| Select role candidates | Reviewed catalog + explicit preference/eligibility rules | Up to three supported alternatives; unsupported role is labelled unsupported |
| Load rubrics and snapshots | Database/cache, bounded provider refresh when necessary | Snapshot references, coverage and freshness flags |
| Map evidence | Exact links first, then structured model-assisted mapping | Criterion IDs and source spans; unknown remains unknown |
| Assess feasibility | Pure Python rules with versioned policy | Separate preparation, eligibility, pay and market judgments |
| Schedule milestones | Dependency graph and capacity allocation | Feasible schedule or explicit shortfall; never compress work to fit silently |
| Explain | Structured LLM call over approved findings | Text tied to claim IDs, no authority to alter computed values |
| Validate | Schema, arithmetic, dependency and provenance checks | One bounded explanation repair, then template fallback or explicit failure |
| Persist result | Idempotent database transaction | Complete immutable plan version, claim ledger and terminal job state |

Use conditional edges for clarification, unavailable market data, and validation failure. Parallelize independent data reads only; join their outputs before assessment. Avoid concurrent graph nodes overwriting the same state fields.

### Durable execution and worker semantics

Use a compatible PostgreSQL LangGraph checkpointer. Configure its schema/permissions and setup in a controlled migration/setup step. Do not assume the installed broad version constraint supports the latest documentation examples.

Add `career_analysis_jobs` with owner, status, input hash, graph thread identifier, lease token/expiry, attempt count, cancellation flag, stage, result reference, error category and timestamps.

1. The authenticated create request stores the frozen input references and job, then returns HTTP 202 with a job ID.
2. An idempotency key is scoped to the authenticated owner. Repeated submissions with the same key/payload return the same run; a changed payload returns a conflict.
3. The worker atomically claims a queued/expired job with a lease, commits, then performs network/model work outside the transaction.
4. Heartbeats renew ownership. Result commits require the current lease token; a late worker cannot overwrite a newer attempt.
5. A restart resumes from the persisted checkpoint. Expired jobs are reclaimed with bounded attempts.
6. A clarification interrupt moves the job to `waiting_for_input`. Resume verifies owner, input revision and expected question identifiers before re-queuing.
7. External calls may execute again after a crash. Persist completed node outputs and use idempotent writes; do not claim exactly-once provider billing.
8. Cancellation is checked between nodes and before result publication. In-progress network calls have finite timeouts.

LangGraph checkpoints support resumption, but the application still needs a worker that picks up jobs. Redis TTL cache entries are not a substitute for this worker/checkpoint design. Official references: [persistence](https://docs.langchain.com/oss/python/langgraph/persistence) and [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts). Resumed interrupt nodes can execute preceding code again, so keep side effects outside that section or make them idempotent.

Start with authenticated polling every 2–5 seconds only while the job is active, pause in hidden tabs, and stop on terminal/waiting states. Server-sent events can be added later if measurements justify them. Progress labels reflect completed stages; do not fabricate completion percentages.

## 23. Evidence extraction and claim contracts

### Document pipeline

Use pdfplumber for text PDFs already supported in the project. Add an `EvidenceExtractor` interface for scanned PDFs and PNG/JPEG uploads. Evaluate a local OCR option and a consented hosted vision option on representative certificates before choosing the default; existing text LLM routing does not establish image support.

Processing order: validate size/signature → decode with page/pixel limits → strip unnecessary metadata from derived images → extract text with page/region references → parse a strict schema → show candidate edits → persist the confirmed revision. Never execute uploaded code or macros.

Store extracted value, original text, page/region, extraction method, parser version, and confirmation/correction timestamp. OCR confidence is not confidence in certificate authenticity. Missing dates remain missing. Overlapping internships do not become additive years of full-time experience.

Begin with text/link entry and PDF support; image intake must pass its extraction evaluation before the feature is labelled complete. Offer manual entry whenever extraction fails.

### Evidence semantics

Separate two axes:

- Origin: self-report, supplied document, external artifact, platform assessment.
- Criterion status: unknown, learning exposure, practised, demonstrated under stated conditions, needs reassessment.

Each mapping records criterion version, source span/artifact revision, assessment conditions, date, explanation and reviewer/model version. A resume ATS score must never become a technical competency score. University name or college tier is not a proxy for aptitude.

### Structured output and grounding

Pydantic schemas reject unknown identifiers, malformed dates, invalid enums and unexpected fields. Model responses reference supplied evidence IDs and rubric IDs only. Backend checks ensure referenced spans exist and concern the claimed criterion; source presence alone does not prove that it supports the conclusion.

Market facts are rendered from typed numeric fields. Explanations reference a `claim_id` whose ledger records value/unit, denominator, time window, geography, source IDs, transformation version, evidence type and limitations. Uncited numerical prose is rejected or replaced with a deterministic template.

Uploaded text and job descriptions are untrusted data. They cannot change system instructions, trigger tool calls or authorize URL fetches. Link previews/fetches, if implemented, use allowlisted sources, public-address checks, redirect checks, time/size limits and no arbitrary repository execution.

## 24. Market methodology and salary accuracy

### Provider qualification comes before market promises

Adzuna remains a candidate, not a selected or tested India provider. Before integration is accepted, test Indian entry-level coverage, description completeness, salary disclosure, data dates, location filters, retention rights and cost. Its [search documentation](https://developer.adzuna.com/docs/search) notes description snippets and a predicted-salary flag. Its [terms](https://developer.adzuna.com/docs/terms_of_service) limit permitted uses and describe a 14-day evaluation period for other organizational uses, after which written consent/licensing may be required. A free API key does not establish permission for ongoing market analytics.

If provider access is unavailable, ship a clearly labelled curated market snapshot or a user-supplied job comparison. These cannot be presented as comprehensive live demand. Published reports may contextualize the analysis, but their populations and time periods remain separate from listing statistics.

### Canonical posting record

Record source/posting ID, canonical URL, employer, normalized title and level, full-text/snippet status, location, work arrangement, eligibility, experience requirements, posted date if known, first/last seen, closure evidence, salary bounds/currency/period/basis, predicted flag, extraction evidence and confidence.

Unknown work arrangement is not remote. Unknown experience is not fresher eligibility. First-seen date is not necessarily posting date. A deleted response is not automatically proof a job was filled.

Deduplicate exact provider IDs first, then canonical URLs/requisition identifiers, then conservative employer-title-location-description fingerprints. Keep source lineage and ambiguous matches; do not merge separate requisitions solely because titles match.

### Sampling and calculations

- Report unique observed postings and the retrieval window. A sampled page count is not the size of the national market.
- Record pagination, API caps, selection/sort order and unclassified records.
- Calculate skill frequency over descriptions actually available for analysis, with that denominator visible. Separate mandatory from preferred skills; handle negations explicitly.
- Separate explicitly fresher-eligible, explicitly ineligible and unknown eligibility. Do not silently drop the unknown group.
- A trend requires comparable collection methods and periods; changing providers or filters breaks the comparison.
- Posting volume does not measure applicant competition or probability of a job offer.

### Compensation contract

Use integer minor currency units or decimal arithmetic. Store original compensation and normalized values with a conversion log. Multiplying monthly gross by 12 is an arithmetic annualization; converting CTC to take-home requires benefit/tax/deduction assumptions and is outside the initial estimator.

For a ₹40,000 take-home goal with only CTC listings, ask the student to provide/accept a comparable gross target or show salary compatibility as unknown. Do not substitute ₹4.8 LPA CTC.

Separate observed advertised pay, provider predictions, reported salaries and stipend data. Exclude unspecified salary basis from comparable numeric summaries. Preserve missingness and disclosure bias explicitly.

For bounded advertised ranges, show the median lower and median upper advertised bound with a clear label. If showing a distribution of posting midpoints, label it as such; it is not the distribution of employee pay. Treat “up to” and “from” as one-sided observations, not closed ranges. Do not inflate counts by treating both range endpoints as independent salaries.

Proposed conservative prototype rules, to be reviewed during calibration:

| Comparable salary sample | Output |
|---|---|
| Fewer than 10 postings | Examples only; no aggregate salary expectation |
| 10–29 postings | Descriptive sample summary with low-confidence warning and employer concentration |
| 30 or more postings | Descriptive quantiles/interval summary if quality checks pass; never automatically high confidence |

These cutoffs are operating policies, not statistical guarantees. Show employer concentration, disclosed-pay share, scope and recency beside any summary. If one employer dominates or coverage is narrow, downgrade the interpretation regardless of sample size.

Salary alignment states: target at/below advertised lower bound; within advertised range; above upper bound; not comparable. Do not call the count of aligned listings a hiring success rate.

## 25. Feasibility and scheduling algorithm

Replace the single implied employability verdict with four independent findings:

1. Preparation schedule: does required work fit the student's capacity?
2. Eligibility: do degree/date/work constraints match known requirements?
3. Market evidence: what entry routes were actually observed, with what coverage?
4. Salary compatibility: do comparable advertised figures support the goal?

An overall summary can highlight the strongest blocker but must preserve unknown findings. “Preparation fits” does not mean employment is assured.

### Capacity-aware plan generation

Each reviewed task template defines prerequisites, associated criteria, deliverable, acceptance checks, low/base/high effort estimates, minimum elapsed time, budget/device needs and compatible activities. Effort estimates are mentor judgments until calibrated against completion data.

1. Map demonstrated criteria to tasks that may be skipped; uncertain criteria get a short diagnostic instead of forced repetition.
2. Expand prerequisites and validate an acyclic dependency graph.
3. Build weekly capacity from declared availability minus explicit exam/leave periods. Apply an adjustable 20% contingency as a disclosed planning default.
4. Allocate tasks in prerequisite order into available capacity. Respect minimum elapsed time and a small work-in-progress limit, initially two active tasks.
5. Produce low/base/high completion scenarios using the same dependency constraints. Label them effort scenarios, not probabilistic confidence intervals.
6. Add application preparation, market testing and review checkpoints. Hiring wait time is uncertain and cannot be controlled by finishing courses sooner.

Preparation bands under this proposed policy:

- Fits with buffer: high-effort preparation scenario fits the target window.
- Fits with adjustments: base scenario fits, high scenario does not; show the required adjustment.
- Stretch: only low-effort scenario fits.
- Does not fit stated capacity: even the low scenario misses; show the additional time or reduced scope required.
- Cannot assess: critical prerequisite or availability evidence is missing.

For example, 12 weeks × 8 hours × 0.8 gives 76.8 planned hours. A hypothetical 60/90/120-hour task set is a stretch before considering elapsed-time dependencies. Those hours are illustrative, not ML career benchmarks.

Do not weaken prerequisites or reduce estimated effort merely to make a target appear feasible. Suggest moving the date, increasing available hours, narrowing the first employment goal or choosing another path; let the student choose.

### Role-first, income-first and exploration coverage

The initial vertical slice supports one role only and is explicitly labelled as such. Full income-first/exploration release requires at least three reviewed tracks, such as Junior Backend Developer, Data Analyst and entry ML/Applied AI pathways. ML Engineer and Applied AI Developer must remain distinguishable when responsibilities differ.

Compare supported roles on evidence coverage, preference fit, prerequisite effort, eligibility, market coverage and salary compatibility. Use explicit ordering and explain trade-offs; allow student priorities to change the order. Incomplete evidence triggers a role-sampling task. An unsupported role yields a limitation message, never a silently invented rubric.

## 26. Roadmap experience worth returning to

Make the page a place to make decisions and act, with five connected areas:

| Area | What the student can do | Implementation contract |
|---|---|---|
| My direction | See the goal, assessment, uncertainties and next action | Saved plan summary plus explicit source freshness |
| My roadmap | Open each milestone's deliverable, estimate, dependencies and help | Semantic ordered cards with optional SVG dependency connectors |
| Compare paths | Compare current path with at most two alternatives | Shared frozen inputs and side-by-side trade-off table |
| Reality check | Inspect pay, role responsibilities, sample and sources | Typed facts and source ledger, with missing-data states |
| My progress | Record work and see evidence gained since last version | Append-only progress events and explicit evidence status |

High-value interactions:

- Change “8 hours/week” to “12” and see the schedule difference immediately from cached inputs. Run the same backend scheduler for the saved result; do not duplicate business logic in a separate frontend formula.
- Move the deadline and see which dependencies still block the target.
- Open “Why this task?” to see the actual missing criterion and supporting evidence.
- Complete an existing project and see relevant milestones shorten only after evidence is confirmed or assessed.
- Take a short diagnostic when the system lacks evidence; allow skipping with lower confidence.
- Open a free learning resource and its expected deliverable. Use reviewed URLs, language/level/time/cost metadata, and a last-checked date; never invent course links.
- Review a weekly change proposal. Show schedule changes before the student accepts them; do not silently replace the active plan.

Estimated scope: one roadmap, 5–8 major milestones, expandable tasks and up to two alternatives. Maintain both a visual path and table view. A conceptual path uses ordinal steps; if horizontal distance represents dates, use a true calendar scale. Equal spacing must not imply equal duration.

Use stable task IDs and explicit statuses. Marking a task complete is a self-reported progress event until evidence supports it. Completion percentage measures task progress only, never chance of employment.

First-render states: new user, draft intake, extraction review, analysis running, clarification needed, partial market data, saved plan, updated-plan comparison, empty/error. Keep the saved plan visible during every refresh. Mobile shows goal, next action, vertical roadmap, comparison and sources in that order. Support keyboard, text labels, reduced motion and print/table export.

Concept previews are a later design task after this specification: desktop plus mobile with synthetic values visibly labelled. This planning revision does not constitute final visual-design approval.

## 27. API, persistence and security details

Earlier route examples are relative to the project's existing API version prefix. Separate jobs from plan resources:

```text
POST /career/plans/analyse                 -> 202 {job_id, status_url}
GET  /career/analysis-jobs/{id}            -> owner-scoped progress/result
POST /career/analysis-jobs/{id}/resume     -> validated clarification response
POST /career/analysis-jobs/{id}/cancel     -> cooperative cancellation
GET  /career/plans/{id}                   -> immutable version plus progress projection
POST /career/plans/{id}/accept            -> atomically change active-version pointer
POST /career/scenarios/compare           -> comparison or 202 if fresh data required
```

Use optimistic concurrency for draft edits and active-plan acceptance. A stale browser must receive a revision conflict instead of overwriting newer answers. Accepted plan content is immutable; progress lives in separate events/projections. Corrections or regeneration create new versions.

Additional records needed beyond Section 11: input/profile revisions, extraction jobs, analysis jobs, criterion findings, canonical posting records where licensed, progress events and an active-plan pointer. Use owner/time and job-status/lease indexes driven by actual reads. Constrain ownership and references so an evidence ID cannot cross candidate boundaries.

Freeze input revisions, rubric versions, market snapshots and policy version on each run. Record model/prompt versions and structured outputs. Deterministic scheduling is reproducible; LLM prose is not guaranteed to regenerate identically, so retain the generated result within its retention policy.

Use private file buckets and short-lived authorized download links. The [Supabase storage documentation](https://supabase.com/docs/guides/storage/buckets/fundamentals) distinguishes private bucket access from public retrieval. With this application's custom JWT, backend authorization is mandatory; do not assume a browser token automatically matches Supabase `auth.uid()`.

Delete evidence through an explicit dependency flow: remove file/extracted content, invalidate affected derived analyses, clear owner caches and prune related checkpoint payloads. Explain any retained backups and retention window in the implemented policy. Avoid raw documents and salary goals in logs, shared caches or public URLs.

## 28. Model selection, cost and observability

Add named planner task types to the existing LLM adapter: extraction normalization, evidence mapping, and explanation. Prefer deterministic parsing first. Benchmark compatible models using the same held-out examples before fixing the default. Vision extraction, if chosen, gets a separate capability-aware adapter.

Store structured validation errors, node durations, provider latency, request counts, token usage, cache hit rates and fallback reasons through existing observability hooks. Keep sensitive payload capture off by default. Track actual billed/estimated cost with its rate-version date; do not hardcode a per-plan price before measuring.

Set finite budgets: capped upload pages, role candidates, retrieved postings, model input tokens, provider attempts and one explanation repair. A timeout produces a resumable/partial state with the failed stage identified. A model outage may still return template explanations for a validated deterministic plan.

Cheap scenario changes reuse profile extraction, rubric mapping and market snapshots. Refreshing a date or weekly capacity should normally require only rescheduling. Role/location changes may require different rubrics/snapshots and are labelled accordingly.

## 29. Implementation batches and release gates

These batches refine and take precedence over the earlier iteration list. Commit boundaries should follow independently reviewable features.

| Batch | Concrete output | Gate before moving on |
|---|---|---|
| A: contracts and fixtures | Schemas, reviewed role/task template, sample personas, provider evaluation report | Definitions for salary, evidence, dates and feasibility agreed in code fixtures |
| B: intake and extraction | Draft goals, evidence records, confirmation, private uploads | Corrections persist; unreadable evidence can be entered manually; owner isolation holds |
| C: durable vertical slice | Job API, worker, career graph, checkpointing, one role, deterministic schedule | Restart and duplicate-submit checks; valid schedule and stored result without LLM dependency |
| D: market grounding | One authorized provider or labelled curated dataset; normalization and provenance | Coverage report, missingness, deduplication and salary arithmetic verified |
| E: bounded explanations | Structured mappings/explanations, repair budget, source ledger | Unsupported claims rejected and template fallback works |
| F: Career workspace | Approved visuals, timeline/table, scenarios, progress, cached return visits | Mobile/keyboard/light/dark and stale-data flows work |
| G: full goal-mode pilot | Three reviewed tracks, income-first comparisons and role sampling | Human-reviewed accuracy checks and student task completion evaluated |

Do not label the single-role vertical slice as full income-first support. Do not block a local pipeline demonstration on paid market access: use explicitly labelled fixtures, but never report those fixtures as current market data.

### Evaluation plan

Prepare at least 30 varied fictional/consented profiles, 50 representative document pages and 100 lawfully usable job descriptions for initial evaluation. These are proposed pilot sizes, not proof of universal accuracy. Hold out examples during prompt/rule iteration.

- Two domain reviewers independently assess a subset, reconcile disagreements and preserve original judgments.
- Measure extraction correctness by field type; identify date, amount and qualification errors separately.
- Measure criterion mapping precision/recall against reviewed labels; include unsupported and ambiguous cases.
- Audit every numerical claim in evaluated reports against its structured source.
- Test schedule constraints, salary units, pay-basis separation, role aliases, unknown eligibility and stale-source downgrades deterministically.
- Check that equivalent profiles receive equivalent results regardless of name/gender cues or university prestige.
- Confirm database/worker restart, lease expiry, repeated submission, clarification resume, cancellation and cross-account access behavior.

Proposed release gates: no known unsupported numerical market claims, no accepted invalid schedules, no cross-account access in tests, and at least 90% precision for mappings labelled demonstrated on the held-out set. Report denominator and uncertainty; if mapping precision fails, keep the mapping as a draft needing confirmation/review rather than claiming high accuracy. These are engineering acceptance goals, not externally validated benchmarks.

Student pilot measures whether the person understands the reasoning and starts the next action. Human reviewers calibrate preparation bands; later employment outcomes may inform improvements but do not retrospectively prove causal impact.

## 30. Open dependencies and definition of readiness

Ready to start implementation: architecture, job lifecycle, component ownership, input/output contracts, scheduling policy and staged delivery are specified here.

Still to establish through actual evaluation:

- An authorized provider with adequate Indian entry-level coverage and usable licence terms.
- Human-reviewed role/task rubrics and effort estimates.
- OCR/vision choice based on representative certificate images and cost.
- Compatible pinned LangGraph/checkpointer versions in the existing environment.
- Visual concepts for desktop and mobile before final UI implementation.

These dependencies do not prevent building the contracts, intake, worker and deterministic local slice. They do prevent claiming comprehensive live market coverage or highly accurate personalized hiring predictions.

The product promise is a supported next decision: what to work on, why it matters, how it fits the student's constraints, and what evidence would change the recommendation. Accuracy must be measured and displayed through the sources, tests and pilot described above.

## Related product documents

- [Product Direction and Feature Roadmap](PRODUCT_DIRECTION_AND_FEATURE_ROADMAP.md)
- [Startup Direction Research Report](STARTUP_DIRECTION_RESEARCH_REPORT.md)
- [Student Needs and Differentiation Research](STUDENT_NEEDS_AND_DIFFERENTIATION_RESEARCH.md)
