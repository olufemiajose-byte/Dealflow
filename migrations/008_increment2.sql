-- Increment 2: encrypted connections, source records, metrics, routines, network, threads.

alter table connections add column if not exists authorized_user_id uuid references users(id) on delete set null;
alter table connections add column if not exists last_synced_at timestamptz;
alter table connections add column if not exists synced_record_count int not null default 0;
alter table connections add column if not exists webhook_secret_encrypted text;
alter table connections add column if not exists oauth_state text;

create table if not exists connection_credentials (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  connection_id uuid not null references connections(id) on delete cascade,
  provider text not null,
  credential_kind text not null, -- oauth | api_key
  ciphertext text not null,
  key_version text not null default 'v1',
  expires_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, provider)
);
create index if not exists idx_connection_credentials_org on connection_credentials(org_id);

create table if not exists oauth_states (
  state text primary key,
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  provider text not null,
  redirect_uri text not null,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null
);

create table if not exists source_records (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  connection_id uuid references connections(id) on delete set null,
  provider text not null,
  record_type text not null,
  external_id text not null,
  idempotency_key text not null,
  payload jsonb not null default '{}',
  provenance jsonb not null default '{}',
  observed_at timestamptz not null default now(),
  unique (org_id, idempotency_key)
);
create index if not exists idx_source_records_org on source_records(org_id, provider, record_type);

create table if not exists metrics (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  metric_key text not null,
  metric_value numeric,
  unit text,
  period_start date,
  period_end date,
  source text not null,
  provenance jsonb not null default '{}',
  computed_at timestamptz not null default now(),
  unique (org_id, metric_key, period_start, period_end, source)
);
create index if not exists idx_metrics_org on metrics(org_id, metric_key);

create table if not exists csv_imports (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid references users(id) on delete set null,
  filename text not null,
  kind text not null,
  row_count int not null default 0,
  inserted_count int not null default 0,
  duplicate_count int not null default 0,
  status text not null default 'completed',
  created_at timestamptz not null default now()
);

create table if not exists autonomous_routines (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  routine_key text not null,
  title text not null,
  enabled boolean not null default true,
  quiet_hours_start int not null default 21,
  quiet_hours_end int not null default 7,
  threshold jsonb not null default '{}',
  last_run_at timestamptz,
  last_result jsonb not null default '{}',
  unique (org_id, routine_key)
);

create table if not exists chat_threads (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  title text not null default 'Intelligence thread',
  mode text not null default 'coo',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists idx_chat_threads_org on chat_threads(org_id, user_id, updated_at desc);

create table if not exists chat_thread_messages (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  thread_id uuid not null references chat_threads(id) on delete cascade,
  role text not null,
  content text not null,
  provenance jsonb not null default '{}',
  created_at timestamptz not null default now()
);

create table if not exists network_introductions (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  requested_by uuid references users(id) on delete set null,
  target_label text not null,
  circle_slug text,
  status text not null default 'pending', -- pending | accepted | declined
  created_at timestamptz not null default now()
);

create table if not exists network_events (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique,
  title text not null,
  starts_at timestamptz not null,
  location text not null,
  description text not null
);

create table if not exists network_rsvps (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  event_id uuid not null references network_events(id) on delete cascade,
  status text not null default 'going',
  unique (org_id, user_id, event_id)
);

create table if not exists company_profiles (
  org_id uuid primary key references organizations(id) on delete cascade,
  legal_name text,
  website text,
  industry text,
  annual_revenue numeric,
  employees int,
  goals text,
  constraints text,
  updated_at timestamptz not null default now()
);

insert into network_events (slug, title, starts_at, location, description) values
  ('csm-roundtable', 'Member CSM roundtable', now() + interval '12 days', 'Private video', 'Working session on current constraints and approved interventions.'),
  ('operators-dinner', 'Established operators dinner', now() + interval '28 days', 'By invitation', 'Private dinner for verified members. Attendance requires RSVP.')
on conflict (slug) do nothing;

do $$
declare t text;
begin
  foreach t in array array[
    'connection_credentials','source_records','metrics','csv_imports',
    'autonomous_routines','chat_threads','chat_thread_messages',
    'network_introductions','network_rsvps','company_profiles'
  ] loop
    execute format('alter table %I enable row level security', t);
    execute format('drop policy if exists tenant_isolation on %I', t);
    execute format(
      'create policy tenant_isolation on %I using (org_id = public.current_org_id()) with check (org_id = public.current_org_id())', t);
    execute format('grant select, insert, update, delete on %I to authenticated', t);
  end loop;
end $$;

alter table oauth_states enable row level security;
alter table network_events enable row level security;
drop policy if exists network_events_read on network_events;
create policy network_events_read on network_events for select using (true);
grant select on network_events to authenticated, anon;
