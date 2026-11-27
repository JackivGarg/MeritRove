# The Interviewer — Investor Pitch Reference

Prepared: 11 October 2026. Audience: early-stage investors or a pitch jury. Geography: India first. Format: founder reference, not a slide deck.

## Executive summary

**We help technical students turn preparation into practical work they can show, explain, and improve.**

The product connects career direction, weekly practical tasks, interview practice, peer collaboration, and a student-curated Career Card. The ambition is to make a record of actual work more useful than a list of claimed skills.

The recommended starting business is a university-sponsored practical-learning cohort. Students outside partner campuses can eventually buy an individual plan. Employers would pay for successful hiring through a future, consent-based hiring service.

Today this is a local prototype with an illustrative demo account. There is no basis here to claim paying customers, university contracts, validated placement improvements, or hiring revenue. The next milestone is a measured campus pilot, not a nationwide launch.

## 1. Which problem opening should we use?

Use a short, clearly hypothetical student situation, then one credible external finding. This combines a memorable human problem with evidence without pretending that we have conducted research we have not done.

- **Recommended:** “Imagine finishing courses and solving coding problems, but still not knowing what to build next—or how to show an employer that you can do the work.” Follow with the developer/employer hiring contrast below.
- **Market-first alternative:** useful for explaining scale, but enrollment numbers alone do not establish willingness to pay or our addressable market.
- **Student-feedback alternative:** strongest once we have documented interviews. Until then, do not say “students told us,” invent testimonials, or describe internet discussions as our own customer discovery.

### External evidence we can defend

HackerRank's 2025 report says 74% of surveyed developers find job searching difficult, while 78% of surveyed tech leaders struggle to find skilled candidates. The report combines platform analysis with a survey of 13,732 participants across 102 countries, collected in late 2024 and early 2025. This is global, vendor-affiliated research—not an Indian student unemployment or placement rate. It supports investigating friction on both sides of hiring; it does not prove that our product solves it. [Source and methodology](https://www.hackerrank.com/reports/developer-skills-report-2025/).

For Indian market context, the Ministry of Education's July 2026 release reports 4.50 crore higher-education enrollments in AISHE 2023–24. That is all higher education, not annual graduates, engineering students, or paying users. Our initial segment is much narrower: technical students approaching internships and entry-level jobs at a few participating campuses. Do not multiply total enrollment by our proposed price and call it TAM. [Official AISHE release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2282525&lang=1&reg=1).

### The specific problem hypothesis

- Students can accumulate learning activity without a clear next practical action.
- A resume records claims but often gives little context on the work, decisions, revisions, and consistency behind them.
- Universities need a manageable way to support practical learning and see what students actually submit—not merely whether they finished content.
- Employers need an efficient way to inspect relevant work, while still assessing authorship and job fit.

These are hypotheses for our target campuses. External research is context, not a substitute for interviewing students, placement teams, and hiring managers.

## 2. The solution: one connected journey

**Choose a direction → complete practical work → attach evidence → practise explaining decisions → get feedback → curate a Career Card → share with employers when hiring support exists.**

The last step is planned. The current prototype demonstrates the preceding building blocks; it does not yet provide an end-to-end recruiter marketplace.

### Student value

- A clearer answer to “What should I do next?”
- Weekly and biweekly opportunities to build, debug, and deliver something concrete.
- Interview practice that includes explaining an approach, not only writing an answer.
- A place to show selected recorded accomplishments and activity insights.
- Peer circles for a shared goal, useful feedback, and accountability.

### University value proposition to test

- Help shift enrichment programs from certificate collection toward practical deliverables.
- Run focused cohorts around relevant task briefs and visible progress.
- Give faculty and placement teams a basis for identifying support needs.
- Eventually offer cohort reporting and mentor workflows; these institutional tools are not yet a complete product.

### Employer value proposition to test

- Review selected project evidence and explanations before relying on a skill list alone.
- Understand the context and limitations of an activity signal.
- Eventually shortlist consenting candidates and pay for successful hiring.
- This is a proposed workflow, not an operational hiring channel today.

## 3. Current feature inventory and claim boundaries

“Present” means implemented in the inspected working tree, not production-certified. The tree includes ongoing, uncommitted work. This review is a code-based feature inventory, not a fresh end-to-end acceptance test of every screen.

| Feature | What the prototype contains | What to say carefully |
| --- | --- | --- |
| Home | Summaries of readiness, community, and career activity | Entry point, not the core differentiation |
| Career direction planner | Goal intake, time/constraint inputs, visual milestones, feasibility and evidence context | Limited supported roles; not guaranteed salary, job timing, or comprehensive live job-market coverage |
| Tasks | Weekly/biweekly task library; short cards; details, join, submission; clone/API/debug-style briefs | Current delivery checks are structural, not independent assessment of code quality |
| Task evidence | Repository URL, pinned commit, deployment or report link, demo video link, file manifest, reflection | Submission code is not automatically cloned or executed in a secure grading sandbox |
| Peer feedback | Public submission gallery and structured feedback; substantive reviews gate subsequent participation | Feedback is not a certification; demo completions are private illustrative records |
| Career Card | Selected delivered work, milestones, activity summaries and feedback, with provenance labels | A practical evidence portfolio—not universally accepted as a resume replacement, and not all evidence is verified |
| Career Card workshop | Pick from recorded achievements; drag/drop, reorder, hide and restore entries/segments | No arbitrary achievement creation; layout currently saves in the current browser, not as a cross-device synced portfolio |
| Placement Readiness | Evidence-informed score, dimensions, history, confidence and next actions | A heuristic guidance signal, not the probability of getting hired; separate from the Career Card |
| Interview practice | Role/topic/company-round flows, spoken interaction, coding/DSA mode, reports and follow-up | AI feedback is guidance; latency and evaluation quality still need real-user testing |
| LeetCode review | Connected public practice information and aggregate insights; LeetCode/DSA interview mode | Solved count is not job competence, and a public handle does not itself prove ownership |
| GitHub review | Public activity and repository-related signals, bounded contribution insights | Public events are incomplete; activity counts are not code quality or proof of authorship |
| Circles | Public/private circles, motto, eligibility conditions, invites, membership and collaboration | Eligibility is a rule match, not a universal assessment of student ability |
| Circle discovery | Intent/motto search; optional vector integration and a local relevance fallback | Do not promise the remote vector service is configured or available without checking it |
| Community feed | Posts, comments, likes, saved posts and moderation/reporting flows | Sample posts are demo content, not organic community traction |
| Resume analysis | Resume-review workflow and improvement feedback | Supporting tool; not the main proof-of-work proposition |
| Hiring | Read-only future preview and local interest capture | Recruiter discovery, applications, paid hiring and billing are not implemented |
| Events/hackathons | Future product direction | Do not present them as operating products or signed university programs |

### Implementation references

- Navigation and Career hub: [routes](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/config/routes.ts>), [Career page](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/pages/CareerPage.tsx>).
- Direction and interviews: [direction planner](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/components/CareerDirectionPlanner.tsx>), [interview workspace](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/features/career/InterviewPracticeDashboard.tsx>).
- Tasks and verification limits: [task hub](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/features/missions/CareerMissionHub.tsx>), [submission verification](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/backend/career/mission_verification.py>).
- Evidence portfolio: [Career Card overlay](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/features/missions/CareerProofOverlay.tsx>), [workshop](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/features/missions/ProofWorkshop.tsx>).
- Supporting product and future boundary: [Readiness](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/pages/ReadinessPage.tsx>), [Community](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/pages/CommunityPage.tsx>), [Hiring preview](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/frontend/src/pages/HiringPage.tsx>).

## 4. What is differentiated—and what is not yet defensible?

The proposed wedge is **repeatable practical work connected to recorded progress, explanation and a student-curated evidence portfolio, distributed through affordable campus cohorts.**

It is not “we have every feature in one app.” Superset already advertises placement workflows, assessments, AI interview preparation, readiness views and other campus features. Forage already offers students free job simulations funded by employer participation. We must compete on the quality and usefulness of our particular workflow, not claim that practical learning or employer-funded access is new. [Superset university product](https://joinsuperset.com/university.html), [Forage's model](https://www.theforage.com/about).

### What could become valuable over time

- Role-specific task briefs and review rubrics co-designed with faculty and employers.
- A longitudinal record of a student's work, revisions and ability to explain decisions.
- Trusted, consent-based evidence that saves hiring teams time when reviewing candidates.
- Repeatable campus delivery and renewal, supported by measurable student participation.

These are potential advantages, not an existing moat. More dashboards, scraped counts, or generated roadmaps alone do not create defensibility.

## 5. Revenue: choose a primary buyer, preserve an affordable student path

### Recommended sequence

1. **University-sponsored access first.** Sell a practical-learning cohort program, not just a login. Initially deliver support and simple cohort summaries manually; productize institutional workflows after validating demand.
2. **Optional individual student plans.** For students outside participating campuses. Keep a useful free entry tier; cap expensive AI usage. Sponsored students should not pay twice for the same included access.
3. **Employer-paid hiring when the hiring workflow is ready.** Charge for successful hires under an explicit contract, not for selling student data or allowing paid ranking of candidates.

### Proposed prices—not current pricing or validated willingness to pay

- University: **₹600 per licensed student per year** as an initial price hypothesis. At 1,000 paid seats, that is **₹6 lakh annual subscription revenue per campus**. Test against actual support and delivery costs before offering it.
- Individual: **₹999 per year** as an alternative price hypothesis, with defined usage limits. Student interviews must test affordability and willingness to pay.
- Employer: **₹10,000 per confirmed hire** as a price hypothesis. Define joining, replacement/refund obligations, attribution, payment timing and retention conditions before selling.

The amounts are founder modelling assumptions, not competitor benchmarks, commitments, forecasts or evidence that buyers will agree. Billing and employer hiring support still need to be built.

### Illustrative annual revenue scenario

- 10 paying universities × 1,000 licensed seats × ₹600 = **₹60 lakh in annual subscription revenue**.
- 100 billed hires × ₹10,000 = **₹10 lakh in transaction revenue**.
- Combined = **₹70 lakh gross annual revenue**, assuming both streams materialize in the same year.

This is arithmetic at a hypothetical scale—not traction, a first-year promise, or profit. Do not call all ₹70 lakh ARR: hiring fees are variable transactions, not subscriptions. An individual-plan alternative would yield ₹9.99 lakh from 1,000 paying students annually; do not add it to sponsored seats unless the paying users are genuinely distinct.

Costs still to measure: AI inference and transcription, hosting/storage, task design, human review, mentoring/support, campus sales and onboarding, payment processing, refunds, privacy/security operations and hiring delivery. Model gross margin and cash collection after these inputs are observed. Free access cannot mean unlimited expensive AI or unlimited human mentoring.

## 6. Launch and validation direction

Propose an **eight-week pilot with two universities, 200 students total and five hiring teams**. These are recruitment targets, not existing partners or signups. Begin with one supported role and a small set of high-quality tasks. A focused cohort is useful even before a hiring marketplace has liquidity.

Measure:

- Activation: invited students who choose a direction and join a first task.
- Delivery: meaningful completed submissions, reviewed against a clear rubric—not just uploaded links.
- Retention: students continuing practical work by week four, with the eligible cohort denominator stated.
- Learning: change on comparable baseline/follow-up tasks; separate practice effects from genuine improvement.
- Employer usefulness: evidence-review time and shortlist decisions versus their normal process on comparable candidates.
- Commercial demand: a paid pilot or explicit renewal decision from the university; actual employer willingness to pay.

Do not promise placement uplift before there are enough students, sufficient follow-up, and a credible comparison. A pilot should also document support workload, AI cost per active student, and consent/privacy concerns.

## 7. Demo account and demonstration rules

Use the prepared local demo account: **jackivbuilds@gmail.com**. Keep credentials out of presentation materials and do not expose the login screen during the timed pitch.

The seeded journey includes interview improvement and a setback, resume revisions, two illustrative task completions, an active task, roadmap milestones, community activity and circles. GitHub and LeetCode public signals have separate ownership/verification limitations. Do not assert a particular readiness score or activity count on stage without checking the screen immediately beforehand.

**Required disclosure:** “This account contains illustrative activity to demonstrate the workflow.” The sample history is not proof of product effectiveness, real placements, or active users.

Recommended four-screen demo:

1. Tasks: weekly/biweekly modes; open a joined task and show its delivery requirements.
2. Career Card: open from the account menu; show selected work and aggregate signals. Briefly open the workshop only if its layout is rehearsed.
3. Readiness: show gaps and a next action, not just a score.
4. Community circles: show one clear goal, join conditions and eligibility.

Mention the direction planner, LeetCode interview mode and resume support in speech. Do not try to demonstrate every feature in five minutes.

More account details: [existing demo walkthrough](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/docs/INVESTOR_DEMO_WALKTHROUGH.md>).

## 8. Likely investor questions

### Why not just use GitHub, LeetCode and a resume?

Those tools remain useful. Our hypothesis is that a guided sequence of relevant work, explanations and selected evidence is easier for a student to act on and an employer to inspect than disconnected activity. We must demonstrate that benefit in the pilot, not merely aggregate counts.

### How is this different from Superset or free Forage simulations?

Not by claiming they lack preparation tools. We are testing a focused, recurring work-to-evidence journey for campus cohorts. Universities would pay for delivery, support and actionable cohort outcomes—not access to generic content that exists free elsewhere. If our workflow does not add measurable value, the subscription is not justified.

### Can a student copy a project or generate it with AI?

Yes. Current structural checks cannot prove authorship. Linked commits, explanations, revisions and targeted follow-up can help, but need a designed review process. Add human-reviewed pilot tasks and later controlled assessment/sandbox execution where appropriate. Never call a submission independently verified merely because links were accepted.

### Does a high readiness score mean the student will get hired?

No. It is a guidance heuristic based on available evidence. Keep the evidence and missing-data context visible. Hiring depends on role fit, market conditions and assessment outside this product.

### Who pays if students expect free tools?

The initial payer hypothesis is the university. An individual plan is an alternative, not a requirement for every student. Employer revenue comes later and should not be relied upon to fund the first cohort before employers actually transact.

### Is the Career Card publicly shareable and fully verified today?

Not as a complete recruiter-sharing product. It is a local prototype portfolio with provenance labels and browser-saved layout. Public sharing, consent, permissions, reliable synchronization and employer review workflows are work ahead.

### What traction or partnerships do you have?

State only actual, documented facts. The demo records are illustrative. If there are no signed pilots or paying users, say: “We have built the prototype and are recruiting our first measured pilot.” Do not substitute seed data or informal conversations for traction.

### What are you asking for?

For this version: introductions to two campus decision-makers and five hiring teams, plus support designing the pilot. No funding amount, valuation or equity offer is specified. Add a funding ask only after deciding the budget, milestones and runway it would fund.

## 9. Claims to avoid

- “Guaranteed job,” “guaranteed salary,” or “this score predicts placement.”
- “All work is verified,” “our sandbox grades submissions,” or “we detect all AI-generated work.”
- “No competitors,” “first platform to offer practical learning,” or “the feature bundle is our moat.”
- “Universities already partner with us,” “companies already pay us,” or “these are real student outcomes,” unless independently true and documented.
- “₹70 lakh ARR” for a scenario that includes hiring transactions.
- “Resume replacement accepted by companies.” Say “an evidence-based alternative we want employers to evaluate alongside or instead of claims-only profiles.”

## 10. Decisions to make after rehearsal

- Which role and campus segment can we support well in the first pilot?
- Which campus official owns the budget and what outcome would justify renewal?
- What minimum evidence would make five hiring teams meaningfully change a shortlist?
- Can the proposed pricing sustain task support and capped AI usage?
- Are we asking this audience for pilot access, advice, or investment? Do not deliver three competing asks.

Companion: [five-minute knockout pitch, revised for no Q&A](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/docs/FIVE_MINUTE_INVESTOR_PITCH.md>) and [presentation playbook](<C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview Project/INTERVIEW/docs/KNOCKOUT_PRESENTATION_PLAYBOOK.md>). The shorter stage script uses one campus revenue example; the detailed scenarios above remain preparation material, not extra stage content.
