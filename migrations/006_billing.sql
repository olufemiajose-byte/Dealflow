-- Subscription billing hooks. Stripe owns payment state; we mirror the plan.
alter table organizations add column if not exists stripe_customer_id text;
alter table organizations add column if not exists stripe_subscription_id text;
alter table organizations add column if not exists plan_renews_at timestamptz;
create index if not exists idx_orgs_stripe_customer on organizations(stripe_customer_id);

-- Carrier correlation: Twilio SIDs on calls so status webhooks resolve rows.
alter table calls add column if not exists provider_sid text;
create index if not exists idx_calls_provider_sid on calls(provider_sid);
