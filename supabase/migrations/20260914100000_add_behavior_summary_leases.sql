alter table public.candidate_memory
    add column if not exists behavior_processing_token varchar(64),
    add column if not exists behavior_processing_expires_at timestamp without time zone;

alter table public.user_behavior_raw
    add column if not exists processing_token varchar(64),
    add column if not exists processing_started_at timestamp without time zone;
