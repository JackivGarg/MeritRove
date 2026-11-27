-- The browser never calls this setup helper. Keep it available only to the
-- database owner/service roles rather than exposing it through Supabase RPC.
revoke execute on function public.rls_auto_enable() from public, anon, authenticated;
