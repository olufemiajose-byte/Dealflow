-- Row level security. Every tenant table is scoped to organization_id.
-- Policies resolve the caller's org through auth.uid() so they work identically
-- on Supabase (native auth.uid) and on a plain Postgres used in CI, where a
-- compatible shim is created below.

-- auth.uid() shim for non-Supabase Postgres. On Supabase the function already
-- exists and this block is a no-op.
do $$
begin
  if not exists (
    select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'auth' and p.proname = 'uid'
  ) then
    create schema if not exists auth;
    create function auth.uid() returns uuid
    language sql stable as $fn$
      select (nullif(current_setting('request.jwt.claims', true), '')::jsonb->>'sub')::uuid
    $fn$;
  end if;
end $$;

-- The caller's org, resolved once. SECURITY DEFINER so the lookup on users is
-- not itself blocked by RLS.
create or replace function public.current_org_id() returns uuid
language sql stable security definer set search_path = public as $$
  select org_id from public.users where id = auth.uid()
$$;

-- Roles used by Supabase PostgREST. Created here only if absent (plain PG).
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    create role anon nologin;
  end if;
end $$;

grant usage on schema public to authenticated, anon;
grant select, insert, update, delete on all tables in schema public to authenticated;
grant execute on function public.current_org_id() to authenticated, anon;

-- Enable RLS on every tenant table. Policies bind on the PostgREST roles
-- (authenticated, anon) and any non-owner connection. The backend service
-- connection is the table owner and additionally scopes every query by org_id
-- in application code. The cross-tenant test connects as a non-owner role and
-- proves the policies hold.
do $$
declare t text;
begin
  foreach t in array array[
    'organizations','users','profiles','properties','contacts','deals','tasks',
    'notes','documents','document_templates','activities','briefings','campaigns',
    'knowledge_items','kpi_snapshots','watch_rule_events','automation_settings',
    'reports','ai_usage'
  ] loop
    execute format('alter table %I enable row level security', t);
  end loop;
end $$;

-- Organizations: a member sees only their own org.
drop policy if exists org_isolation on organizations;
create policy org_isolation on organizations
  using (id = public.current_org_id())
  with check (id = public.current_org_id());

-- Users: visible within the same org.
drop policy if exists users_isolation on users;
create policy users_isolation on users
  using (org_id = public.current_org_id())
  with check (org_id = public.current_org_id());

-- Document templates: global seeds (org_id null) are readable by everyone;
-- org-uploaded templates are scoped.
drop policy if exists templates_read on document_templates;
create policy templates_read on document_templates for select
  using (org_id is null or org_id = public.current_org_id());
drop policy if exists templates_write on document_templates;
create policy templates_write on document_templates for all
  using (org_id = public.current_org_id())
  with check (org_id = public.current_org_id());

-- Everything else: straight org scoping.
do $$
declare t text;
begin
  foreach t in array array[
    'profiles','properties','contacts','deals','tasks','notes','documents',
    'activities','briefings','campaigns','knowledge_items','kpi_snapshots',
    'watch_rule_events','automation_settings','reports','ai_usage'
  ] loop
    execute format('drop policy if exists tenant_isolation on %I', t);
    execute format(
      'create policy tenant_isolation on %I using (org_id = public.current_org_id()) with check (org_id = public.current_org_id())', t);
  end loop;
end $$;
