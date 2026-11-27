# Runtime Performance Baseline

Enable `PERFORMANCE_TELEMETRY_ENABLED=true` in a non-production test environment to log one privacy-safe record per HTTP request:

- elapsed request time
- SQL statement count and total SQL time
- cache hits, misses, failures, and total cache time

The logs deliberately exclude prompts, transcripts, resume text, code, and model output.

## What to measure before adding more indexes

Capture representative traffic for:

1. interview preparation with and without a resume review cache hit;
2. a 10-minute WebSocket interview with snapshots and one Run/Submit action;
3. final report generation, including two concurrent finalize requests;
4. first and subsequent post-interview chat turns;
5. dashboard, company catalog, template catalog, and community-feed loads.

On Supabase, use `EXPLAIN (ANALYZE, BUFFERS)` for the observed slow query before adding an index. The runtime migration adds only the indexes required for the new report-lease and versioned chat-chunk lookups.

## Cache and persistence rules

- Postgres remains the source of truth.
- Redis is fail-open and holds derived, disposable data only.
- Prepared interviews expire after 40 minutes; candidate profile cache expires after 30 minutes.
- Post-interview chunks and Redis chat context expire after one hour.
- A report/resume update increments `chat_context_version`, making older chat cache keys unreachable.
- During a voice interview, every durable write uses a short-lived database session. The WebSocket itself holds no database connection.
