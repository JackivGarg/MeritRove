# MERITrove pitch deck reference

Prepared 11 October 2026 for a five-minute knockout presentation with no Q&A. Team slide added and refined 15 October 2026.

## Deliverables

- Four-slide, 16:9 PowerPoint with the team slide and revenue streams only: [Updated PPTX](../output/MERITrove-streams/MERITrove-Pitch-Ready.pptx).
- [Timed script and live-demo playbook](MERITrove_FIVE_MINUTE_PITCH_SCRIPT.md).

Use the revised local PPTX linked above. The previous Presenton export contains superseded pricing and should not be used for this version.

Present the live demo alongside the solution slide, then return to revenue and team. The closing slide has no “Live demo next” footer.

## Slide structure

### 1. Students learn. Their work stays hard to see.

Left: five numbered problem rows. These consolidate the founder's seven overlapping concerns without dropping interview relevance, invisible effort, hiring expectations, collaboration, guidance or uncertainty about the next step.

Right: two assessment statistics and a small experience-level hiring-activity table. This is external research, separate from the founder's qualitative student context. There is no invented MERITrove student-survey sample or percentage.

### 2. Practical work, with a record to show

The left problem box is identical to slide 1. The matching right-hand table maps each numbered problem to an implemented prototype feature:

| Problem | Response | Intended benefit |
| --- | --- | --- |
| Interviews feel disconnected | Interview practice with role, company and LeetCode modes, plus reports | Practise solving and explaining, then review specific gaps. |
| Effort stays invisible | Career Card | Curate recorded work and aggregate activity insights. |
| Hiring expectations stay unclear | Weekly and biweekly Tasks | Build to a brief with inspectable deliverables. |
| Learning happens alone | Goal-based Circles | Find peers with a relevant purpose and collaboration context. |
| Unclear next step | Direction Planner and Placement Readiness | Connect the goal to milestones and current gaps. |

The footer introduces the proposed university partnership: practical work beyond certificates. It does not claim an existing contract or a complete institutional product.

### 3. Revenue streams

A flowchart splits student access into university-sponsored and individual paths. Employer-paid hiring stays outside that flowchart because it applies to either path.

| Stream | Payer and offering | What requires validation |
| --- | --- | --- |
| University subscriptions | Universities subscribe for a cohort and sponsor student access. | Budget owner, willingness to pay, onboarding and cohort-delivery costs. |
| Individual student plans | Students outside participating campuses subscribe directly. | Affordability, useful free entry tier, included features and AI usage limits. |
| Employer-paid hiring | Employers pay fees for successful hires, independently of either access path. | Recruiter value, consent, attribution, joining and replacement/refund terms. |

The revised revenue slide and its speaker notes contain no prices, revenue projections or financial calculations. These are proposed streams, not current employer payments or existing university contracts. Sponsored students should not pay again for the same included access.

Costs to validate include model inference, transcription, hosting, storage, task design, faculty or human review, student support, sales/onboarding, payment processing and hiring delivery. Unlimited expensive AI is not implicit in the proposed plan. Subscription revenue is not profit. Hiring transaction fees are not subscription ARR.

### 4. Team

The final slide keeps the light theme, places Jackiv in a compact founder block on the left, and lists the other four members vertically on the right in the supplied order. Names and roles are founder-supplied, not inferred credentials:

- Jackiv Garg: Builder & Founder.
- Anushka Dhawan: name only; no specific role supplied.
- Shubhangi: Research & New Ideas.
- Mayank: Feedback & Research.
- Surya Pratap: Feedback & Research.

Keep the closing team introduction brief. Suggested line: “I’m Jackiv Garg, the builder and founder. Our team includes Anushka Dhawan, Shubhangi, Mayank and Surya Pratap, with contributions across research, new ideas and feedback.” The spoken script predates this additional slide and the revised demo placement. Show the demo during the solution portion and shorten a supporting demo stop to stay within five minutes.

## External evidence

Primary source: [HackerRank 2025 Developer Skills Report](https://www.hackerrank.com/reports/developer-skills-report-2025/). [Original PDF](https://pages.hackerrank.com/hubfs/PDFs/HackerRank%202025%20Developer%20Skills%20Report.pdf).

| Slide evidence | Location | Correct interpretation |
| --- | --- | --- |
| 78% report assessment/work mismatch | Insight 5, PDF printed page 30 | Developer respondents' views, not a measured mismatch rate across all interviews. |
| 66% prefer practical challenges | Insight 5, PDF printed page 30 | Assessment preference, not willingness to pay for MERITrove. |
| Entry +7%, junior +9%, senior +19% | Insight 1, hiring recovery section | HackerRank platform hiring activity, 2024 versus 2023. These are not national job-growth, unemployment or placement rates. |

The methodology describes a mixed global sample across 102 countries, collected in Q4 2024 and early 2025. It combines survey responses with proprietary platform observations. These findings are dated context, not a claimed 2026 measurement or an India-only student study. The report contains inconsistent sample-count text in its methodology graphic and paragraph, so the slides deliberately omit an exact respondent total.

The left-column student statements are product hypotheses supplied by the founder. Do not relabel them as findings from a proprietary feedback study without documentation. The hypothetical opening students are a storytelling device, not real testimonials.

## Product reality behind the pitch

The working-tree feature inventory informed the deck. It is a local prototype, not a production certification. This presentation task does not change application features or seed the database.

- Career Direction Planner holds goals, milestones and next actions. Feasibility and salary output are guidance, not guarantees or exhaustive live-market analysis.
- Readiness summarises available evidence and gaps. It is not a validated probability of getting hired.
- Tasks provide short weekly/biweekly briefs, joining, submission requirements and peer feedback. Current checks are structural. A secure code-execution grading sandbox is not provisioned.
- Interview practice exposes predefined, custom, company and DSA/LeetCode modes. Saved reports support feedback review. AI scores and suggestions need real-user validation.
- Career Card and workshop curate recorded achievements. GitHub/LeetCode aggregate signals retain public-snapshot and ownership limitations. Portfolio layout currently saves in the browser, not through a complete cross-device recruiter-sharing workflow.
- Circles support public/private purposes, conditions, invitations and collaboration. Remote semantic search depends on configuration and has a local relevance fallback.
- Resume review supports the journey but is not a separate five-minute demo stop.
- Hiring is a preview. Employer sourcing, hiring transactions, billing and complete institutional administration are planned. Events/hackathons are future scope, not current products.

Relevant implementation paths: `frontend/src/config/routes.ts`, `frontend/src/pages/CareerPage.tsx`, `frontend/src/features/career/InterviewPracticeDashboard.tsx`, `frontend/src/features/missions/CareerMissionHub.tsx`, `frontend/src/features/missions/ProofWorkshop.tsx`, and `backend/career/mission_verification.py`. Additional context lives in `docs/PITCH_FEATURE_REFERENCE.md` and `docs/INVESTOR_DEMO_WALKTHROUGH.md`.

## Theme and delivery notes

- Brand spelling: **MERITrove**, with **Learn. Build. Show.** on every slide.
- Reference: the app's actual light-theme palette, white cards, subtle borders and emerald emphasis. No generic investor-deck dark theme, stock imagery or cover slide.
- Background `#f7f7f4`, paper `#ffffff`, ink `#101111`, muted `#626862`, borders `#deded7`, accent `#0f8c68`.
- Fonts in the PPTX source: [Manrope](https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap) and [Space Grotesk](https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&display=swap), matching the app's typography. Install them if PowerPoint substitutes fonts on your laptop.
- The revision edits the original exported deck locally with the bundled presentation runtime. Research statistics on the problem slide remain unchanged. Revenue labels and notes no longer contain financial numbers, and the calculation banner has been removed.
- Presentation guidance informed the focused edit and preservation of the light-theme layout. The existing native revenue shapes and text remain editable. Desktop PowerPoint behaviour still needs a local check on the presentation laptop.

## Final delivery check for the founder

Open the revised deck in PowerPoint before the event. Confirm four slides, the supplied team names, intact revenue connectors, readable type and no pricing or financial projections on the revenue slide or in its notes. Practise the slide-to-browser switch. Check the demo account's latest contents and choose a readable Career Card view. Present sample history as sample history and keep the closing ask focused on a measured university pilot.
