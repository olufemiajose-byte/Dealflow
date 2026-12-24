-- DealFlow platform layer: memory, investigations, connections, membership, funnel.
-- Tenant tables are org-scoped. Funnel tables are pre-membership and have no org_id.

-- Persistent company memory ---------------------------------------------------

create table if not exists company_facts (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  fact_key text not null,
  fact_value jsonb not null default '{}',
  source text not null,
  confidence numeric not null default 0.5,
  permission_scope text not null default 'org',
  observed_at timestamptz not null default now(),
  unique (org_id, fact_key)
);
create index if not exists idx_company_facts_org on company_facts(org_id);

-- Connector registry ----------------------------------------------------------

create table if not exists connections (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  provider text not null,
  display_name text not null,
  category text not null,
  status text not null default 'not_connected',
  data_mode text not null default 'none', -- none | sample | live
  capabilities jsonb not null default '[]',
  permissions jsonb not null default '{}',
  last_sync_at timestamptz,
  last_error text,
  health text not null default 'unknown',
  created_at timestamptz not null default now(),
  unique (org_id, provider)
);
create index if not exists idx_connections_org on connections(org_id);

-- Investigation lifecycle -----------------------------------------------------

create table if not exists investigations (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  created_by uuid references users(id) on delete set null,
  title text not null,
  capability text not null,
  trigger text not null default 'manual',
  status text not null default 'open',
  finding text,
  binding_constraint text,
  impact_low numeric,
  impact_high numeric,
  impact_unit text default 'usd_pipeline',
  confidence numeric,
  evidence jsonb not null default '[]',
  data_mode text not null default 'live',
  review_at date,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists idx_investigations_org on investigations(org_id, created_at desc);

create table if not exists hypotheses (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  investigation_id uuid not null references investigations(id) on delete cascade,
  statement text not null,
  status text not null default 'open', -- open | supported | rejected | unknown
  evidence jsonb not null default '[]',
  rank int not null default 0
);
create index if not exists idx_hypotheses_inv on hypotheses(investigation_id);

create table if not exists recommendations (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  investigation_id uuid not null references investigations(id) on delete cascade,
  title text not null,
  intervention text not null,
  owner_label text,
  success_metric text,
  review_at date,
  requires_approval boolean not null default true,
  status text not null default 'prepared',
  created_at timestamptz not null default now()
);

create table if not exists approvals (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  recommendation_id uuid references recommendations(id) on delete cascade,
  requested_by uuid references users(id) on delete set null,
  decided_by uuid references users(id) on delete set null,
  action_type text not null,
  action_payload jsonb not null default '{}',
  scope text not null,
  consequences text not null,
  status text not null default 'pending', -- pending | approved | rejected | expired
  decided_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists idx_approvals_org on approvals(org_id, status);

create table if not exists executions (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  approval_id uuid references approvals(id) on delete set null,
  recommendation_id uuid references recommendations(id) on delete set null,
  status text not null default 'pending', -- pending | completed | failed | blocked
  result jsonb not null default '{}',
  verified boolean not null default false,
  verification_notes text,
  created_at timestamptz not null default now(),
  verified_at timestamptz
);

create table if not exists outcomes (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  investigation_id uuid references investigations(id) on delete set null,
  execution_id uuid references executions(id) on delete set null,
  metric text not null,
  baseline numeric,
  measured numeric,
  attribution text not null default 'unverified',
  notes text,
  measured_at timestamptz not null default now()
);

-- Academy, membership, network, recognition -----------------------------------

create table if not exists academy_runs (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid references users(id) on delete set null,
  playbook_id text not null,
  status text not null default 'completed',
  investigation_id uuid references investigations(id) on delete set null,
  result jsonb not null default '{}',
  created_at timestamptz not null default now()
);

create table if not exists csm_assignments (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade unique,
  csm_name text not null,
  csm_email text not null,
  assigned_at timestamptz not null default now()
);

create table if not exists onboarding_plans (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade unique,
  started_at timestamptz not null default now(),
  steps jsonb not null default '[]',
  status text not null default 'in_progress'
);

create table if not exists network_circles (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique,
  name text not null,
  description text not null,
  criteria text not null
);

create table if not exists achievements (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  kind text not null, -- revenue | loyalty | founding
  threshold_label text not null,
  status text not null default 'locked', -- locked | eligible | awarded
  evidence jsonb not null default '{}',
  awarded_at timestamptz,
  unique (org_id, kind, threshold_label)
);

create table if not exists audit_events (
  id uuid primary key default gen_random_uuid(),
  org_id uuid references organizations(id) on delete cascade,
  actor_id uuid,
  event_type text not null,
  payload jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create index if not exists idx_audit_org on audit_events(org_id, created_at desc);

-- Public funnel (pre-tenant) --------------------------------------------------

create table if not exists funnel_diagnostics (
  id uuid primary key default gen_random_uuid(),
  website text,
  industry text not null,
  revenue_range text,
  employees text,
  objectives text,
  challenges text,
  observations jsonb not null default '[]',
  hypotheses jsonb not null default '[]',
  missing jsonb not null default '[]',
  created_at timestamptz not null default now()
);

create table if not exists membership_applications (
  id uuid primary key default gen_random_uuid(),
  full_name text not null,
  email text not null,
  company text not null,
  website text,
  industry text not null,
  ownership_role text not null,
  revenue_range text not null,
  employees text not null,
  objectives text,
  constraints text,
  systems text,
  attribution text,
  qualification text not null default 'review',
  status text not null default 'received',
  created_at timestamptz not null default now()
);

create table if not exists webinar_registrations (
  id uuid primary key default gen_random_uuid(),
  full_name text not null,
  email text not null,
  industry text,
  revenue_range text,
  employees text,
  constraint_note text,
  software text,
  created_at timestamptz not null default now()
);

-- Seed network circles (idempotent)
insert into network_circles (slug, name, description, criteria) values
  ('operators-1m', 'Established operators', 'Private circle for owners of operating companies.', 'Verified operating business; membership in good standing.'),
  ('industry-trades', 'Trades and field services', 'Owners in roofing, HVAC, plumbing, and construction.', 'Industry match; mutual consent for introductions.'),
  ('industry-real-estate', 'Real estate operators', 'Investors, brokerages, and land operators.', 'Industry match; mutual consent for introductions.'),
  ('founding', 'Founding cohort', 'Permanent recognition for the founding membership cohort.', 'Founding membership; recognition is not purchasable.')
on conflict (slug) do nothing;

-- RLS for new tenant tables
do $$
declare t text;
begin
  foreach t in array array[
    'company_facts','connections','investigations','hypotheses','recommendations',
    'approvals','executions','outcomes','academy_runs','csm_assignments',
    'onboarding_plans','achievements','audit_events'
  ] loop
    execute format('alter table %I enable row level security', t);
    execute format('drop policy if exists tenant_isolation on %I', t);
    execute format(
      'create policy tenant_isolation on %I using (org_id = public.current_org_id()) with check (org_id = public.current_org_id())', t);
    execute format('grant select, insert, update, delete on %I to authenticated', t);
  end loop;
end $$;

alter table network_circles enable row level security;
drop policy if exists network_circles_read on network_circles;
create policy network_circles_read on network_circles for select using (true);
grant select on network_circles to authenticated, anon;
