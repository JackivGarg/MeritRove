# Product Transition Plan

## Product direction

The product will evolve from an interview practice tool into a career-growth platform. The current interviewer remains the foundation; profile, community, readiness, and career are added around it without rewriting the existing interview pipeline.

## Scope boundaries

The active build establishes the application shell, authenticated navigation,
and a trustworthy placement-readiness surface. Events and Hackathons are not
being built in this iteration and are hidden from primary navigation. Hiring is
only a lightweight placeholder. Organiser, submission, recruiter, marketplace,
and livestream workflows remain out of scope until their requirements are ready.

## Build order

1. **Application shell** — Make authenticated Home a readiness, community, and career-activity entry point. Keep Home, Community, Readiness, Career, Profile, and the minimal Hiring placeholder role-aware; preserve direct-route compatibility.
2. **Placement readiness** — Derive scores only from completed interview reports, resume reviews, DSA attempts, and persisted evidence; show dimensions, evidence count, confidence, history, methodology, and one routed next action.
3. **Community MVP** — Add browse/join communities, keyset feed loading, search, tags, shareable post links, comments, reactions/bookmarks, owner edits/deletes, reporting, and moderator suspension controls. Defer messaging, private groups, and recommendations.
4. **Career consolidation** — Group predefined, custom, company, and DSA interview flows under Career. Add target-role context, resume analysis history/detail/delete/compare, reports, coaching chat, and connected activity while keeping official definitions read-only.
5. **Deferred pillars** — Do not implement Events or Hackathons until their product plan is ready. Keep Hiring as a clearly non-functional placeholder only.
6. **Quality and permissions** — Test direct routes, refresh behavior, ownership boundaries, empty states, evidence-gated readiness scores, and role permissions.

## Backend direction

Keep React + Vite + TypeScript, FastAPI, Supabase Postgres/Storage, Upstash Redis, LangGraph, and the existing WebSocket voice flow. Organize new capabilities into backend modules for community, readiness, events, hackathons, career, hiring, and profiles while retaining the existing interview modules.

Community and readiness data should be added separately from interview tables. Initial readiness persistence should use snapshots and dimensions so the dashboard is fast and auditable. Hackathon and hiring schemas can wait until those workflows become active.

## Implemented foundation

The platform shell, editable private profile, evidence-backed readiness snapshots and history, Community MVP, Career hub, standalone resume analysis, resume history operations, Upstash-safe cache invalidation, and theme preference are implemented. Existing interview URLs remain compatible and are grouped beneath Career in visible navigation.

The deferred boundary remains unchanged: direct messaging, private groups, advanced recommendations, organiser tools, Events and Hackathon workflows, recruiter access, jobs, livestreams, and Career Passport sharing are not active. Their schemas should be added only when those workflows are ready for implementation.
