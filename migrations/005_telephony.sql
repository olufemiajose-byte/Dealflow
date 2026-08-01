-- The phone system: dialer sessions, calls, and SMS threads.
-- Three dialer modes on one engine:
--   power  Mojo-style: an auto-advancing queue the user burns through
--   agent  a human agent places one call at a time and logs the outcome
--   ai     the AI cold caller works the queue and writes transcripts
-- External carriage (Twilio) is a connector slot; TELEPHONY_MOCK runs the
-- whole system before credentials load. Compliance is first-class: DNC is a
-- hard stop on the contact record.

do $$ begin
  create type call_mode as enum ('power', 'agent', 'ai');
exception when duplicate_object then null; end $$;

do $$ begin
  create type call_disposition as enum (
    'no_answer', 'voicemail', 'busy', 'wrong_number', 'not_interested',
    'callback', 'interested', 'appointment', 'dnc', 'completed'
  );
exception when duplicate_object then null; end $$;

do $$ begin
  create type message_direction as enum ('inbound', 'outbound');
exception when duplicate_object then null; end $$;

alter table contacts add column if not exists dnc boolean not null default false;

create table if not exists call_sessions (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  mode call_mode not null default 'power',
  name text not null,
  script text,
  status text not null default 'active',
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  stats jsonb not null default '{}'
);
create index if not exists idx_call_sessions_org on call_sessions(org_id);

create table if not exists calls (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  session_id uuid references call_sessions(id) on delete cascade,
  contact_id uuid references contacts(id) on delete cascade,
  deal_id uuid references deals(id) on delete set null,
  mode call_mode not null default 'power',
  phone text,
  status text not null default 'queued',  -- queued, in_progress, done, skipped
  disposition call_disposition,
  duration_seconds int,
  notes text,
  transcript jsonb,
  ai_summary text,
  recording_url text,
  queue_position int,
  started_at timestamptz,
  ended_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists idx_calls_org on calls(org_id);
create index if not exists idx_calls_session on calls(session_id, queue_position);

create table if not exists messages (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references organizations(id) on delete cascade,
  contact_id uuid not null references contacts(id) on delete cascade,
  deal_id uuid references deals(id) on delete set null,
  direction message_direction not null,
  body text not null,
  status text not null default 'queued',  -- draft, queued, sent, delivered, received, failed
  channel text not null default 'sms',
  provider_sid text,
  created_by uuid references users(id),
  created_at timestamptz not null default now()
);
create index if not exists idx_messages_org on messages(org_id, created_at);
create index if not exists idx_messages_contact on messages(contact_id, created_at);

-- RLS, same posture as every tenant table.
do $$
declare t text;
begin
  foreach t in array array['call_sessions', 'calls', 'messages'] loop
    execute format('alter table %I enable row level security', t);
    execute format('drop policy if exists tenant_isolation on %I', t);
    execute format(
      'create policy tenant_isolation on %I using (org_id = public.current_org_id()) with check (org_id = public.current_org_id())', t);
    execute format('grant select, insert, update, delete on %I to authenticated', t);
  end loop;
end $$;
