-- Increment 2 follow-on: heartbeat routines, tool audit, attachments, network filters.

alter table autonomous_routines add column if not exists schedule text not null default 'manual';
alter table autonomous_routines add column if not exists timezone text not null default 'America/New_York';
alter table autonomous_routines add column if not exists escalation jsonb not null default '{}';

alter table network_circles add column if not exists revenue_band text;
alter table network_circles add column if not exists industry text;
alter table network_circles add column if not exists objective text;

update network_circles set revenue_band = '5m_20m', industry = 'all', objective = 'operating-constraint' where slug = 'operators-1m';
update network_circles set revenue_band = '1m_5m', industry = 'trades', objective = 'job-profit' where slug = 'industry-trades';
update network_circles set revenue_band = '1m_5m', industry = 'real-estate', objective = 'pipeline' where slug = 'industry-real-estate';
update network_circles set revenue_band = 'all', industry = 'all', objective = 'founding' where slug = 'founding';

create table if not exists tool_call_audit (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid references users(id) on delete set null,
  tool_name text not null,
  arguments jsonb not null default '{}',
  result jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create index if not exists idx_tool_call_audit_org on tool_call_audit(org_id, created_at desc);

create table if not exists workspace_attachments (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid references users(id) on delete set null,
  thread_id uuid references chat_threads(id) on delete set null,
  filename text not null,
  content_type text,
  parsed_text text,
  created_at timestamptz not null default now()
);

alter table company_profiles add column if not exists team_notes text;
alter table company_profiles add column if not exists learned_outcomes text;

do $$
declare t text;
begin
  foreach t in array array['tool_call_audit','workspace_attachments'] loop
    execute format('alter table %I enable row level security', t);
    execute format('drop policy if exists tenant_isolation on %I', t);
    execute format(
      'create policy tenant_isolation on %I using (org_id = public.current_org_id()) with check (org_id = public.current_org_id())', t);
    execute format('grant select, insert, update, delete on %I to authenticated', t);
  end loop;
end $$;
