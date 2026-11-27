# Future Plan

This file is the approval-gated plan register for the Interviewer project.

Rule:
- Only add items here after explicit user approval or direct user instruction.
- This file should contain future work, not already completed work.
- Items can move from here into `PROJECT_STATUS.md` once they are implemented and verified.

## Approved Plan Items

### Company mode frontend
- Add a dedicated company mode entry point in frontend.
- Candidate flow should be:
  - choose company
  - choose role
  - upload resume
  - see round status cards
  - start round 1
  - unlock next rounds progressively
  - see round-wise and overall analysis after completion

### Retrieval plan for structured question datasets
- Do not use generic semantic RAG as the primary retrieval path for these structured question sets.
- Use metadata-first retrieval with deterministic routing.
- Recommended architecture:
  - store role question banks as structured JSON records
  - index by `company`, `role_key`, `round_type`, `level`, `topic`, and optional tags
  - retrieve candidate question pools by metadata filters first
  - optionally use light semantic reranking only after the filtered pool is small

### Pre-interview planner wait window
- Before interview start, allow a short planning window of around `5-10` seconds.
- In that window, gather:
  - company mode config
  - role question subset
  - LeetCode DSA preview or selected DSA prompt
  - resume-derived signals
  - round evaluator prompts
- No expensive retrieval should happen between questions if it can be front-loaded in this phase.

### Structured retrieval recommendation
- Preferred approach for current datasets:
  - page-index or section-index style retrieval
  - not embedding-first vector search
- Why:
  - these datasets are already segmented
  - we know the query dimensions ahead of time
  - we want deterministic control over what kind of question gets picked
  - cost and latency stay lower than a fully semantic retrieval loop

### Suggested retrieval pipeline for question selection
1. Route by mode:
   - normal interview
   - company mode
   - future custom round-wise mode
2. Route by company if company mode is enabled.
3. Route by round type:
   - `dsa`
   - `technical_theory`
   - `behavioral`
4. Route by role if present.
5. Retrieve from the matching structured bucket.
6. Sample or rank a small set.
7. Give only the chosen subset to the planner before the round starts.

### Storage direction for structured datasets
- For v1, local structured JSON plus backend loader is enough for role questions and prompt packs.
- For productionization, move structured question records into a database table with explicit metadata columns.
- Keep large free-form prompt documents chunked by named section rather than embedding full files blindly.

### DSA round future work
- Build separate DSA workspace with:
  - prompt panel
  - code editor
  - run button
  - testcase execution
  - done button
  - AI interview interaction beside the editor
- Keep this as a separate execution path from normal voice-only rounds.

### Round persistence and reporting
- Add durable storage for:
  - interview session
  - round state
  - round result
  - final aggregate report
- Support round-wise resume, feedback, and replay data later.

## Retrieval Recommendation Notes

For the two datasets below:
- `C:\Users\JACKIV\OneDrive\Desktop\DATASET  INTERVIEW\roundwise_promt`
- `C:\Users\JACKIV\OneDrive\Desktop\DATASET  INTERVIEW\role with questions`

the best current design is not "simple RAG" and not "full vector DB first".

The better design is:
- treat the files as structured source packs
- extract sections into well-labeled records
- retrieve by exact metadata filters
- optionally rerank inside a tiny filtered set if needed

That gives us:
- lower latency
- lower cost
- more predictable company-style behavior
- easier debugging
- safer prompt control

## Candidate Future Schema Idea

For role question records, a useful shape would be:

```json
{
  "source_type": "role_question",
  "company": "google",
  "role_key": "ai_engineer",
  "round_type": "technical_theory",
  "level": 2,
  "topic": "model serving",
  "question_id": "AI_ENGINEER_14",
  "question_text": "How would you choose between using an API model and hosting an open-source model?",
  "tags": ["deployment", "cost", "tradeoffs"]
}
```

For round prompt sections, a useful shape would be:

```json
{
  "source_type": "round_prompt",
  "company": "google",
  "round_type": "behavioral",
  "section_key": "googleyness_leadership",
  "section_title": "Googleyness & Leadership Round",
  "content": "You are grading a candidate's performance..."
}
```
