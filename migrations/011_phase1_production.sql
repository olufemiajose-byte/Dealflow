-- Phase 1 production core: honest tenancy, webhook idempotency, worker locks,
-- membership provisioning, telephony routing, and connection sync cursors.

alter table connections add column if not exists sync_cursor jsonb not null default '{}';

alter table membership_applications add column if not exists converted_org_id uuid references organizations(id) on delete set null;
alter table membership_applications add column if not exists converted_at timestamptz;

alter table proactive_settings add column if not exists owner_phone text;
alter table proactive_settings add column if not exists owner_email text;
alter table proactive_settings add column if not exists slack_webhook_url text;
alter table proactive_settings add column if not exists email_webhook_url text;

create table if not exists org_telephony (
  org_id uuid primary key references organizations(id) on delete cascade,
  phone_e164 text,
  messaging_service_sid text,
  updated_at timestamptz not null default now()
);
create unique index if not exists idx_org_telephony_phone
  on org_telephony (phone_e164) where phone_e164 is not null and phone_e164 <> '';
create unique index if not exists idx_org_telephony_msid
  on org_telephony (messaging_service_sid) where messaging_service_sid is not null and messaging_service_sid <> '';

create table if not exists stripe_events (
  event_id text primary key,
  event_type text not null,
  session_id text,
  processed_at timestamptz not null default now(),
  result jsonb not null default '{}'
);
create index if not exists idx_stripe_events_session on stripe_events(session_id);

create table if not exists memberships (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade unique,
  application_id uuid references membership_applications(id) on delete set null,
  plan text not null default 'flagship_1000',
  amount_cents int not null default 100000,
  currency text not null default 'usd',
  interval text not null default 'month',
  status text not null default 'active',
  stripe_customer_id text,
  stripe_subscription_id text,
  stripe_session_id text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists idx_memberships_session on memberships(stripe_session_id);

create table if not exists membership_invites (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid references users(id) on delete set null,
  email text not null,
  token text not null unique,
  status text not null default 'pending',
  created_at timestamptz not null default now(),
  accepted_at timestamptz
);
create index if not exists idx_membership_invites_org on membership_invites(org_id);

create table if not exists worker_locks (
  lock_key text primary key,
  org_id uuid references organizations(id) on delete cascade,
  window_key text not null,
  acquired_at timestamptz not null default now(),
  expires_at timestamptz not null
);
create index if not exists idx_worker_locks_org on worker_locks(org_id, window_key);

create table if not exists webhook_receipts (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  provider text not null,
  event_id text not null,
  payload jsonb not null default '{}',
  created_at timestamptz not null default now(),
  unique (org_id, provider, event_id)
);

do $$
declare t text;
begin
  foreach t in array array[
    'org_telephony','memberships','membership_invites','webhook_receipts'
  ] loop
    execute format('alter table %I enable row level security', t);
    execute format('drop policy if exists tenant_isolation on %I', t);
    execute format(
      'create policy tenant_isolation on %I using (org_id = public.current_org_id()) with check (org_id = public.current_org_id())', t);
    execute format('grant select, insert, update, delete on %I to authenticated', t);
  end loop;
end $$;

alter table stripe_events enable row level security;
alter table worker_locks enable row level security;
