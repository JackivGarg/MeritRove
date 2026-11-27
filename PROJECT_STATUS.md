# Project Status

This file is the running log of what has already been implemented in the Interviewer project.
It should reflect completed work or work that is functionally in place, even if frontend polish
or deeper follow-up is still pending.

## Completed So Far

### Supabase setup
- Supabase MCP configured and authenticated for the project.
- Supabase agent skills installed for local workflow support.
- Supabase used as the current LeetCode data store.

### LeetCode data layer
- Added a dedicated LeetCode database layer:
  - [backend/leetcode_database.py](C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview%20Project/INTERVIEW/backend/leetcode_database.py)
  - [backend/leetcode_models.py](C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview%20Project/INTERVIEW/backend/leetcode_models.py)
  - [backend/services/leetcode_service.py](C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview%20Project/INTERVIEW/backend/services/leetcode_service.py)
- Added Supabase tables for:
  - `leetcode_questions`
  - `company_leetcode_questions`
- Imported a curated shared company set into Supabase:
  - `90` total questions
  - `29 easy`
  - `50 medium`
  - `11 hard`
- Stored company mapping rows for:
  - `google`
  - `amazon`
  - `microsoft`

### Supabase read reliability
- Direct Postgres connection from this machine still has DNS/host resolution issues.
- Added a safe fallback read path through Supabase REST using:
  - `SUPABASE_URL`
  - `SUPABASE_PUBLISHABLE_KEY`
- Added read-only RLS policies for the public LeetCode seed tables so preview reads work.

### Company mode backend
- Added company-mode service:
  - [backend/services/company_mode_service.py](C:/Users/JACKIV/OneDrive/Desktop/MAIN_PROJECTS/Interview%20Project/INTERVIEW/backend/services/company_mode_service.py)
- Company mode now supports:
  - `google`
  - `amazon`
  - `microsoft`
- Added role discovery from structured local JSON datasets under:
  - `C:\Users\JACKIV\OneDrive\Desktop\DATASET  INTERVIEW\role with questions`
- Company mode now prepares:
  - company metadata
  - role metadata
  - round plan
  - round statuses
  - role question preview
  - LeetCode preview

### Round-wise company interview shape
- Normal interviews remain non-round-wise for now.
- Company mode is now modeled as round-wise.
- Current backend round plan shape:
  - Round 1: DSA / Coding
  - Round 2: Technical / Role discussion
  - Round 3: Behavioral / company-specific signal
- DSA round is currently metadata-driven and preview-backed.
- DSA editor, run button, testcase execution, and code-evaluation loop are not yet implemented.

### API additions
- Added company catalog endpoint:
  - `GET /api/company-mode`
- Added company preview endpoint:
  - `GET /api/company-mode/{company}`
- Extended interview preparation endpoint to support:
  - `company_name`
  - `role_key`

### Graph and evaluation updates
- LangGraph nodes now carry company/round metadata into grading.
- Router and greeting logic now distinguish:
  - normal interview flow
  - company round-wise flow
- Final evaluation prompt now supports round-wise reporting and asks for:
  - overall analysis
  - per-topic breakdown
  - `roundwise_analysis`

### Validation completed
- Backend compiles successfully with `python -m compileall backend`.
- Company mode plan generation tested locally.
- Supabase LeetCode preview tested through REST fallback.

## Current Known Gaps
- Frontend for company mode selection is not built yet.
- Round progress persistence is not stored in a dedicated DB table yet.
- DSA live coding workspace is not built yet.
- Round-by-round resume gating and resume insight UI are not built yet.
- FastAPI route testing through `TestClient` is blocked locally by an environment version mismatch with `httpx`.
