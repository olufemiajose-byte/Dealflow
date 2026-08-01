-- DealFlow core schema.
-- The heartbeat lives here: every deal carries a score, an owner, a probability,
-- and a next action. score, probability, and owner_user_id are NOT NULL by design.
-- Asset-class specifics live in role configs and modules, never in this core engine.

create extension if not exists pgcrypto;

-- Enums -----------------------------------------------------------------------

do $$ begin
  create type deal_stage as enum (
    'opportunity', 'qualification', 'analysis', 'offer', 'negotiation',
    'contract', 'due_diligence', 'closing', 'disposition',
    'closed_won', 'closed_lost', 'filtered_out'
  );
exception when duplicate_object then null; end $$;

do $$ begin
  create type contact_type as enum (
    'seller', 'buyer', 'owner', 'tenant', 'client', 'broker', 'lender', 'vendor'
  );
exception when duplicate_object then null; end $$;

do $$ begin
  create type task_source as enum ('user', 'automation', 'ai');
exception when duplicate_object then null; end $$;

do $$ begin
  create type activity_type as enum (
    'call', 'sms', 'email', 'mail', 'meeting', 'note', 'stage_change', 'automation', 'ai_action'
  );
exception when duplicate_object then null; end $$;

do $$ begin
  create type campaign_channel as enum ('sms', 'mail', 'email');
exception when duplicate_object then null; end $$;

do $$ begin
  create type knowledge_kind as enum ('transcript', 'document', 'lesson', 'correction', 'sop', 'criteria');
exception when duplicate_object then null; end $$;

-- Tenancy ---------------------------------------------------------------------

create table if not exists organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  plan text not null default 'founder',
  created_at timestamptz not null default now()
);

create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  email text not null unique,
  full_name text not null default '',
  role_key text not null default 'unassigned',
  password_hash text,
  created_at timestamptz not null default now()
);
create index if not exists idx_users_org on users(org_id);

create table if not exists profiles (
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  role_key text not null default 'unassigned',
  secondary_roles jsonb not null default '[]',
  markets jsonb not null default '[]',
  goals jsonb not null default '{}',
  experience_level text,
  team_size text,
  capital_range text,
  gci_level text,
  bottleneck text,
  acquisition_strategy text,
  exit_strategy text,
  replaced_software jsonb not null default '[]',
  buy_box jsonb not null default '{}',
  module_flags jsonb not null default '{}',
  onboarding_transcript jsonb not null default '[]',
  completed_at timestamptz,
  primary key (org_id, user_id)
);

-- Core records ----------------------------------------------------------------

create table if not exists properties (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  apn text,
  address text,
  city text,
  state text,
  zip text,
  county text,
  lat double precision,
  lng double precision,
  acreage numeric,
  property_type text,
  geometry jsonb,
  datatree_payload jsonb,
  datatree_fetched_at timestamptz,
  flood_zone text,
  wetlands boolean,
  slope_flag text,
  utilities jsonb,
  last_sale_price numeric,
  last_sale_date date,
  assessed_value numeric,
  owner_name text,
  owner_mailing_address text,
  created_at timestamptz not null default now()
);
create index if not exists idx_properties_org on properties(org_id);
create index if not exists idx_properties_apn on properties(org_id, apn);

create table if not exists contacts (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  first_name text not null default '',
  last_name text not null default '',
  phone text,
  email text,
  mailing_address text,
  contact_type contact_type not null default 'seller',
  last_contacted_at timestamptz,
  buy_criteria jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create index if not exists idx_contacts_org on contacts(org_id);
create index if not exists idx_contacts_type on contacts(org_id, contact_type);

-- The deal object is asset-class agnostic. role_context carries the role that
-- created it; pillar places it in the five-pillar OS; everything specific to a
-- vertical lives in role configs.
create table if not exists deals (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  title text not null,
  role_context text not null default 'unassigned',
  pillar text not null default 'acquire',
  stage deal_stage not null default 'opportunity',
  property_id uuid references properties(id) on delete set null,
  primary_contact_id uuid references contacts(id) on delete set null,
  value numeric,
  score int not null default 50 check (score between 0 and 100),
  probability numeric not null default 0.5 check (probability between 0 and 1),
  next_action text,
  next_action_due date,
  owner_user_id uuid not null references users(id),
  status text not null default 'active',
  source_channel text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists idx_deals_org on deals(org_id);
create index if not exists idx_deals_stage on deals(org_id, stage);
create index if not exists idx_deals_owner on deals(owner_user_id);
create index if not exists idx_deals_updated on deals(org_id, updated_at);

create table if not exists tasks (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  deal_id uuid references deals(id) on delete cascade,
  title text not null,
  done boolean not null default false,
  due_date date,
  assigned_user_id uuid references users(id),
  source task_source not null default 'user',
  created_at timestamptz not null default now()
);
create index if not exists idx_tasks_org on tasks(org_id);
create index if not exists idx_tasks_deal on tasks(deal_id);
create index if not exists idx_tasks_due on tasks(org_id, done, due_date);

create table if not exists notes (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  deal_id uuid references deals(id) on delete cascade,
  contact_id uuid references contacts(id) on delete cascade,
  body text not null,
  created_by uuid references users(id),
  created_at timestamptz not null default now()
);
create index if not exists idx_notes_org on notes(org_id);
create index if not exists idx_notes_deal on notes(deal_id);

create table if not exists document_templates (
  id uuid primary key default gen_random_uuid(),
  org_id uuid references organizations(id) on delete cascade, -- null = global seed
  role_key text not null,
  doc_type text not null,
  title text not null,
  body_template text not null,
  created_at timestamptz not null default now()
);
create index if not exists idx_doc_templates_role on document_templates(role_key);

create table if not exists documents (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  deal_id uuid references deals(id) on delete cascade,
  doc_type text not null default 'document',
  title text not null,
  storage_path text,
  body text,
  generated boolean not null default false,
  template_key text,
  created_at timestamptz not null default now()
);
create index if not exists idx_documents_org on documents(org_id);
create index if not exists idx_documents_deal on documents(deal_id);

create table if not exists activities (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  deal_id uuid references deals(id) on delete cascade,
  contact_id uuid references contacts(id) on delete set null,
  type activity_type not null,
  summary text not null,
  created_by uuid references users(id),
  created_at timestamptz not null default now()
);
create index if not exists idx_activities_org on activities(org_id, created_at);
create index if not exists idx_activities_deal on activities(deal_id);

create table if not exists briefings (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  briefing_date date not null,
  body jsonb not null,
  created_at timestamptz not null default now(),
  unique (org_id, user_id, briefing_date)
);

create table if not exists campaigns (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  channel campaign_channel not null,
  name text not null,
  status text not null default 'draft',
  stats jsonb not null default '{}',
  pieces jsonb not null default '[]',
  created_at timestamptz not null default now()
);
create index if not exists idx_campaigns_org on campaigns(org_id);

create table if not exists knowledge_items (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  kind knowledge_kind not null,
  content text not null,
  source_ref text,
  created_at timestamptz not null default now()
);
create index if not exists idx_knowledge_org on knowledge_items(org_id, kind);

create table if not exists kpi_snapshots (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  snapshot_date date not null,
  metrics jsonb not null,
  created_at timestamptz not null default now(),
  unique (org_id, snapshot_date)
);

create table if not exists watch_rule_events (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  rule_key text not null,
  deal_id uuid references deals(id) on delete cascade,
  contact_id uuid references contacts(id) on delete cascade,
  fired_at timestamptz not null default now(),
  resolved_at timestamptz
);
create index if not exists idx_watch_events_org on watch_rule_events(org_id, fired_at);

-- Automation toggles, one row per org per automation key.
create table if not exists automation_settings (
  org_id uuid not null references organizations(id) on delete cascade,
  automation_key text not null,
  enabled boolean not null default true,
  updated_at timestamptz not null default now(),
  primary key (org_id, automation_key)
);

-- Weekly reports and any future generated reports.
create table if not exists reports (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  kind text not null default 'weekly',
  report_date date not null,
  body jsonb not null,
  created_at timestamptz not null default now(),
  unique (org_id, kind, report_date)
);

-- Per-user AI token metering, stored daily.
create table if not exists ai_usage (
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  usage_date date not null,
  model text not null default '',
  input_tokens bigint not null default 0,
  output_tokens bigint not null default 0,
  requests int not null default 0,
  primary key (org_id, user_id, usage_date, model)
);

-- Triggers --------------------------------------------------------------------

create or replace function set_updated_at() returns trigger
language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end $$;

drop trigger if exists trg_deals_updated_at on deals;
create trigger trg_deals_updated_at before update on deals
  for each row execute function set_updated_at();

-- Stage transitions write activity rows automatically.
create or replace function log_stage_change() returns trigger
language plpgsql as $$
begin
  if old.stage is distinct from new.stage then
    insert into activities (org_id, deal_id, type, summary, created_by)
    values (new.org_id, new.id, 'stage_change',
            'Stage moved from ' || old.stage || ' to ' || new.stage,
            new.owner_user_id);
  end if;
  return new;
end $$;

drop trigger if exists trg_deals_stage_change on deals;
create trigger trg_deals_stage_change after update on deals
  for each row execute function log_stage_change();
