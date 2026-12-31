-- Close the Supabase security-advisor findings on the public schema.
-- Safe to re-run: every statement is idempotent and does not rewrite vote data.
--
-- The FastAPI backend is the only intended reader of parliament tables, vote
-- tallies, and the migration ledger. It connects with the service-role key,
-- which bypasses RLS. The frontend never queries these objects through the
-- Supabase REST API.

-- 1. Migration bookkeeping must not be readable or writable with the anon key.
ALTER TABLE IF EXISTS public._migrations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public._migrations FROM PUBLIC, anon, authenticated;

-- 2. Tally views currently run as the view owner and bypass RLS on votes.
--    security_invoker makes them honour the caller's policies instead.
--    The backend's service role still sees every vote, so tallies stay correct.
ALTER VIEW public.bill_vote_tallies SET (security_invoker = true);
ALTER VIEW public.regulation_vote_tallies SET (security_invoker = true);
REVOKE ALL ON TABLE public.bill_vote_tallies FROM PUBLIC, anon, authenticated;
REVOKE ALL ON TABLE public.regulation_vote_tallies FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.bill_vote_tallies TO service_role;
GRANT SELECT ON TABLE public.regulation_vote_tallies TO service_role;

-- 3. handle_new_user() is a SECURITY DEFINER trigger helper. It must keep
--    running as the auth trigger, but anon/authenticated must not be able to
--    invoke it through /rest/v1/rpc/handle_new_user.
REVOKE ALL ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;

-- 4. bills, bill_stages, bill_stage_sittings, parliamentary_divisions, and
--    regulations keep RLS enabled with no policies. That is intentional:
--    migration 005 closed direct PostgREST access so sponsor and division
--    data cannot leak around the backend. Adding anon/authenticated SELECT
--    policies would reopen that hole. The advisor INFO is expected.
