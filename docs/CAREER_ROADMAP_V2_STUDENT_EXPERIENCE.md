# Career Roadmap v2: what the student experiences after generation

**Date:** 24 September 2026  
**Status:** Supporting experience detail. [The final specification](CAREER_ROADMAP_FINAL_SPEC.md) is the canonical starting point.  
**Scope:** The result screen, market trends, links to existing Career features, progress, and later plan updates.

## The feeling we want

The student should leave the result screen knowing: **“This is my target, these are the requirements that matter, this is what I have already demonstrated, and this is the next thing I can do.”** The screen should feel specific and manageable. Market data explains why a requirement matters; student evidence explains why the task is in *their* plan.

The first view should take seconds to understand. Deeper evidence, assumptions, and market details remain available without occupying the whole first screen. The interface should never imply that a rising posting count guarantees a job or that a low score defines a student.

## 1. The moment the student selects “Build my roadmap”

The request confirms the role or exploration goal, employment type, location, deadline, weekly hours, salary goal if any, and imported evidence. The result uses a completed market snapshot and existing student records. It does not start a job-source collection run while the student waits.

After generation, the page lands at the top of the saved result and says when its market evidence was collected. The student can return later without generating again. If market data is unavailable, the roadmap still uses the role rubric and student evidence; the market and salary cards explain what could not be assessed.

## 2. The result screen, in reading order

The following is a wireframe for an **illustrative scenario**, not measured product or job-market data:

```text
YOUR ROADMAP
Backend internship · Bengaluru · Target: February 2027
8 focused hours/week                           Market snapshot: 24 Sep 2026

Preparation: Achievable with adjustments
Your strongest evidence: DSA practice and one owned project
Your largest proof gap: a tested, documented API project

┌──────────────────────────────────────────────────────────────────────┐
│ FOCUS THIS WEEK                                                     │
│ Add validation and failure-path tests to your API project          │
│ Why: API reliability appears in the target-role requirements,      │
│ and your current project does not demonstrate it yet.              │
│ Done when: tests run, README explains one failure case, and        │
│ a linked repository contains the work.            [Start task]     │
└──────────────────────────────────────────────────────────────────────┘

MARKET PULSE, IN OUR TRACKED SOURCES
14-day average active junior backend postings: 230 vs 200   +15%
Same 34 employer boards · Bengaluru · internship/entry-level
[See how this was calculated]

YOUR FIT TODAY             FEASIBILITY                 ROADMAP
Demonstrated / indicated   Preparation · market data  Foundation → Project proof
/ self-reported / unknown  · salary, each explained   → Interview practice

[Review all milestones]  [Compare another path]  [Edit goal]
```

The order matters: one useful action appears before charts and the full timeline. Every strong claim has a short explanation, and details are available on demand.

### Result sections

1. **Goal header:** selected role, internship/full-time, location, deadline, available hours, and last market snapshot date.
2. **One next action:** the highest-value incomplete milestone, its reason, estimated effort, completion proof, and a button into the relevant feature.
3. **Market pulse:** recent movement in tracked postings and skills for the same role/location/type, with counts and coverage.
4. **Three feasibility cards:** preparation capacity, market-evidence strength, and salary comparison. Each may independently say “limited evidence.”
5. **Evidence map:** what is demonstrated, indicated, self-reported, or not assessed for the target role; each row links to its supporting activity.
6. **Roadmap timeline:** a small sequence of foundation, proof-of-work, and market-test milestones. The student can inspect dependencies, work estimates, and completion conditions.
7. **Other routes:** a later deadline, adjusted weekly hours, nearby role, or a short exploration path, each recalculated rather than merely suggested.
8. **Sources and assumptions:** a compact expandable area containing snapshot date, employer/posting sample, role-rubric version, and planning assumptions.

On mobile, show the goal, next action, and three feasibility summaries before the market chart and full timeline. The same actions remain reachable without horizontal scrolling.

## 3. How market trends should appear

The internal dashboard can show role movement across all monitored CSE tracks. The student sees only the portion relevant to the selected goal, with a way to inspect adjacent tracks when considering alternatives.

### The “backend up 15%” example

The correct student-facing statement for the fictional wireframe above is:

> “The 14-day average of active junior backend postings in our tracked Bengaluru employer sources increased **15%** over the preceding 14 days: **230 versus 200**. This comparison uses the same 34 employer boards and the same internship/entry-level filters.”

Formula: `(230 − 200) / 200 × 100 = 15%`. Each figure is the rounded mean of daily active, deduplicated postings in its 14-day window. This is a change in **tracked active inventory**, not a claim that the entire backend market grew 15%. A two-window comparison is labelled a **latest change**. A sustained trend requires multiple comparable windows and should show the whole short series.

The dashboard must compute a comparison only when both windows have the same eligible source panel, role mapping, location, employment type, seniority rules, and sufficiently complete daily observations. If those change, the card says “coverage changed; a comparable percentage is unavailable” and shows the new coverage. Duplicates are removed before counts. Daily observation still may miss openings shorter than the pull interval. The exact checks and claim gates are in [the evidence quality plan](CAREER_ROADMAP_EVIDENCE_QUALITY_PLAN.md).

For skill movement, use percentage points: “SQL appeared in 54% of comparable backend postings, up **6 percentage points** from 48%.” Show the number of usable descriptions, not only the percentage. When a segment is too small, show “limited sample” instead of a percentage. Salaries get their own disclosure count and matching pay basis; they never share the posting-volume arrow.

The role comparison view can say “Backend +15%, Data Analyst −8%, Applied ML +3% **within our tracked sources**” only if each segment passes its own comparison check. The planner does not automatically replace the student's chosen role because another role had a higher two-week change.

### What the market card helps the student decide

- Which requirements are common enough to prioritize, such as API testing, SQL, or deployment.
- Whether nearby role paths deserve exploration.
- Whether the local internship/full-time sample is strong enough for specific advice.
- Whether a salary goal has enough comparable observations to discuss.

It does not infer applicant competition, acceptance probability, or all-India vacancy totals from the monitored postings.

## 4. How roadmap tasks connect to existing features

Each milestone has a `criterion_key`, an action destination, a completion condition, and evidence it expects back. A “Start task” click opens the right workspace with the roadmap context and a clear way back. Clicking alone changes the task to **in progress**; it does not mark a skill demonstrated.

| Roadmap task | Student goes to | Evidence returned to the roadmap | What updates |
| --- | --- | --- | --- |
| Practise a DSA pattern | DSA practice or LeetCode Review | Submitted test-case results or a verified LeetCode snapshot | DSA practice and consistency evidence; the targeted pattern may remain unassessed until tested |
| Build and explain an API or data project | Career Mission Hub and GitHub Review | Linked repository, required files/checks, submission, review and repository assessment | Project and specific role criteria supported by the artifact |
| Improve the target-role resume | Resume dashboard | Latest review and, where supplied, comparison to a relevant job description | Resume evidence and an application-readiness milestone |
| Defend the project in an interview | Interview practice | Completed report with technical and communication feedback | Interview evidence and a project-explanation milestone |
| Understand progress | Readiness and Reports | Underlying reports, evidence dates, and changes since the last assessment | The student's evidence view; a plan update can be proposed |

For work completed outside the app, the student may attach an artifact or description. It begins as self-reported or awaiting assessment. The roadmap shows the action as submitted while the criterion remains unverified.

Milestone detail includes the route button, expected artifact, “Done when” rule, effort range, and the evidence that will satisfy it. If the existing feature cannot return the required evidence yet, the milestone offers a manual submission path and says what remains unassessed.

## 5. A complete example journey

The numbers and student in this example are illustrative.

1. A student chooses a **backend internship in Bengaluru**, a February 2027 target, and eight hours per week. Their verified LeetCode activity indicates regular DSA practice. Their GitHub review finds an owned API repository but no demonstrated failure-path tests. Their latest resume has been reviewed.
2. The result says preparation is **achievable with adjustments** because the estimated proof-of-work tasks nearly fill the available hours. The market card shows a comparable +15% latest change and identifies recurring API and SQL requirements. It shows the employer and posting sample.
3. The first task is **add validation and failure-path tests to the API project**. The task links to a matching mission and GitHub Review. The student can see why the task matters, the expected artifact, and the estimated hours.
4. After the student submits the repository and the relevant checks are assessed, the project criterion changes from **not assessed** or **indicated** to **demonstrated** only for the skills the artifact actually supports. The milestone becomes complete. The next action becomes a short project-defense interview.
5. The completed interview report adds technical and communication evidence. The student returns to Career and sees the next action, completed milestones, and a “what changed” summary. They do not have to rebuild the plan manually.
6. At the next market refresh, the card updates its date and comparison. If the new snapshot materially changes requirements for this target, the product offers a plan update preview. Completed project work and notes remain intact.

## 6. Returning to the roadmap

The Career landing page should show the active target, progress toward the next milestone, and one “Continue” button. The detailed Roadmap page opens at the current milestone. Recent evidence appears as a short change log: “API mission submitted,” “GitHub review updated,” or “Interview report ready.” The student can inspect exactly which criterion changed and which did not.

A plan update is proposed when the student changes a goal or deadline, relevant new evidence arrives, or a new market snapshot changes a meaningful requirement. The preview states **what changed, why, and what happens to completed work**. Routine market movement updates the market card without silently reordering the student's current tasks. The student can keep the existing plan or apply the reviewed update.

For an income-first goal, the result compares two or three supported role paths with matching salary evidence and preparation requirements. For exploration, the first roadmap contains short tasks that sample different roles; its initial next action is a role-discovery activity rather than a long fixed technical curriculum.

## 7. Language and state rules

Use “demonstrated,” “indicated,” “self-reported,” and “not assessed” consistently. Missing evidence is not described as missing ability. Display “tracked postings,” “latest change,” “sample,” and the snapshot date near market numbers. Distinguish “preparation fits your schedule” from “market evidence is sufficient” and “salary comparison is available.” Never compress the three into one placement likelihood score.

Examples of useful copy:

- “You have demonstrated DSA practice. We have not assessed your API testing yet.”
- “This task is first because API reliability is important for your target role and your current project does not show it.”
- “We found too few comparable stipend listings to assess your ₹25,000/month target.”
- “The latest market snapshot is older than 30 days; your preparation roadmap is still available, but current-market comparisons are paused.”

## 8. Experience acceptance checks

The experience is ready for a student pilot when:

- A student can explain their first task, its reason, and its completion proof after viewing the result.
- Market percentage cards show both counts, the comparison period, source coverage, and a date; incompatible snapshots produce no percentage.
- Every task button reaches a working feature or a clear manual evidence path, and a completed activity returns useful evidence to the roadmap.
- Completing or updating evidence never erases a finished milestone or silently changes the target.
- Thin salary, stale market data, and unassessed skills produce honest states without blocking the rest of the roadmap.
- The same core sequence works on desktop and mobile, including the route back from practice to the roadmap.

The [execution plan](CAREER_ROADMAP_V2_EXECUTION_PLAN.md) covers collection, storage, planning logic, delivery order, and evaluation. This document defines the student-facing result and the behaviour that should guide its implementation.
