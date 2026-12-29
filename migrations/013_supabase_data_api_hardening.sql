-- Close PostgREST Data API access to pre-tenant funnel tables, rate-limit
-- storage, and user lookup functions. Idempotent. Role grants and revokes
-- skip missing Supabase roles so local Postgres and CI still apply cleanly.

do $$
declare t text;
begin
  foreach t in array array['funnel_diagnostics','membership_applications','webinar_registrations'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public', t);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke all on public.%I from anon', t);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke all on public.%I from authenticated', t);
    end if;
    execute format('drop policy if exists backend_access on public.%I', t);
    execute format('create policy backend_access on public.%I to dealflow_app using (true) with check (true)', t);
  end loop;
end $$;

revoke all on public.rate_limit_hits from public;
revoke execute on function public.lookup_user_by_id(uuid) from public;
revoke execute on function public.lookup_user_by_email(text) from public;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on public.rate_limit_hits from anon;
    revoke execute on function public.lookup_user_by_id(uuid) from anon;
    revoke execute on function public.lookup_user_by_email(text) from anon;
    revoke truncate on all tables in schema public from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on public.rate_limit_hits from authenticated;
    revoke execute on function public.lookup_user_by_id(uuid) from authenticated;
    revoke execute on function public.lookup_user_by_email(text) from authenticated;
    revoke truncate on all tables in schema public from authenticated;
  end if;
end $$;

grant execute on function public.lookup_user_by_id(uuid) to dealflow_app;
grant execute on function public.lookup_user_by_email(text) to dealflow_app;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'service_role') then
    grant execute on function public.lookup_user_by_id(uuid) to service_role;
    grant execute on function public.lookup_user_by_email(text) to service_role;
  end if;
end $$;
