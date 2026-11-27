-- Reproducible schema for the curated, non-LeetCode interview question bank.
-- The legacy public.interview_questions table must remain unchanged.

create table if not exists public.interview_questions_tagged (
  question_id text primary key,
  question_text text not null,
  round_type text not null,
  difficulty integer not null,
  tags text[] not null default array[]::text[],
  job_profiles text[] not null default array[]::text[],
  company text,
  role_tags text[] not null default array[]::text[],
  company_asked_tags text[] not null default array[]::text[],
  company_suggest_tags text[] not null default array[]::text[],
  topics_tags text[] not null default array[]::text[],
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists ix_interview_questions_tagged_role_tags_gin
  on public.interview_questions_tagged using gin (role_tags);
create index if not exists ix_interview_questions_tagged_company_asked_tags_gin
  on public.interview_questions_tagged using gin (company_asked_tags);
create index if not exists ix_interview_questions_tagged_company_suggest_tags_gin
  on public.interview_questions_tagged using gin (company_suggest_tags);
create index if not exists ix_interview_questions_tagged_topics_tags_gin
  on public.interview_questions_tagged using gin (topics_tags);
create index if not exists ix_interview_questions_tagged_round_difficulty
  on public.interview_questions_tagged (round_type, difficulty);

alter table public.interview_questions_tagged enable row level security;
revoke all on table public.interview_questions_tagged from anon, authenticated;
