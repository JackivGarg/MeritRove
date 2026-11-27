create table if not exists public.leetcode_questions (
  question_id text primary key,
  title text not null,
  difficulty text,
  content text,
  followup text,
  python_code text,
  analysis text,
  annotated_code text,
  test_cases text,
  source_file text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_leetcode_questions_difficulty
  on public.leetcode_questions (difficulty);

create table if not exists public.company_leetcode_questions (
  company text primary key,
  easy jsonb not null default '[]'::jsonb,
  medium jsonb not null default '[]'::jsonb,
  hard jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_company_leetcode_questions_company
  on public.company_leetcode_questions (company);;
