# Product Direction and Feature Roadmap

**Status:** Recommended direction after market, competitor, and student-needs research  
**Product stage:** Local prototype moving toward a first university pilot  
**Decision date:** 18 September 2026

## The decision

Build **a career evidence platform for students**, beginning with third- and fourth-year developers from one or two campuses.

The platform should help a student take an existing project, improve it for a chosen role, demonstrate that they understand the work, receive useful feedback, and reach a trustworthy next opportunity.

The product is not primarily:

- Another AI mock interview website.
- Another course platform.
- Another job board.
- Another generic student social network.
- A full placement-cell administration system.

Those categories already have strong, established products. The product should instead own this journey:

```text
Choose a direction
        ↓
Build or improve real work
        ↓
Demonstrate individual understanding
        ↓
Receive specific feedback and retry
        ↓
Collect consent-controlled evidence
        ↓
Reach a verified, accountable next opportunity
```

The central promise is:

> **Students do not merely complete preparation. They create evidence of what they can do, improve it, and use it to reach a real next step.**

---

## Who we serve first

### First student segment

- Third- and fourth-year students.
- Basic programming knowledge and at least one existing project.
- Looking for a junior backend, full-stack, frontend, QA, or data-adjacent internship/job.
- Usually uncertain about what to prioritise and how to stand out.
- Often from campuses with limited direct employer access.

Do not try to serve every student, every discipline, and every career outcome in the first version. A single role family lets the platform create better rubrics, projects, mentors, and employer relationships.

### First university segment

- A department, club, innovation cell, or placement/training team willing to run one defined cohort.
- Able to recruit 20–100 students for an eight-week practical programme.
- Wants visible student progress and real feedback, not just attendance reports.

### First employer segment

- Small to mid-sized technology companies with genuine internship or junior-role needs.
- Willing to review a small number of evidence reports.
- Has a named hiring owner and can commit to a response deadline.

---

## What makes the product different

Individual features are not unique: AI interviews, portfolios, assessments, community, job simulations, hackathons, and hiring portals already exist.

The difference comes from the connected system below.

| Product principle | What the student experiences | Why it matters |
|---|---|---|
| **Evidence before claims** | Every capability is linked to a project, task, report, or assessment condition | A resume claim becomes inspectable |
| **Improve, then demonstrate** | Feedback produces a small second task or project revision | The platform measures progress rather than only first performance |
| **AI with accountability** | Students can disclose AI help, explain choices, test output, and modify the work | It matches real work without pretending AI was not used |
| **Response-backed opportunities** | Selected opportunities show verified details and a response commitment | Students do not spend weeks in silent, unclear processes |
| **Useful community** | Small working circles and focused clinics replace a passive feed | Students return because they are finishing something together |
| **Student control** | Evidence is shared only with permission and conditions stay visible | Trust is built without turning people into public scores |

The long-term defensible asset is not a dashboard. It is a network of trusted evidence, employer-calibrated rubrics, repeatable university cohorts, reviewers, and opportunity outcomes.

---

## The new core product: an Evidence Sprint

An **Evidence Sprint** is the first product experience to build. It turns the current interviewer from a standalone practice tool into a project-improvement and proof engine.

### Student journey

```text
Target role selected
        ↓
Existing project submitted
        ↓
Student describes their contribution and AI/tool use
        ↓
Platform identifies one role-relevant improvement mission
        ↓
Student improves project
        ↓
Project-defence interview and small follow-up task
        ↓
Evidence report + one next action
        ↓
Student may share selected evidence with an opportunity
```

### Example: backend internship

| Stage | Student action | Platform output |
|---|---|---|
| Submit | Shares a placement-portal repository/version | Project record and contribution statement |
| Diagnose | Selects “backend internship” target | Rubric identifies missing API validation and tests |
| Improve | Adds input validation and failure-case tests | New project version and task result |
| Defend | Explains access-control decision and test cases | Grounded interview evidence |
| Adapt | Completes a related permission change request | Evidence of reasoning beyond memorised answers |
| Share | Chooses to share evidence for an opening | Consent-controlled employer report |

The key point: this is not “upload GitHub and receive an AI score.” It requires the student to show that they can explain, test, and change the work.

---

## Feature roadmap

### Phase 0 — Protect and retain the current foundation

Keep these existing capabilities because they are useful inputs to the new direction:

- Interview preparation modes.
- Voice/text interviewer and reports.
- Resume analysis and history.
- Placement readiness snapshots.
- Profile and target roles.
- Community feed, comments, bookmarks, and moderation.
- Career activity history.
- Fast cached navigation and Upstash-backed server caching.

The change is in how they are organised. Practice should feed evidence; it should not live as a disconnected collection of screens.

### Phase 1 — Build the Evidence Sprint foundation

This is the next implementation scope.

| Feature | Student-facing behaviour | Why it is needed |
|---|---|---|
| **Career target setup** | Select target role, time horizon, weekly availability, location preference, and primary project | Creates context for every recommendation |
| **Project evidence record** | Add project link/version, stack, demo, contribution statement, and AI/tool disclosure | Creates the base evidence object |
| **Role rubric** | View a small, human-reviewed set of observable criteria for one role | Makes “ready” concrete and fair |
| **Improvement mission** | Receive one bounded task: tests, validation, bug fix, documentation, accessibility, or design explanation | Turns feedback into work that can be completed |
| **Project-defence interview** | Interview questions use the submitted project and rubric | Demonstrates individual understanding |
| **Follow-up change task** | Complete a related but not identical small task after feedback | Distinguishes learning from memorisation |
| **Evidence report** | See demonstrated evidence, limitations, AI conditions, feedback, and next action | Creates a useful, trustworthy output |
| **Career dashboard redesign** | See one next action, current sprint, evidence coverage, and recent progress | Replaces the current tool directory with a decision workspace |

#### Phase 1 definition of done

A student can:

1. Select “Junior Backend Developer” as a target.
2. Submit an existing project and contribution statement.
3. Complete one improvement mission.
4. Take a project-grounded interview.
5. Complete a related follow-up task.
6. Receive an evidence report with a clear next action.

Do this well for one role family before adding multiple tracks.

### Phase 2 — Make Community useful for completing work

| Feature | Behaviour | Why it helps |
|---|---|---|
| **Working circles** | Four to six students with a shared target or mission | Provides accountability and peer learning |
| **Weekly demo ritual** | Each student shares shipped work, blocker, and next step | Builds practical communication and completion habits |
| **Structured peer review** | Peers respond through a focused rubric instead of likes | Produces usable feedback |
| **Teammate matching** | Match by role, availability, project need, and commitment | Solves a repeated hackathon/project problem |
| **Mentor clinics** | Small group review sessions with one defined question per student | Makes alumni involvement scalable and useful |
| **Ask for help on a task** | Create a post linked to an evidence mission or project blocker | Turns Community into a working space |

Peer feedback remains learning feedback. Do not represent it as employer verification.

### Phase 3 — Add trustworthy opportunities

This is what the Hiring tab should become first.

| Feature | Behaviour | Why it helps |
|---|---|---|
| **Verified opportunity creation** | Employer submits role, pay/stipend, eligibility, process, no-fee declaration, and response date | Removes ambiguity before a student invests time |
| **Opportunity trust state** | Show which details are verified, pending, or monitored | Builds credibility without overpromising |
| **Evidence-based application** | Student chooses which evidence report to attach | Employers receive more than a generic resume |
| **Employer review view** | Small candidate shortlist with criteria, evidence, conditions, and decision controls | Makes review fast and understandable |
| **Response commitment tracking** | Employer records progress, decline, waitlist, or closure by a given date | Students receive an accountable next step |
| **Candidate application tracker** | Student sees applied → reviewed → assessment → interview → offer | Identifies where their search is failing |
| **Private outcome analytics** | Aggregate response time, stage drop-off, and outcome data | Lets the platform improve quality before publishing claims |

#### Opportunity trust rule

The platform should make this public policy clear:

> Students never pay an employer, recruiter, or the platform to access a job or internship opportunity.

At the start, do not make public “scam” ratings or accusations. Verify affirmative facts, collect private outcome data, and maintain clear removal/escalation rules.

### Phase 4 — Add university programme operations

| Feature | Behaviour | Why it helps the university |
|---|---|---|
| **Cohorts** | Admin creates a defined sprint/programme group | Lets a university run one measurable intervention |
| **Aggregate gap view** | Shows recurring missing evidence or rubric gaps, not private raw performance by default | Helps plan a clinic or workshop |
| **Participation and completion view** | Shows start, mission completion, follow-up, and support needs | Helps staff intervene early |
| **Outcome dashboard** | Shows applications, reviews, interviews, offers, and known outcomes | Measures impact rather than attendance |
| **Workshop impact comparison** | Compare a relevant task before and after a workshop | Helps determine whether the intervention helped |
| **Consent/permission controls** | Controls what faculty and employers can see | Protects student trust |

### Phase 5 — Add hackathons and events as evidence inputs

Do not treat hackathons or events as isolated tabs. Build them only when they feed the evidence journey.

```text
Preparation → team formation → build → individual contribution record
            → project defence → improvement → evidence report → opportunity
```

Future Hackathon features:

- Team matching based on capability gaps and availability.
- Project ownership and individual contribution capture.
- Mentor office hours.
- Individual post-event defence.
- Project continuation sprint after the event.
- Employer/partner review of selected evidence.

Future Event features:

- Alumni clinics tied to a specific student question.
- Role-reality conversations that produce an action plan.
- Workshop follow-up task instead of attendance-only certificates.

---

## How each current tab changes

| Current tab | New purpose | First change |
|---|---|---|
| **Home** | Immediate direction and cohort status | Show one next meaningful action, current mission, and deadline |
| **Career** | The student’s career operating system | Replace the card directory as the primary focus with Target, Sprint, Evidence, Opportunities, and Support |
| **Interviewer** | Practice and grounded evidence generation | Add project-defence interview type alongside existing modes |
| **Readiness** | Private practice and evidence coverage | Separate practice progress from employer-facing demonstrated capability |
| **Community** | Peer work and mentor support | Add working circles, task-linked help requests, and clinics |
| **Hiring** | Trustworthy, accountable opportunity exchange | Begin with a curated employer pilot and simple review workflow |
| **Profile** | Student-owned identity and preferences | Add availability, work preferences, accessibility needs, and selected public evidence |
| **Hackathons** | Deferred until it can create evidence | Build later as an extension of evidence sprints |
| **Events** | Deferred until actions/outcomes are tied to each event | Build later as clinics, workshops, and role conversations |

---

## Career dashboard wireframe

The Career tab should stop feeling like a page of tools. It should answer: **what should I do next?**

```text
┌─────────────────────────────────────────────────────────────────────┐
│ Target: Junior Backend Developer      Timeline: 10 weeks             │
│ Evidence: 3 demonstrated · 2 practised · 3 not assessed              │
├───────────────────────────────┬─────────────────────────────────────┤
│ NEXT USEFUL ACTION            │ CURRENT EVIDENCE SPRINT             │
│ Add 3 API failure tests       │ Placement Portal API Hardening      │
│ 45–60 min                     │ [Submit improved version]           │
│ Why: error handling is        │ Progress: 2 of 4 milestones         │
│ missing in your role rubric   │ Mentor clinic: Saturday, 4 PM       │
├───────────────────────────────┼─────────────────────────────────────┤
│ MY EVIDENCE                   │ MY OPPORTUNITIES                    │
│ ✓ API implementation          │ Backend Intern · verified details   │
│ ✓ Project explanation         │ Application opens in 3 days         │
│ ○ Error handling              │ Evidence fit: 2 of 4 criteria       │
│ — SQL reasoning               │ [See what to improve]               │
├───────────────────────────────┴─────────────────────────────────────┤
│ SUPPORT: Backend Circle #3 · 4 members · weekly demo Thursday       │
└─────────────────────────────────────────────────────────────────────┘
```

### Dashboard rules

- Show one primary action, not a generated list of 20 tasks.
- Explain the evidence behind each recommendation.
- Show “not assessed” separately from “weak.”
- Never show a public rank or an unsupported probability of getting hired.
- Let students change target roles and see the impact on their plan.
- Keep interview practice reachable, but launch it in context of the action.

---

## Data model direction

The new data model should centre on evidence, consent, and assessment conditions.

```text
Candidate
  ├── CareerTarget
  ├── ProjectArtifact
  │     ├── ArtifactVersion
  │     ├── ContributionStatement
  │     └── AIUsageDisclosure
  ├── RoleRubric
  │     └── RubricCriterion
  ├── EvidenceSprint
  │     ├── ImprovementMission
  │     ├── ProjectDefenceInterview
  │     ├── FollowUpTask
  │     └── EvidenceAssessment
  ├── EvidenceReport
  │     └── SharePermission
  ├── WorkingCircle
  └── OpportunityApplication
        └── EmployerDecision
```

### Evidence Assessment fields

Each assessment needs to record:

- The target role and rubric version.
- Artifact version assessed.
- Criteria observed.
- Evidence that supports each criterion.
- What was not assessed.
- Assessment method: automated, human, or both.
- Conditions and tools/AI assistance allowed or disclosed.
- Feedback and recommended next action.
- When the evidence expires or becomes stale, if applicable.

### Consent rules

- Practice data is private by default.
- A student selects which report is shared and with whom.
- Employer access is time-bounded and revocable for future use.
- University dashboards default to aggregate data; named data needs a defined purpose and permission model.
- A student can correct incorrect project details or request assessment review.

---

## The AI work ledger

AI should be treated as a workplace tool. The platform should assess a student’s judgement, not force fake “no-AI” purity.

For a project-assessment activity, allow a student to record:

- Which AI/tool support was used.
- What it was used for: planning, code draft, tests, explanation, debugging, or documentation.
- What the student changed, rejected, or verified.
- Tests and edge cases they chose.
- Their explanation of the final solution.

The project defence and follow-up task are the validation mechanism. Do not claim that the product can prove every line was authored without help.

The report language should say:

> “Demonstrated under the recorded assessment conditions.”

It should not say:

> “Verified original author” or “cheat-free candidate.”

---

## What the platform should measure

Measure outcomes, not only engagement.

| Layer | Metrics |
|---|---|
| Student activation | Target selected, artifact submitted, first mission started |
| Learning | Mission completed, feedback rated useful, second attempt completed |
| Evidence quality | Rubric coverage, assessment calibration, report corrections/appeals |
| Community | Circle retention, weekly demo completion, peer review usefulness |
| Opportunity trust | Verified details completed, employer response-rate and response-time, candidate-reported issues |
| Career outcome | Employer reviews, interviews, offers, internships, accepted opportunities |
| Business | University renewal, employer repeat review, cost per completed evidence report |

Do not use these as a simplistic leaderboard. Use them to decide what is helping and what must be changed.

---

## First pilot: eight weeks

### Pilot setup

- 20–30 students initially; expand only if the workflow works.
- One role family: junior backend/full-stack developer.
- Two to four mentors/alumni for short clinics.
- Three to five employers that agree to review a defined number of reports.
- One university/club owner responsible for the cohort.

### Pilot timeline

| Week | Activity | Evidence of value |
|---|---|---|
| 0 | Recruit students and employers; agree role rubric | Employer commitment and clear student eligibility |
| 1 | Student target setup and existing-project submission | Students can identify what they are working toward |
| 2 | Artifact review and improvement mission | Students begin role-relevant work |
| 3 | Working-circle demo and mentor clinic | Students resolve blockers and continue |
| 4 | Project-defence interview | Demonstrated understanding recorded |
| 5 | Follow-up change task | Feedback leads to visible improvement |
| 6 | Evidence report and opportunity matching | Employer sees useful information quickly |
| 7 | Employer reviews and response tracking | Candidates receive a definite next state |
| 8 | Outcome review and programme retrospective | Decide whether to repeat, change, or stop |

### Pilot pass conditions

| Hypothesis | First pass condition |
|---|---|
| Students value the workflow | At least 60% of enrolled students submit first evidence |
| Feedback leads to progress | At least half of first-submitters complete a follow-up task |
| Project defence is fair | Most participants understand the rubric and conditions before beginning |
| Employers value evidence | At least three employers complete promised candidate reviews |
| The opportunity layer creates trust | Students cite visible verification and response commitment as meaningful |
| The business can exist | At least one university, sponsor, or employer pays to repeat or extend the programme |

These are operating thresholds, not industry benchmarks.

---

## Funding model

The core student pathway should remain free:

- Target and action plan.
- Basic project evidence storage.
- Participation in selected evidence sprints.
- Community and peer support.
- Baseline interview practice.
- Applying to verified opportunities.

Human feedback, clinics, employer assessment setup, and programme operations have real costs. Funding should first come from the university, an employer, or a sponsor.

| Payer | What they pay for | Initial experiment |
|---|---|---|
| University / sponsor | An eight-week cohort and outcome reporting | ₹50,000–₹75,000 for about 100 active students, after delivery-cost testing |
| Employer | Role setup, evidence review, and a relevant shortlist | ₹15,000–₹30,000 per focused hiring campaign, after value is proven |
| Student, later and optional | Additional high-touch coaching or convenience | Never charge to apply for a role or access a baseline pathway |

These are pricing hypotheses, not validated market prices. The pilot must measure reviewer time, support effort, infrastructure use, and renewal intent.

---

## What to defer

| Feature | Why it should wait |
|---|---|
| Full placement-office system | Existing competitors are strong; this has a much broader workflow and sales process |
| Large job aggregator | Supply and trust will be weak without direct employer relationships |
| Advanced recommendation engine | Human-authored rubrics and a small role set are better for early learning |
| Public student ranking | Encourages gaming and creates unnecessary harm without reliable validity |
| Public employer reputation system | Requires mature moderation, evidence, and legal process |
| Custom cloud code runner | Adds costly infrastructure before the evidence workflow is proven |
| Livestreaming platform | Useful later for events, but not central to the career value proposition |
| Hackathon management suite | Build only when it contributes to individual evidence and continued projects |
| More generic interview modes | Existing modes are enough until project-grounded assessment works |

---

## Implementation order

### First build ticket group

1. Career target record and UI.
2. Project artifact/version model and submission UI.
3. One junior-backend role rubric.
4. Improvement-mission model and task UI.
5. Project-defence interviewer prompt/context flow.
6. Evidence assessment and report page.
7. Career dashboard redesign around next action and current sprint.

### Second build ticket group

1. Working-circle model and membership.
2. Task-linked Community posts and structured peer review.
3. Mentor clinic scheduling/attendance.
4. Follow-up task comparison view.
5. Consent-controlled evidence sharing.

### Third build ticket group

1. Employer and opportunity records.
2. Verification checklist and no-fee declaration.
3. Employer evidence-review page.
4. Application state and response deadline.
5. Student application tracker.
6. Aggregate opportunity-quality analytics.

### Fourth build ticket group

1. University cohort administration.
2. Aggregate programme dashboard.
3. Outcome reporting.
4. Hackathon/event integration when the evidence workflow is working.

---

## Risks and product boundaries

| Risk | Product boundary |
|---|---|
| Creating another meaningless certificate | Every report must link claims to observed evidence and conditions |
| Employer says yes but does not participate | Require a named owner, review count, and deadline before cohort launch |
| Student work is heavily AI-assisted | Assess explanation, testing, and adaptation; disclose conditions rather than claiming perfect authorship |
| Students get exploited through long assignments | Keep assessments short and reusable; separate commercially useful work into paid arrangements |
| University asks for surveillance or rankings | Use aggregate insights first; retain student permission and appeal controls |
| Reviewer cost becomes too high | Standardise rubrics and clinics, measure cost per report, and sponsor high-touch services |
| A weak project unfairly labels a student | Show evidence scope, allow retry, and separate “not assessed” from “weak” |

---

## Final direction

Proceed by evolving the application from **an interviewer with career tabs** into **a career evidence platform**.

The next main feature is the Evidence Sprint inside Career. It connects the project, interviewer, report, readiness, community, and later hiring flows into one coherent journey.

The build order is:

```text
Career target + project evidence
        ↓
Improvement mission + project defence
        ↓
Evidence report + next action
        ↓
Working circles and mentor clinics
        ↓
Verified response-backed opportunities
        ↓
University cohorts, hackathons, and events as extensions
```

If the first cohort completes this loop and employers use the evidence, the platform has the basis for a differentiated startup. If it does not, the pilot will show exactly whether the problem is student activation, feedback quality, assessment design, employer demand, or the pricing model before the product expands too far.

## Related research

- [Startup Direction Research Report](STARTUP_DIRECTION_RESEARCH_REPORT.md)
- [Student Needs and Differentiation Research](STUDENT_NEEDS_AND_DIFFERENTIATION_RESEARCH.md)

