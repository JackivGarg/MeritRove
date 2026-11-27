# Startup Direction Research Report

**Research snapshot:** 18 September 2026  
**Scope:** Product strategy for a student, university, and early-career hiring platform built around the existing Interviewer prototype.

## Recommendation

The strongest direction is to turn the platform into a place where students build credible evidence of their ability—and use that evidence to get considered for real opportunities.

The interviewer, community, readiness dashboard, and future hackathons can support that purpose. The business becomes clearer when all of them help a student answer:

> What can I actually do, what should I improve next, and who is willing to consider me based on that work?

There is a promising startup direction here. However, the research does **not** support claiming that AI interviews, verified projects, or an all-in-one campus platform are individually unique. Established companies already offer variations of all three.

The opportunity is to serve a specific group better, build trust with employers, and demonstrate an outcome that existing tools are not delivering reliably for that group.

This report draws on public student discussions, official competitor offerings, hiring research, and the current Career and Readiness implementation. Reddit provides useful qualitative signals, not a representative survey; vendor pages establish what companies advertise, not independent proof of their effectiveness. The proposed positioning, pricing, and pilot targets below are hypotheses to validate.

---

## The student problem is broader than interview practice

Several distinct problems appeared in the research. They require different responses, which matters for the product.

| Problem | Evidence from student discussions | Product implication |
|---|---|---|
| “I don’t know what to prioritise.” | A student approaching placements described having projects and some DSA preparation but uncertainty about fundamentals, suitable projects, and off-campus applications. [Discussion](https://www.reddit.com/r/Btechtards/comments/1suq6xs/placement_prep/) | Give a short, role-specific action plan based on observed gaps and available time. |
| “I keep preparing but cannot get considered.” | An unplaced-graduate discussion repeatedly distinguished getting an interview call from passing an interview. [Discussion](https://www.reddit.com/r/developersIndia/comments/1omqeh4/unplaced_2025_graduates_what_are_you_doing_to_get/) | Preparation needs a credible route to employer review. Another practice tool alone leaves this problem unresolved. |
| “I don’t know where my job search is failing.” | One graduate reported 800+ applications, 40+ assessments, eight final rounds, and no offer despite substantial practice and certifications. These are self-reported figures. [Discussion](https://www.reddit.com/r/developersIndia/comments/1u946x4/2026_cse_graduate_seeking_feedback_on_my_job/) | Diagnose the stage where progress stops; don’t prescribe more DSA to everyone. |
| “I cannot find a reliable team.” | Students described difficulty finding teammates outside existing friend groups, and problems with collaboration even when teammates had technical skills. [Finding teammates](https://www.reddit.com/r/Btechtards/comments/1nal3w7), [teamwork experience](https://www.reddit.com/r/Btechtards/comments/1gxyjsv) | Community can organise small working groups with clear roles and commitments. |
| “Assignments take my time and nobody responds.” | Candidates described substantial take-home work followed by silence. These accounts are unverified, but the frustration is explicit. [Discussion](https://www.reddit.com/r/developersIndia/comments/1cw5org) | Limit assessment burden, make evidence reusable, and require response commitments from participating employers. |
| “Hackathons don’t necessarily help me progress.” | A discussion questioning hackathon value included concerns about repetitive projects and the relationship between presentation, winning, and learning. [Discussion](https://www.reddit.com/r/Btechtards/comments/1rndrte/gave_up_on_hackathons/) | Measure what participants build, understand, and continue improving after an event—not just registrations and winners. |

An especially revealing comment in the unplaced-graduate thread was:

> “Getting invited to interview is 10x harder than the interview itself.”  
> — [Reddit commenter](https://www.reddit.com/r/developersIndia/comments/1omqeh4/unplaced_2025_graduates_what_are_you_doing_to_get/)

That is a person’s experience, not a measured ratio. But it identifies a gap the current interviewer cannot close on its own.

Employers describe the other side of this problem. In a recent developer discussion, a commenter involved in recruiting described having very few openings, limited tolerance for a poor hire, and difficulty reviewing the volume of applications. Again, this is anecdotal evidence—not proof that every company behaves this way. [Discussion](https://www.reddit.com/r/developersIndia/comments/1w7etdt/software_jobs_for_freshers_are_doomed_at_this/)

Broader research supports investigating this disconnect. HackerRank’s 2025 report surveyed 13,732 people across 102 countries and analysed its platform data. It reported that 74% of developers struggled to find jobs, while 78% of surveyed technology leaders struggled to find skilled candidates; 66% of developers preferred practical coding challenges. These are global, vendor-associated findings, not estimates specifically for Indian university students. [HackerRank report](https://www.hackerrank.com/reports/developer-skills-report-2025)

The opportunity lies at the intersection of three needs:

- Students need direction and a fair chance to demonstrate ability.
- Employers need useful evidence they can review quickly.
- Universities need to know which interventions actually help students progress.

A community feed or score dashboard becomes valuable when it helps connect those needs.

---

## The competitive market is more crowded than the original vision suggests

This is the most important correction to make before investing heavily in new features.

| Platform | What it currently advertises | What this means for differentiation |
|---|---|---|
| **Superset** | Placement management, AI mock interviews, cohort learning, readiness insights, resume analysis, events, and hackathons. [Source](https://joinsuperset.com/university.html) | Almost the entire high-level feature list already exists together elsewhere. |
| **Unstop** | Competitions, assessments, campus recruitment, and candidate reports combining submissions and past performance. [Source](https://unstop.com/blog/unstop-campus-hiring-platform) | “Compete, get assessed, get hired” is an established proposition. |
| **HackerRank** | Interviews inside repositories, AI-assisted development, and records of code changes and reasoning. [Source](https://www.hackerrank.com/products/interview) | Practical coding plus AI-aware assessment is not an untouched category. |
| **Forage** | Free, self-paced job simulations developed with employers. [Source](https://www.theforage.com/) | Free access and realistic work experience already have strong competitors. |
| **Crio** | Project-based developer training, assessed portfolios, and employer access to graduates; its recruiting page advertises ₹0 hiring fees. [Source](https://www.crio.do/recruit/) | Both the learning model and employer proposition face competition—including free sourcing alternatives. |
| **Peerlist** | Professional profiles showcasing work, project launches, community, and jobs. [Source](https://peerlist.io/) | A developer portfolio plus social community is not enough to distinguish the product. |
| **Devfolio** | Hackathons, teams, and project records linked to profiles. [Source](https://guide.devfolio.co/docs/guide/Projects) | A hackathon-to-portfolio connection is already established. |
| **ProoV** | Project-specific grading, scorecards, and public verification pages. [Source](https://projectstudy.in/) | Even “verified proof of skills” is already being marketed directly. |
| **Parker Dewey / Riipen** | Short work projects connecting learners and employers, including paid programmes. [Parker Dewey](https://www.parkerdewey.com/companies), [Riipen](https://www.riipen.com/levelup) | Real-work pathways are viable models to study, but they are not globally new. |

These products do not make the startup impossible. They make **focus** necessary.

Avoid a positioning statement like:

> “We have AI interviews, resumes, community, events, hackathons, and hiring.”

That describes a collection of features. It does not explain why a student will keep returning or why a company will pay.

A stronger starting proposition would be:

> **“We help students from overlooked campuses turn their existing projects into assessed evidence, improve the gaps, and get reviewed by participating employers.”**

The meaningful promise is the connection between improvement, evidence, and actual consideration.

Employer participation is still unproven. That is the first commercial risk to test.

---

## Start with one specific student group and one hiring problem

For the initial product, choose:

- Third- and fourth-year students who already know basic programming.
- One or two campuses where the cohort can be recruited and supported directly.
- One role family, such as junior backend or full-stack development.
- Small software companies with actual internship or junior hiring needs.
- An eight-week programme built around improving and demonstrating work.

Choose the initial stack with the first employers. Do not assume that whichever stack students currently use is what those employers need.

This group is a reasonable starting point because the existing interviewer and coding flows are already relevant, and the students have enough foundation to produce assessable work.

Beginners can still use the community and introductory practice. But serving absolute beginners, advanced competitive programmers, designers, analysts, and employers simultaneously would create several different products.

| Direction | Why it is attractive | Main weakness | Judgement |
|---|---|---|---|
| General AI career coach | Easy to connect to the current product | Difficult to distinguish; students have many substitutes | Supporting feature |
| Full university placement system | Clear institutional workflow | Broad scope, established competitors, procurement burden | Avoid as the initial business |
| Hackathon discovery and team matching | Visible student frustration | Employer revenue is indirect; requires participation density | Useful community feature |
| Project improvement, assessment, and employer review | Connects the existing interviewer to a concrete outcome | Requires careful assessment and real employer relationships | **Best initial hypothesis** |
| Campus problems solved by student teams | Creates authentic users and useful projects | Needs project owners and ongoing maintenance | Strong source of projects for the chosen direction |

The last two can reinforce each other. For example, a campus club or department supplies a bounded problem; students build a solution; the platform records and assesses the work; employers review relevant evidence.

---

## The distinctive experience: bring your project, improve it, then demonstrate that you understand it

Consider a student who has built a basic placement portal.

Today, the product might review the resume and ask general interview questions. A more valuable experience would be:

1. The student connects the repository or submits a specific project version.
2. They explain what they personally contributed and where they used AI or tutorials.
3. The platform identifies a few role-relevant gaps.
4. The student completes one focused improvement.
5. The interviewer asks questions grounded in that version of the project.
6. A small change request tests whether the student can adapt the work.
7. The student receives an evidence report and a clear next action.
8. With permission, a participating employer reviews the relevant evidence.

For that placement portal, the improvement might be adding ownership checks to an API. The discussion could ask:

> “What prevents one student from reading another student’s application?”

The change request could be:

> “A placement coordinator now needs limited access to multiple applications. Show how you would extend the permissions without exposing everything.”

This reveals more than whether the student recognises the phrase “role-based access control.” It also makes excellent use of the interviewer already built.

Four particularly valuable implementations to explore:

### Project improvement missions

Help students improve an existing project through bounded tasks: add tests, fix a bug, handle invalid input, explain a database decision, or make a feature accessible. Students should not need to start another generic project every time they want progress.

### Project-specific defence interviews

Ask students to explain decisions, reproduce a bug, and discuss alternatives using their submitted work as context. Cite the relevant file or artifact in the feedback.

### A second attempt after feedback

Give a related but different task after the student has practised. Record what changed between attempts. This offers evidence of improvement without pretending to measure a person’s permanent “learning ability.”

### Reusable evidence reports

Let students use the resulting report across participating opportunities, subject to each employer’s acceptance. A company may still require its own assessment; portability has to be earned through employer trust.

Work samples have a substantial history in assessment. The US Office of Personnel Management describes their value when tasks reflect the job, but also notes their development and administration costs—and cautions against testing entry-level applicants on competencies the employer intends to teach after hiring. Tasks therefore need to match realistic junior expectations. [OPM guidance](https://www.opm.gov/policy-data-oversight/assessment-and-selection/other-assessment-methods/work-samples-and-simulations/)

None of these techniques proves authorship perfectly. Together, they can provide stronger, more inspectable evidence than a project link alone.

---

## The Career tab should become the place where a student decides what to do next

The current [Career page](../frontend/src/pages/CareerPage.tsx) mainly presents interview modes, resume tools, reports, target roles, and recent activity.

That is a useful tool directory. The next evolution should organise those tools around a student’s current objective.

A proposed Career dashboard could contain these six areas:

| Area | What the student sees | What it helps them do |
|---|---|---|
| **My target** | Chosen role, timeframe, weekly availability, location constraints | Keep preparation focused |
| **Next useful action** | One task, its estimated effort, and the evidence behind the recommendation | Start immediately |
| **My evidence** | Projects, demonstrated capabilities, reviewed attempts, missing evidence | Understand what they can credibly show |
| **Current sprint** | A short project improvement with milestones and review status | Finish meaningful work |
| **My opportunities** | Suitable openings, eligibility, application stage, response status | Move from preparation to applications |
| **My support** | Assigned peer group, upcoming review, relevant alumni clinic | Get help at the point of need |

An illustrative dashboard message would be:

> **Target: Backend internship**  
> You demonstrated basic API implementation in your project review. Error handling is still untested.  
> **Next action:** Add three failure-case tests, then complete a ten-minute explanation.  
> **Estimated effort:** 45–60 minutes.  
> **Why this matters:** Error handling is included in the rubric for your selected role.

Every recommendation should answer “why this?” and “what changes when I finish?”

If there is no useful evidence yet, show a short diagnostic—not a long generated roadmap.

If the student is already getting interviews but failing later rounds, the dashboard should prioritise interview debriefs and targeted practice. If they receive no responses, it should examine targeting, eligibility, evidence presentation, and application channels.

A simple application funnel would help:

`Applied → Reviewed → Assessment → Interview → Offer`

Initially, students can update this manually. Label self-reported outcomes accordingly. There is no need to build inbox access or automated job applications to make it useful.

Existing interview modes would remain accessible under a practice area. They would also launch directly from an action: “Practise explaining this design decision,” for example.

---

## Readiness should become role-specific and supported by visible evidence

The current [readiness calculation](../backend/readiness/service.py) combines resume, communication, technical, DSA, behavioural, and practice-consistency scores using fixed weights. Its confidence labels depend on evidence counts and source types.

That can support practice tracking. But the calculation is not, by itself, evidence that a student is likely to be hired.

For the next version, separate three things:

| Measure | Meaning | Where it belongs |
|---|---|---|
| **Practice progress** | What the student has done and improved | Private learning dashboard |
| **Demonstrated capability** | What a particular task or review showed | Evidence report |
| **Opportunity fit** | How that evidence and the student’s constraints relate to a particular role | Opportunity view |

A student could be strong at backend implementation, still developing SQL reasoning, and have no reviewed teamwork evidence. That is more useful than a single “78% placement ready” result.

Use statuses such as:

- Not assessed.
- Practised with guidance.
- Demonstrated in a task.
- Reviewed by a person.
- Demonstrated again on a different task.

Each status should link to the relevant evidence, date, assessment conditions, and rubric.

“Not assessed” must remain different from “weak.”

Keep practice consistency separate from employer-facing capability. A student’s ability to log in frequently is not the same thing as their ability to do the job.

Likewise, communication assessment should focus on understandable explanations, clarification, and reasoning. Avoid treating accent, presentation confidence, or fluent English as a general measure of technical competence.

---

## Community should become a working environment that supports the journey

The strongest reason for students to return may be an unfinished task, a useful review, or a dependable group.

Build around small, purposeful interactions:

- “Review my API error handling.”
- “I need someone to test this feature.”
- “Our team needs a frontend contributor for two weeks.”
- “Explain this database decision with me before my interview.”
- “An alumnus is reviewing five projects on Saturday.”

A practical group format could be four to six students working toward the same role, with a weekly demonstration and structured peer feedback.

Match people initially using availability, interests, experience, and the work they want to do. A simple signup and manual matching process is enough to learn whether the groups are useful.

Peer feedback should help learning. It should not automatically become employer-verified evidence.

For alumni, offer bounded roles:

- A 30-minute project clinic.
- Review three short evidence reports.
- Explain one realistic engineering decision.
- Supply a small assessment brief.
- Introduce a hiring manager when there is a relevant opening.

A large alumni talk can attract students. A small clinic that helps them finish a project may produce more measurable value per participant. That is a hypothesis worth comparing in the pilot.

---

## Universities should buy a programme that helps them act on student needs

“Promoting coding culture” is a good mission, but a university buyer needs to see what they are purchasing and how they will evaluate it.

The initial university offering could be:

> “An eight-week practical development programme for a defined cohort, with project reviews, targeted support, and a report on demonstrated progress.”

The university dashboard should answer operational questions:

| Question | Useful information | Action it enables |
|---|---|---|
| Who has not started? | Onboarding and first-task completion | Contact students who need help getting started |
| Where are students getting stuck? | Repeated gaps in a specific rubric | Arrange a focused clinic |
| Which students have demonstrated relevant capabilities? | Role-specific evidence coverage | Invite them to suitable employer reviews |
| Did a workshop help? | Performance on a comparable follow-up task | Improve or discontinue the intervention |
| What happened after the programme? | Reviews, interviews, offers, and known outcomes | Evaluate the programme honestly |

Start with aggregate views and appropriate permissions. Private practice failures should not automatically become information available to every faculty member or recruiter.

A useful project source would be a **campus problem programme**: approved, bounded problems from clubs, departments, labs, or student services.

Examples include accessible club websites, event registration, equipment booking, or analysis of an approved non-sensitive dataset.

These projects can supply real users and feedback. They also need clear ownership, a responsible project owner, and a maintenance plan. Students should not become an unpaid support department.

When hackathons are eventually added, extend them into a longer cycle:

`Preparation → Team formation → Build → Individual demonstration → Improvement → Employer review`

A hackathon could therefore be one entry point into the programme. Winning would be separate from whether a participant has useful evidence to show.

---

## Companies should receive a small, relevant shortlist they can understand quickly

“Better candidates” is too vague to sell or verify.

A concrete offer would be:

> “For this junior role, we will provide a small shortlist with relevant work, assessed explanations, availability, and visible limitations.”

Each candidate report should let the reviewer inspect:

- The role criteria being assessed.
- A concise description of the candidate’s contribution.
- Links to the relevant artifact or code change.
- What was demonstrated and what remains uncertain.
- How AI or other assistance was allowed.
- A short explanation excerpt where useful.
- Availability, location, and compensation expectations.
- The reviewer’s decision and next step.

The aim should be an initial review in a few minutes. Test that with hiring managers; do not assume a longer report creates more trust.

For the first partners, obtain concrete commitments before inviting a large cohort:

- A real opening or clearly labelled exploratory programme.
- A named person responsible for reviews.
- Agreed junior-level criteria.
- A limited number of candidate reviews.
- A response date.
- A reason when a candidate is not progressed.

You can promise to operate the review process. You cannot promise interviews or jobs unless the employer has explicitly committed to them—and even then, describe the commitment precisely.

Research from the Burning Glass Institute and Harvard Business School found that announcements about skills-based hiring often did not lead to sustained changes in hiring behaviour. Although this research concerns degree requirements and is not specific to Indian campus hiring, it is a useful warning: employers saying they like the idea is weaker evidence than employers changing an actual decision. [Research](https://www.burningglassinstitute.org/research/skills-based-hiring-2024)

The first commercial milestone is an employer using the evidence, finding it useful, and returning.

---

## The X factor: a dependable connection between improvement and consideration

There are five parts to that proposition:

1. Students can start with work they already have.
2. They receive a specific next improvement.
3. They demonstrate understanding through a task and discussion.
4. They control a reusable record of what was assessed.
5. Participating employers give a documented response.

Each part has precedents. The potential advantage is delivering the whole experience reliably for a focused campus community.

Over time, defensible assets could include:

- Employer relationships that produce repeated opportunities.
- Assessment briefs refined with those employers.
- Reviewers who apply the rubrics consistently.
- Campus programmes with reliable participation.
- Evidence about which assessments help hiring decisions.
- A reputation for respecting student time and providing responses.

A new dashboard or prompt is easy to copy. Consistent programme delivery and employer trust take longer.

Test whether the evidence improves decisions beyond the CV. If employers make the same decisions in the same time without it, the advantage has not yet been created.

---

## Students can remain free, but expensive support needs an explicit funding source

Make the basic student account free:

- Community participation.
- A role profile and action plan.
- Access to project briefs and selected learning resources.
- Storage and sharing of their evidence.
- Opportunity applications.
- A modest allowance of automated practice.

Human reviews, extensive voice interviews, managed programmes, and custom employer assessments have real costs. Those can be sponsored by a university, employer, or programme funder.

Forage provides a precedent for free student access within an employer-connected model. Riipen’s Level UP programme illustrates another approach: funded work-integrated learning, with student stipends supported by a specific government programme. Neither establishes that identical funding is available in India. [Forage](https://www.theforage.com/about), [Riipen funding model](https://www.riipen.com/levelup)

Test these revenue options in this order:

| Payer | Initial product | Pricing experiment—not validated market pricing |
|---|---|---|
| University or programme sponsor | Managed eight-week cohort with defined support and reporting | Test approximately ₹50,000–₹75,000 for 100 active students |
| Employer | A bounded hiring pilot with role setup, evidence review, and a small shortlist | Test approximately ₹15,000–₹30,000 per campaign |
| University, after a successful pilot | Repeat programmes and institution reporting with capped service usage | Design an annual package from measured delivery costs |
| Sponsor, later | A clearly labelled challenge or development programme | Price according to delivery obligations and student benefits |
| Student, optionally later | Extra convenience or additional coaching | Keep applications and baseline opportunity access free |

The first two prices are hypotheses. Colleges may lack budget; employers may prefer existing free channels. Their willingness to pay must be tested.

Because there is already a university entry point, initially try to fund a cohort through the institution or a sponsor. Recruit a few employers to validate the review process. After the first successful cycle, test paid employer campaigns.

Avoid making voluntary alumni labour essential to the economics. Include its replacement cost even if people initially volunteer.

Here is an illustrative eight-week budget:

| Item | Explicit assumption | Cost |
|---|---|---:|
| Automated practice | 200 short sessions at an assumed ₹15 average variable cost | ₹3,000 |
| Human assessment | 50 reports × 20 minutes × ₹600/hour | ₹10,000 |
| Shared infrastructure allocation | ₹3,000/month for two months | ₹6,000 |
| Programme operations | 50 hours × ₹400/hour | ₹20,000 |
| Contingency | 20% of the above | ₹7,800 |
| **Total** | **100 active students; 50 human-reviewed reports** | **₹46,800** |

These are planning assumptions, **not vendor quotes or measurements of the current app**. They exclude engineering, acquisition, taxes, student stipends, and in-person events. Benchmark actual interview usage before promising allowances.

At ₹60,000 revenue, this leaves ₹13,200 before those excluded expenses. That is a narrow contribution, not a strong software margin.

The lesson is that reviewer time, support, and operations deserve as much attention as model pricing. A one-time company or college payment cannot subsidise unlimited usage indefinitely.

Also distinguish 1,000 registrations from 1,000 active interview users. Budget the actual workload: sessions, duration, assessments, and human reviews.

---

## Trust needs to be designed into the assessment, not added as a badge

A public “verified” label should specify what was verified.

For example:

> “The student explained the listed changes and completed the follow-up task under these conditions, using rubric version 2.”

That is more defensible than “verified developer.”

Use the following principles:

- Publish understandable evaluation criteria.
- Preserve the assessed artifact version.
- Identify automated feedback separately from human review.
- Record whether assistance was allowed.
- Evaluate individual contribution within team projects.
- Offer correction and appeal for materially wrong feedback.
- Keep private practice separate from explicitly shared assessment.
- Show assessment dates and relevant limitations.
- Let students revoke future access to shared reports.
- Avoid personality or honesty claims derived from voice, appearance, or behaviour.

For AI-assisted development, assess whether the student can explain, test, and modify the output. A student using AI competently should not automatically be penalised.

For students with limited equipment or connectivity, provide text alternatives and asynchronous options where the task permits. Accessibility should be part of the programme design.

Avoid asking hundreds of applicants to complete bespoke unpaid work. Use short reusable simulations for assessment. If a company needs a commercially useful deliverable, structure that separately with explicit payment and ownership terms.

That distinction directly addresses the take-home-assignment frustration found in the student research.

---

## The first 90 days should validate the business while using the existing prototype

Work in four stages.

| Period | Work | Evidence required before expanding |
|---|---|---|
| **Days 1–14** | Interview roughly 20 students, five placement/department representatives, and ten hiring managers. Show a manually prepared evidence report. Select one role family. | Several employers agree to review real candidates against agreed criteria; a campus owner agrees to run the programme. |
| **Days 15–30** | Run a concierge pilot with 20–30 students. Use existing interviews, submitted repositories, and manual reviews. | Students understand the task, complete useful work, and find the feedback actionable. Employers actually inspect the reports. |
| **Days 31–60** | Build the smallest repeated workflow: project submission, grounded interview, evidence report, next action, and review tracking. Expand toward 100 students. | Delivery becomes more consistent; assessment disagreements and reviewer time are measurable. |
| **Days 61–90** | Complete employer reviews, track outcomes, and offer the next paid cohort or campaign. | At least some buyers pay or renew, and students continue beyond their first required activity. |

Interview questions should focus on real behaviour.

Ask students to walk through their last application, the last project they abandoned, and the last feedback they received. Ask placement staff how they currently identify students who need support and who controls the relevant budget. Ask employers to show an anonymised example of what made a recent junior applicant worth interviewing.

“Would you use this?” is a weak question. “Will you review these five reports next Thursday?” creates a testable commitment.

Before running the pilot, define provisional success and failure thresholds. For example:

| Metric | Initial pilot target |
|---|---|
| First assessed submission | At least 60 of 100 enrolled students |
| Follow-up improvement | At least half of first-submitters complete a second meaningful task |
| Employer participation | Three employers complete their promised reviews |
| Employer repeat intent | At least two request another shortlist or programme |
| Commercial validation | At least one paid continuation |
| Review efficiency | Measure minutes per candidate and compare with the employer’s normal process |
| Student benefit | Track interviews and offers, with clear denominators and attribution limits |

These are management targets, not industry benchmarks.

For assessment quality, have two reviewers independently score a sample of work. Investigate disagreements before publishing confident ratings.

For employer value, conduct a small controlled review exercise comparing CV-only information with CV plus evidence. Measure decision time and usefulness. A small pilot can reveal problems, but it will not establish scientific validity or prove improved placement rates.

If students complete work but employers ignore it, revise the employer proposition. If employers like reports but students abandon the tasks, shorten the workload or improve support. If colleges buy only for compulsory attendance and students gain little, the outcome is an administration product rather than the intended career product.

---

## The necessary product build is smaller than the full vision

The first implementation should centre on five capabilities:

| Capability | What to add to the existing prototype |
|---|---|
| Role-specific guidance | A selected role, a reviewed rubric, and a small number of actionable gaps |
| Project evidence | Artifact submission, version, contribution statement, and assessment status |
| Grounded interviews | Questions and feedback tied to the submitted project and relevant criteria |
| Shareable assessment | A consent-controlled report showing evidence, conditions, and limitations |
| Programme operations | Cohort membership, reviewer assignment, progress, and employer response tracking |

The existing profile, interviewer, report history, community, and readiness snapshots are useful foundations.

The main structural change is to connect a report to:

`Student → Target role → Artifact version → Assessment criteria → Observed evidence → Next action`

Scores would become derived summaries of those records.

The first employer experience can be a secure report link and a simple decision form. The first university experience can be a basic cohort view and export. There is no need to build a full recruitment system to discover whether those workflows are useful.

Defer a custom cloud coding environment, large job crawler, advanced recommendation model, dedicated livestreaming system, and full hackathon organiser suite until the pilot identifies a need.

For the first project assessments, submitted repositories and controlled demonstrations can be enough. Running arbitrary student code introduces a separate infrastructure problem that can be added deliberately later.

---

## Risks and what the pilot must reveal early

The most serious risk is producing another credential employers do not value. Address that by designing the evidence with employers and observing actual decisions.

The second is becoming an expensive manual training service. Address that by tracking reviewer and support time, standardising the repeatable work, and pricing managed services honestly.

The third is relying on a few enthusiastic students while assuming the whole university will behave similarly. Recruit students with different starting points, record who drops out, and investigate why.

The fourth is confusing preparation with opportunity creation. Better preparation cannot create vacancies, remove every eligibility restriction, or guarantee a job. The employer side must have its own acquisition effort.

The fifth is promising “all students” too early. A broad mission can begin with a narrow programme. Expand to data analysis, design, other disciplines, and earlier-year students when appropriate rubrics, reviewers, and opportunities are available.

A useful India-specific reminder comes from Mercer’s 2025 Graduate Skill Index: it reports assessment data from more than one million students across 2,700+ campuses and an overall employability figure of 42.6% within its framework. That indicates the scale of assessment and preparation concerns, but it should not be interpreted as a universal verdict on Indian graduates—or used to tell individual students that they are unemployable. [Mercer report](https://www.mercer.com/insights/talent-and-transformation/talent-assessment/indias-graduate-skill-index-2025/)

The product should help students produce better evidence and make progress without turning uncertainty into a discouraging label.

---

## Recommended next move

Create **one eight-week “project to interview” programme**, centred on one role and supported by a small set of employers.

The first version should make these promises:

> **Students:** Improve a project, understand your gaps, and leave with evidence you can show.

> **Universities:** See where students need help and what changed after support.

> **Companies:** Review relevant work and reasoning before committing substantial interview time.

For the Career tab, build the next-action and project-evidence workflow first. For Community, organise peer support and review clinics around it. For future hackathons, make them feed into the same improvement and assessment journey.

The startup opportunity is in making demonstrated ability lead to a real, accountable next step. The next milestone is a completed programme where students improve, employers act, and a buyer pays to run it again.

## Research source list

### Student and developer discussions

- [Placement preparation discussion, r/Btechtards](https://www.reddit.com/r/Btechtards/comments/1suq6xs/placement_prep/)
- [Unplaced 2025 graduates discussion, r/developersIndia](https://www.reddit.com/r/developersIndia/comments/1omqeh4/unplaced_2025_graduates_what_are_you_doing_to_get/)
- [2026 graduate job-search discussion, r/developersIndia](https://www.reddit.com/r/developersIndia/comments/1u946x4/2026_cse_graduate_seeking_feedback_on_my_job/)
- [Hiring and fresher market discussion, r/developersIndia](https://www.reddit.com/r/developersIndia/comments/1w7etdt/software_jobs_for_freshers_are_doomed_at_this/)
- [Take-home assignment discussion, r/developersIndia](https://www.reddit.com/r/developersIndia/comments/1cw5org)
- [Hackathon value discussion, r/Btechtards](https://www.reddit.com/r/Btechtards/comments/1rndrte/gave_up_on_hackathons/)
- [Hackathon team formation discussion, r/Btechtards](https://www.reddit.com/r/Btechtards/comments/1nal3w7)
- [Hackathon teamwork discussion, r/Btechtards](https://www.reddit.com/r/Btechtards/comments/1gxyjsv)

### Market and assessment research

- [HackerRank 2025 Developer Skills Report](https://www.hackerrank.com/reports/developer-skills-report-2025)
- [Mercer India’s Graduate Skill Index 2025](https://www.mercer.com/insights/talent-and-transformation/talent-assessment/indias-graduate-skill-index-2025/)
- [Burning Glass Institute and Harvard Business School: Skills-Based Hiring](https://www.burningglassinstitute.org/research/skills-based-hiring-2024)
- [US Office of Personnel Management: Work Samples and Simulations](https://www.opm.gov/policy-data-oversight/assessment-and-selection/other-assessment-methods/work-samples-and-simulations/)

### Competitor and adjacent-model sources

- [Superset for Universities](https://joinsuperset.com/university.html)
- [Unstop Campus Hiring Platform](https://unstop.com/blog/unstop-campus-hiring-platform)
- [HackerRank Interview](https://www.hackerrank.com/products/interview)
- [Forage](https://www.theforage.com/)
- [Crio recruiting](https://www.crio.do/recruit/)
- [Peerlist](https://peerlist.io/)
- [Devfolio Projects](https://guide.devfolio.co/docs/guide/Projects)
- [ProoV](https://projectstudy.in/)
- [Parker Dewey for Companies](https://www.parkerdewey.com/companies)
- [Riipen Level UP](https://www.riipen.com/levelup)

