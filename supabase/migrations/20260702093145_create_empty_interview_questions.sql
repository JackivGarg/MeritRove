create table if not exists public.interview_questions (
  question_id text primary key,
  question_text text not null,
  round_type text not null check (
    round_type in (
      'technical_theory',
      'behavioral',
      'system_design',
      'project_deep_dive'
    )
  ),
  difficulty int not null check (difficulty between 1 and 5),
  tags text[] not null default '{}',
  job_profiles text[] not null default '{}',
  company text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_interview_questions_round_type
  on public.interview_questions (round_type);

create index if not exists idx_interview_questions_company
  on public.interview_questions (company);

create index if not exists idx_interview_questions_difficulty
  on public.interview_questions (difficulty);

create index if not exists idx_interview_questions_tags
  on public.interview_questions using gin (tags);

create index if not exists idx_interview_questions_job_profiles
  on public.interview_questions using gin (job_profiles);

alter table public.interview_questions enable row level security;

create policy "Public read interview questions"
  on public.interview_questions
  for select
  to anon, authenticated
  using (true);;
