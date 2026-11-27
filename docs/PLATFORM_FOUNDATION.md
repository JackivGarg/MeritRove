# Platform Foundation

This foundation keeps the Interviewer runtime working while providing stable
extension points for the broader career platform. The active prototype now
adds Profile, Community, Placement Readiness, Career, and standalone Resume
Analysis around the existing interviewer. Events and Hackathons remain outside
the active build; their earlier placeholder routes are not primary navigation.
Hiring remains a lightweight placeholder only. See
`docs/PRODUCT_TRANSITION_PLAN.md` for the active product boundary.

## Backend boundaries

- `backend/core/config.py` owns environment-backed infrastructure settings.
- `backend/api/router.py` is the composition point for versioned route modules.
- `backend/api/dependencies.py` owns shared database and authorization
  dependencies.
- `backend/services/bootstrap_service.py` owns startup schema checks and the
  seed data required by the current Interviewer.
- Existing endpoints are available under `/api/v1`. Their old URLs remain as
  undocumented compatibility aliases during the transition.
- API documentation remains available at `/docs`; the OpenAPI contract remains
  at `/openapi.json`.

Each product area owns its models, services, schemas, and router under its
`backend/<area>/` package and is registered in `backend/api/router.py`. New
platform endpoints should not be added directly to `backend/main.py`.

The current profile module persists candidate-owned career context (education,
target roles, skills, links, and bio). Career activity combines existing
interview, DSA, resume, and readiness records without duplicating the
interviewer pipeline.

## Database boundary

The FastAPI module can now be imported without creating tables or writing seed
data. Those operations happen in the application lifespan during actual app
startup.

Local development preserves the current `create_all` workflow by default. A
production deployment should set:

```env
APP_ENV=production
DATABASE_AUTO_CREATE_SCHEMA=false
DATABASE_SEED_DEFAULTS=false
```

Reviewed Supabase migrations cover profile fields, community controls, and
versioned readiness snapshots. These public-schema tables have RLS enabled and all Data
API privileges revoked because the browser reaches them through FastAPI.
Candidate ownership and role checks are enforced by the API as a second layer.

Upstash Redis is optional cache-aside acceleration only. The service falls
back to Postgres on a cache miss or cache outage, and profile writes invalidate
their derived cache entry.

The database layer uses a bounded SQLAlchemy pool. When the current interview
tables and LeetCode question bank use the same connection URL, they reuse one
pool instead of opening two independent pools. Port `6543` is treated as the
Supabase transaction pooler and client-side prepared statements are disabled.

## Frontend boundaries

- `frontend/src/config/routes.ts` is the single registry for current routes,
  access rules, and primary navigation.
- `frontend/src/api/endpoints.ts` is the single source for versioned API paths.
- Existing interview hash URLs remain compatible. The legacy `dashboard` route
  now resolves to the authenticated Home experience.

Product navigation is introduced through the route registry. Current
Interviewer screens are grouped beneath Career without changing their direct
route identifiers. Readiness is now a first-class primary item; the small
corner theme control persists the user's light/dark preference locally.

The readiness history chart is a typed, React-owned SVG with a fixed 0–100
scale, direct score labels, an adjacent textual summary, and a screen-reader
table fallback. It deliberately avoids a chart library because the view holds
at most twelve snapshots.
