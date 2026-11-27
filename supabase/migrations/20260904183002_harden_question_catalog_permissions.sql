-- Official question catalogs are readable reference data. Students and public
-- clients must never receive write-capable table grants.

revoke all on table public.leetcode_questions from anon, authenticated;
revoke all on table public.company_leetcode_questions from anon, authenticated;
revoke all on table public.interview_questions from anon, authenticated;

grant select on table public.leetcode_questions to anon, authenticated;
grant select on table public.company_leetcode_questions to anon, authenticated;
grant select on table public.interview_questions to anon, authenticated;
