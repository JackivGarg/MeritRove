-- Runtime-only performance metadata. These fields are additive and keep all
-- source-of-truth interview evidence in Postgres.
alter table public.interview_sessions
  add column if not exists chat_context_version integer not null default 1,
  add column if not exists report_generation_token varchar(64),
  add column if not exists report_generation_expires_at timestamp without time zone;

alter table public.post_interview_chat_chunks
  add column if not exists context_version integer not null default 1;

-- Supports the short report-finalization marker lookup and the disposable,
-- versioned coaching index. Query plans should be reviewed after production
-- traffic before adding any broader indexes.
create index if not exists ix_interview_events_session_type_latest
  on public.interview_events (session_id, event_type, id desc);

create index if not exists ix_post_interview_chat_chunks_session_version_expiry
  on public.post_interview_chat_chunks (session_id, candidate_id, context_version, expires_at);

create index if not exists ix_interview_sessions_report_generation_expiry
  on public.interview_sessions (report_generation_expires_at)
  where report_generation_token is not null;
