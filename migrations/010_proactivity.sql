-- Proactive engine: event triggers, workspace escalation settings, Prompt-11 briefs.

create table if not exists proactive_settings (
  org_id uuid primary key references organizations(id) on delete cascade,
  materiality_sms numeric not null default 10000,
  materiality_voice numeric not null default 25000,
  quiet_hours_start int not null default 20,
  quiet_hours_end int not null default 7,
  timezone text not null default 'America/New_York',
  consent jsonb not null default '{"in_app": true, "email": false, "sms": false, "voice": false}',
  last_fingerprint text,
  updated_at timestamptz not null default now()
);

create table if not exists proactive_triggers (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  trigger_key text not null,
  title text not null,
  enabled boolean not null default true,
  last_evaluated_at timestamptz,
  last_result jsonb not null default '{}',
  unique (org_id, trigger_key)
);
create index if not exists idx_proactive_triggers_org on proactive_triggers(org_id);

create table if not exists proactive_escalations (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  created_by uuid references users(id) on delete set null,
  trigger_key text,
  finding text not null,
  impact_low numeric,
  impact_high numeric,
  brief jsonb not null default '{}',
  routing jsonb not null default '{}',
  status text not null default 'open',
  decision text,
  task_id uuid references tasks(id) on delete set null,
  verification_scheduled boolean not null default false,
  investigation_id uuid,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create index if not exists idx_proactive_escalations_org on proactive_escalations(org_id, created_at desc);

do $$
declare t text;
begin
  foreach t in array array['proactive_settings','proactive_triggers','proactive_escalations'] loop
    execute format('alter table %I enable row level security', t);
    execute format('drop policy if exists tenant_isolation on %I', t);
    execute format(
      'create policy tenant_isolation on %I using (org_id = public.current_org_id()) with check (org_id = public.current_org_id())', t);
    execute format('grant select, insert, update, delete on %I to authenticated', t);
  end loop;
end $$;
