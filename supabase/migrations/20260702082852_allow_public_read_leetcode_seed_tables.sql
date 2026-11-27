create policy "Public read LeetCode questions"
  on public.leetcode_questions
  for select
  to anon, authenticated
  using (true);

create policy "Public read company LeetCode mappings"
  on public.company_leetcode_questions
  for select
  to anon, authenticated
  using (true);;
