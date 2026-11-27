create or replace function public.import_leetcode_seed(payload jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  question_count integer;
  company_count integer;
begin
  insert into public.leetcode_questions (
    question_id,
    title,
    difficulty,
    content,
    followup,
    python_code,
    analysis,
    annotated_code,
    test_cases,
    source_file,
    updated_at
  )
  select
    q.question_id,
    q.title,
    q.difficulty,
    q.content,
    q.followup,
    q.python_code,
    q.analysis,
    q.annotated_code,
    q.test_cases,
    q.source_file,
    now()
  from jsonb_to_recordset(payload -> 'questions') as q(
    question_id text,
    title text,
    difficulty text,
    content text,
    followup text,
    python_code text,
    analysis text,
    annotated_code text,
    test_cases text,
    source_file text
  )
  on conflict (question_id) do update set
    title = excluded.title,
    difficulty = excluded.difficulty,
    content = excluded.content,
    followup = excluded.followup,
    python_code = excluded.python_code,
    analysis = excluded.analysis,
    annotated_code = excluded.annotated_code,
    test_cases = excluded.test_cases,
    source_file = excluded.source_file,
    updated_at = now();

  get diagnostics question_count = row_count;

  insert into public.company_leetcode_questions (
    company,
    easy,
    medium,
    hard,
    updated_at
  )
  select
    c.company,
    coalesce(c.easy, '[]'::jsonb),
    coalesce(c.medium, '[]'::jsonb),
    coalesce(c.hard, '[]'::jsonb),
    now()
  from jsonb_to_recordset(payload -> 'companies') as c(
    company text,
    easy jsonb,
    medium jsonb,
    hard jsonb
  )
  on conflict (company) do update set
    easy = excluded.easy,
    medium = excluded.medium,
    hard = excluded.hard,
    updated_at = now();

  get diagnostics company_count = row_count;

  return jsonb_build_object(
    'questions_upserted', question_count,
    'companies_upserted', company_count
  );
end;
$$;

grant execute on function public.import_leetcode_seed(jsonb) to anon, authenticated;;
