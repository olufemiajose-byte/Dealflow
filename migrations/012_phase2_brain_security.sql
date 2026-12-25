-- Phase 2: brain memory, RLS enforcement, distributed rate limits, execution
-- verification, two-way proactivity, and audit coverage.

alter table executions add column if not exists remote_id text;
alter table executions add column if not exists http_status int;
alter table executions add column if not exists before_snapshot jsonb not null default '{}';
alter table executions add column if not exists after_snapshot jsonb not null default '{}';
alter table executions add column if not exists outcome text;
alter table executions add column if not exists approved_by uuid references users(id) on delete set null;

alter table approvals add column if not exists approved_by uuid references users(id) on delete set null;

alter table proactive_settings add column if not exists owner_whatsapp text;
alter table proactive_settings add column if not exists owner_imessage text;
alter table proactive_settings add column if not exists slack_channel text;
alter table proactive_settings add column if not exists funnel_url text;

alter table knowledge_items add column if not exists embedding_model text;
alter table company_facts add column if not exists embedding jsonb;

do $$
begin
  if exists (select 1 from pg_available_extensions where name = 'vector') then
    create extension if not exists vector;
    begin
      execute 'alter table knowledge_items add column if not exists embedding vector(1024)';
    exception when others then
      execute 'alter table knowledge_items add column if not exists embedding jsonb';
    end;
  else
    execute 'alter table knowledge_items add column if not exists embedding jsonb';
  end if;
end $$;

create table if not exists rate_limit_hits (
  id bigserial primary key,
  bucket text not null,
  hit_at timestamptz not null default now()
);
create index if not exists idx_rate_limit_hits_bucket on rate_limit_hits(bucket, hit_at desc);

create table if not exists inbound_commands (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  channel text not null,
  from_address text,
  body text not null,
  decision text,
  escalation_id uuid,
  created_at timestamptz not null default now()
);
create index if not exists idx_inbound_commands_org on inbound_commands(org_id, created_at desc);

create table if not exists executive_voice_calls (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  escalation_id uuid,
  to_number text,
  provider_sid text,
  status text not null default 'queued',
  spoken_brief text,
  decision text,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create index if not exists idx_executive_voice_org on executive_voice_calls(org_id, created_at desc);

create table if not exists delivery_log (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  channel text not null,
  status text not null,
  detail jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create index if not exists idx_delivery_log_org on delivery_log(org_id, created_at desc);

create table if not exists funnel_audits (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  investigation_id uuid references investigations(id) on delete set null,
  url text not null,
  result jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- Restricted application role. The table owner grants this role so the API can
-- SET LOCAL ROLE and become subject to RLS.
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'dealflow_app') then
    create role dealflow_app nologin;
  end if;
end $$;

grant usage on schema public to dealflow_app;
grant select, insert, update, delete on all tables in schema public to dealflow_app;
grant usage, select on all sequences in schema public to dealflow_app;
grant dealflow_app to current_user;

create or replace function public.current_org_id() returns uuid
language sql stable security definer set search_path = public as $$
  select coalesce(
    nullif(current_setting('app.org_id', true), '')::uuid,
    (select org_id from public.users where id = auth.uid())
  )
$$;

create or replace function public.lookup_user_by_id(p_id uuid) returns setof public.users
language sql stable security definer set search_path = public as $$
  select * from public.users where id = p_id
$$;

create or replace function public.lookup_user_by_email(p_email text) returns setof public.users
language sql stable security definer set search_path = public as $$
  select * from public.users where email = p_email
$$;

grant execute on function public.lookup_user_by_id(uuid) to dealflow_app, authenticated, anon;
grant execute on function public.lookup_user_by_email(text) to dealflow_app, authenticated, anon;
grant execute on function public.current_org_id() to dealflow_app, authenticated, anon;

-- Tenant policies accept app.org_id (API SET LOCAL) or auth.uid() (PostgREST).
-- app.system is reserved for login, webhooks, and worker bootstrap.
do $$
declare t text;
begin
  foreach t in array array[
    'profiles','properties','contacts','deals','tasks',
    'notes','documents','activities','briefings','campaigns',
    'knowledge_items','kpi_snapshots','watch_rule_events','automation_settings',
    'reports','ai_usage','company_facts','connections','investigations','hypotheses',
    'recommendations','approvals','executions','outcomes','academy_runs',
    'csm_assignments','onboarding_plans','achievements','audit_events',
    'connection_credentials','source_records','metrics','csv_imports',
    'oauth_states','org_telephony','memberships','membership_invites',
    'webhook_receipts','inbound_commands','executive_voice_calls','delivery_log',
    'funnel_audits','proactive_settings','proactive_triggers','proactive_escalations',
    'messages','calls','call_sessions','autonomous_routines',
    'chat_threads','chat_thread_messages','company_profiles','workspace_attachments',
    'network_introductions','network_rsvps','tool_call_audit'
  ] loop
    begin
      execute format('alter table %I enable row level security', t);
      execute format('drop policy if exists tenant_isolation on %I', t);
      execute format(
        'create policy tenant_isolation on %I using (org_id = public.current_org_id() or current_setting(''app.system'', true) = ''on'') with check (org_id = public.current_org_id() or current_setting(''app.system'', true) = ''on'')',
        t
      );
      execute format('grant select, insert, update, delete on %I to authenticated, dealflow_app', t);
    exception when undefined_table then
      null;
    end;
  end loop;
end $$;

drop policy if exists org_isolation on organizations;
create policy org_isolation on organizations
  using (id = public.current_org_id() or current_setting('app.system', true) = 'on')
  with check (id = public.current_org_id() or current_setting('app.system', true) = 'on');

drop policy if exists users_isolation on users;
create policy users_isolation on users
  using (org_id = public.current_org_id() or current_setting('app.system', true) = 'on')
  with check (org_id = public.current_org_id() or current_setting('app.system', true) = 'on');

-- System tables without a tenant key stay reachable only for the API role
-- when app.system is on, and remain closed to anonymous PostgREST traffic.
do $$
declare t text;
begin
  foreach t in array array['worker_locks', 'stripe_events'] loop
    begin
      execute format('alter table %I enable row level security', t);
      execute format('drop policy if exists system_access on %I', t);
      execute format(
        'create policy system_access on %I using (current_setting(''app.system'', true) = ''on'') with check (current_setting(''app.system'', true) = ''on'')',
        t
      );
      execute format('grant select, insert, update, delete on %I to dealflow_app, authenticated', t);
    exception when undefined_table then
      null;
    end;
  end loop;
end $$;

alter table rate_limit_hits enable row level security;
drop policy if exists rate_limit_system on rate_limit_hits;
create policy rate_limit_system on rate_limit_hits using (true) with check (true);
grant select, insert, delete on rate_limit_hits to dealflow_app, authenticated;
grant usage, select on sequence rate_limit_hits_id_seq to dealflow_app, authenticated;
