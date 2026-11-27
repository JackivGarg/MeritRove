# Investor demo: practical work, not another certificate

Demo account: **jackivbuilds@gmail.com**. Use the password supplied separately;
it is not stored in this document or source code. This is a student account,
not an admin account. The requested simple password is for local demos only;
replace it before making the app publicly accessible.

## A five-minute story

1. **Home → Readiness:** show the difference between being busy learning and
   having evidence of progress. The sample learner improves, struggles with a
   harder ML-evaluation round, and recovers. Readiness is a heuristic summary,
   not an employment guarantee or a claim of independently validated ability.
2. **Career → Career Direction:** a goal of applied AI/ML work, a time budget,
   completed foundations, an API build in progress, and remaining gaps. Use
   the remaining monitoring/deployment work to explain why the plan is useful
   even when a student is not "ready" yet. Salary is a goal, not a promised offer.
3. **Tasks:** switch weekly/biweekly, inspect the active API task and submission
   requirements. Two private example completions supply portfolio material.
   Their titles, reflections and verification limitations identify them as
   illustrative demo records. They are **not real assessed student outcomes**;
   no repository code was executed, no genuine demo video was seeded, and the
   example manifest is not an inspection of repository contents.
4. **Career → Interview practice / Reports:** compare an early attempt with
   the evaluation setback and the stronger recent review. Open the specific
   next-practice suggestions. Reports and scores here are seeded examples,
   not the output of a live AI assessment of this person.
5. **Career → Resume analysis:** compare baseline and revised examples; show
   improved evidence and the remaining production-experience gap.
6. **Community:** show followed posts, saved posts, useful feedback, a public
   Python build circle, a private rehearsal room, and a pending private-circle
   invitation. Support actors and their comments are fictional demo examples,
   not real users, traction or testimonials. Existing discovery circles can
   demonstrate eligibility requirements without inventing verified profiles.
7. **Career Card:** open from Career or the account menu. Show completed work,
   roadmap milestones, coding/GitHub aggregates and feedback, then open the
   workshop to select, hide and rearrange recorded evidence. It is a curated
   evidence portfolio, distinct from the Readiness dashboard. Workshop layout
   currently saves in the browser, so rehearse using the same browser/profile.

## Connected profile links

- LinkedIn: `https://www.linkedin.com/in/jackivv/`, as requested. This is a
  supplied link, not a verified identity or a scraped LinkedIn record.
- GitHub: `https://github.com/JackivGarg`. Public snapshots use the normal
  connector; ownership remains unverified unless completed through the app.
- LeetCode: existing `jackivv` connection is retained and refreshed via the
  normal connector. Public counts are not invented to make the demo look good.
- If a public provider is unavailable, inspect its existing snapshot and date;
  do not present stale data as a new live verification.

## What works, and what not to claim

| Area | Current prototype boundary |
| --- | --- |
| Interviews | Existing practice modes, coding workflow and reports; a live voice demo still depends on configured model/audio services. |
| Career planning | Persisted goals, roadmap and progress. Do not claim guaranteed placement, salary, or exhaustive live market coverage. |
| Tasks | Curated weekly/biweekly briefs, submissions and peer feedback. A secure code-execution grading sandbox is not provisioned. |
| Career Card | Recorded-evidence selection and portfolio workshop. Public recruiter sharing is not yet an exposed hiring workflow. |
| Community | Posts, saved reading, public/private circles, invitations, eligibility and collaboration. Search depends on configured vector service/fallback; do not claim a new index was provisioned. |
| GitHub / LeetCode | Public profile signals and recommendations, with ownership-verification boundaries. |
| Hiring | Product direction/placeholder, not a completed employer recruitment suite. |
| Universities | Intended practical-work adoption model, not an existing signed university partnership. |
| Events / hackathons | Future direction; not built for this demo. |
| Guided weekly learning pilot | Separate gated pilot; this demo does not enable unreviewed curriculum or fabricate mentor approvals. |

## Refresh before rehearsal

From the repository root in PowerShell:

```powershell
# Supply the demo password in this process; it is never committed by the seeder.
$env:INTERVIEWER_PITCH_DEMO_PASSWORD = '<demo password>'
.\venv\Scripts\python.exe -m backend.scripts.seed_pitch_demo --email jackivbuilds@gmail.com --name 'Jackiv Builds' --smoke-test
Remove-Item Env:INTERVIEWER_PITCH_DEMO_PASSWORD
```

The seeder refreshes relative dates, reuses stable fixture keys, checks password
hashing and the task/proof/community read paths, and invalidates relevant server
caches. It does not reset the database, create schema changes, move other users'
verified profiles, change the rest of the worktree, or bypass normal AI calls
during a live interview. Log out and back in after refreshing to discard the
browser's previously cached dashboard data.

Start the app using `.\run.bat`. Rehearse the full click path once before the
pitch, including audio permission if you intend to demonstrate a live interview.
