# Career Roadmap implementation status

**Updated:** 27 September 2026  
**Reference:** [Master blueprint](CAREER_ROADMAP_MASTER_BLUEPRINT.md)  
**Status:** First product slice and reviewed-programme registry implemented in code. The full eight-workspace intelligence platform is **not** complete or populated.

## Working in this change

- The planner resolves only the three supported roles; unknown requests produce an explicit error instead of silently becoming backend.
- User-supplied profile/project keywords are self-reported, not documented skill. Existing Career mission deliveries, tested DSA attempts, verified LeetCode/GitHub snapshots and resume reviews are projected as source-linked activity with deliberately narrow interpretations. No current signal is promoted to demonstrated role-level skill without a criterion-specific assessment.
- A plan records internship/full-time and intended hiring channel. The roadmap shows one next action, proof requirement, honest evidence states, and linked Career tools. The Career landing page surfaces the active plan.
- Existing plans with the older `documented` keyword state display it as self-reported. Completed milestone statuses survive regeneration for the same role; marking a milestone finished remains self-reported and does not prove a criterion.
- A read-only Admin quality view shows recent active plan/evidence/source coverage. It is operational telemetry, not a human quality verdict.
- The Admin page now displays the eight planned workspaces as full sections. Role templates, sampled student evidence, the reviewed programme/source registry, and roadmap coverage use live application data. Posting trends, comparable salary/outcomes, and product impact show unavailable states until their required feeds and studies exist. Each section explains its purpose and data method.
- A source/programme registry has a database migration, models, admin forms and review endpoints. Draft records are private. Publication requires approved source access, official application URL, eligibility text, assessment stages and a written verification note. Student pathway cards only show published, recently verified, unexpired non-campus records and always mark eligibility as needing confirmation.
- No employer records were seeded, no scraping was started and no market/salary trend was fabricated.

## Verification run

- Backend Career market/planner/missions/activity: 27 `unittest` cases passed.
- Frontend TypeScript/Vite production build passed; 6 Vitest cases passed.
- Database behavior was checked against temporary SQLite test databases. The new Supabase/Postgres migration has **not** been applied to a hosted project in this task.
- In the current connected development database, startup schema creation has made the market tables available, but the registry has **zero sources and zero programme editions**; two active roadmaps are available for the quality sample. This is not a substitute for applying and tracking the migration in deployment.
- The requested in-app browser verification was attempted, but its control bridge returned `privileged native pipe bridge is not available; browser-client is not trusted`. No visual browser pass is claimed.

## Before enabling programme cards in deployment

1. Review and apply `supabase/migrations/20260927094207_career_market_foundation.sql` in the intended project using the team's normal migration workflow. Check RLS and Data API grants afterward.
2. Open Admin → Career data operations. Enter only sources whose access, retention and intended use have been reviewed. Enter a programme edition as draft, verify its facts against the official page, then publish with a written note.
3. Assign a named person to re-check active programme facts at least within the seven-day display window, faster near application deadlines. An unchanged record can be re-verified; changed facts should receive a new edition.
4. Verify the student and admin flows visually in a working browser session before release. Exercise missing migration, draft, published, stale, expired and revoked-source cases.

## Not built yet—and why

| Blueprint item | Status / required input |
| --- | --- |
| Expert-reviewed rubrics and criterion-specific assessed proof | Current templates remain prototypes; career-domain review and assessment rules are needed before claiming `demonstrated`. |
| Campus calendar and university dashboard | No verified campus association, authorized placement feed or university access policy exists in the project. |
| ATS collector and source-quality observatory | Needs a defined employer board panel, source-rights review, hand-labelled gold sample and coverage test for the first student segment. |
| Comparable posting trends and salary/outcome lab | No qualified panel or comparable pay/outcome cohort exists. Student display correctly remains unavailable. |
| Automated roadmap prioritization from programme deadlines | Cards are visible, but deadlines do not yet reorder milestones. Add only after eligibility/date quality is proven. |
| Rubric studio, full plan audit and impact experiment | Requires reviewers and a pre-registered checklist comparison; the current admin counts are not substitutes. |

## The next decision

Choose the first supported student cohort and identify a career reviewer and, if campus is in scope, one university data owner. Then run the coverage/value pilot in the master blueprint. Without those inputs we can expand code infrastructure, but we cannot honestly populate the dashboards or claim that the resulting roadmap is more relevant to Indian freshers.
