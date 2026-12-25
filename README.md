# DealFlow

An intelligent partner for established businesses. DealFlow is a horizontal autonomous operating partner for $1M to $50M owners, with a $1,000 monthly private membership. Land investing is one optional industry skill pack, not the product identity.

Signed-in navigation is Intelligence, Work, Connections, Academy, Network, and Membership.

## The heartbeat

Every deal in the database carries, at all times:

1. A score (0 to 100)
2. An owner (a user)
3. A probability (0 to 1)
4. A next action with a due date

Score, probability, and owner are NOT NULL at the schema level. The nightly defect check flags any deal whose next action is missing or overdue, and the morning briefing surfaces it the same day. Everything else is built around this.

## Stack

FastAPI + Python 3.11, Anthropic API (Opus-class for reasoning and briefings, Sonnet-class for drafting), React + Vite + TypeScript, Supabase Postgres + Auth (+ pgvector), Mapbox GL JS, Render, Sentry.

## Repository layout

```
backend/          FastAPI app: routes, services, role_configs.json, nightly jobs
backend/tests/    RLS cross-tenant proof, heartbeat, role config, DataTree tests
frontend/         React app (dark V4 theme, feature-gated navigation)
migrations/       SQL migrations, applied in order by scripts/migrate.py
scripts/          migrate.py, seed_demo.py
render.yaml       Render blueprint: web service + always-on worker + nightly cron
```

## Run locally, from scratch

Requires Python 3.11+, Node 20+, and Postgres 14+ (16 recommended).

```bash
# 1. Database
createdb dealflow

# 2. Environment
cp .env.example .env
# set DATABASE_URL to your local database; leave AUTH_MODE=dev and DATATREE_MOCK=true

# 3. Backend
pip install -r backend/requirements.txt
python scripts/migrate.py

# 4. Frontend
cd frontend && npm install && npm run build && cd ..

# 5. Serve (FastAPI serves the API and the built frontend)
cd backend && python -m uvicorn app.main:app --port 8000
```

Open http://localhost:8000, sign up, and the AI interviews you. With no `ANTHROPIC_API_KEY` the interview runs a scripted sequence and every AI feature degrades to a deterministic fallback, so the entire journey works before any credentials load. Add the key and the interview, briefings, underwriting narratives, COO chat, and county audits go live.

Demo data (four orgs, one per deep role, password `demo-password-1`):

```bash
python scripts/seed_demo.py
# demo@dealflow.app is the default sample company, Meridian Advisory.
# demo-land@dealflow.app, demo-wholesale@dealflow.app,
# demo-broker@dealflow.app, demo-multifamily@dealflow.app
```

Tests (includes the cross-tenant RLS proof against your DATABASE_URL):

```bash
python -m pytest backend/tests
```

Nightly loop on demand:

```bash
cd backend && python -m app.jobs.nightly
```

## Deploy to Render + Supabase, from scratch

1. **Supabase**: create a project. In the SQL editor or via `psql`, note the connection string (Settings, Database). Enable the `vector` extension (Database, Extensions) for knowledge retrieval; the migration degrades gracefully without it.
2. **Migrate**: locally, set `DATABASE_URL` to the Supabase connection string and run `python scripts/migrate.py`.
3. **Auth**: in Supabase Auth settings, enable Email and Google providers. Copy the project URL, anon key, service role key, and JWT secret (Settings, API).
4. **Render**: create a Blueprint from this repo; `render.yaml` defines the web service and the nightly cron. Fill the `sync: false` env vars: `DATABASE_URL`, `ANTHROPIC_API_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `MAPBOX_TOKEN`, `SENTRY_DSN_BACKEND`, `SENTRY_DSN_FRONTEND`, and `DATATREE_API_KEY` when you have it (flip `DATATREE_MOCK` to `false` then).
5. **Verify**: `curl https://<your-app>.onrender.com/api/health` returns `{"ok": true, "db": "ok"}`. Sign up, complete the interview, land in your configured workspace with the first briefing waiting.
6. **Worker**: Render runs `python -m app.worker` as a dedicated background service for heartbeat, overnight sync, token refresh, and trigger evaluation.

## Security posture

- RLS on every tenant table, scoped to the caller's organization through `auth.uid()` or `app.org_id`. `backend/tests/test_rls_cross_tenant.py` proves org B cannot read or write org A from a non-owner role.
- The API connection uses `SET LOCAL ROLE dealflow_app` so table-owner bypass is closed. Apply `migrations/012_phase2_brain_security.sql` before starting Phase 2.
- All secrets live in env vars; the frontend receives only the auth mode, Supabase URL and anon key, Mapbox public token, and frontend Sentry DSN via `/api/config`.
- Pydantic validation on every endpoint, sliding-window rate limits per IP and per user (stricter on AI routes), security headers, structured JSON logging, per-user daily AI token metering.

## Go to market runbook

The code is complete for launch; the remaining distance is accounts and
registrations that only the business owner can create. In order:

1. **Hosting and data (day one)**: Supabase project + Render Blueprint as
   above. The app is live with auth, the full product, free satellite maps,
   and every AI surface in deterministic fallback.
2. **The AI (day one)**: `ANTHROPIC_API_KEY`. Interview, briefings, COO chat,
   underwriting narratives, county audits, call and SMS drafting go live.
3. **Phones and SMS (week one)**: Twilio account, buy a number, set
   `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`,
   `APP_BASE_URL`, and flip `TELEPHONY_MOCK=false`. Point the number's SMS
   webhook at `/api/webhooks/twilio/sms`. Outbound SMS, click-to-call, and
   the AI voice caller (turn-based over Twilio Voice) are already wired.
   **Register an A2P 10DLC campaign in the Twilio console before texting at
   volume; US carriers require it and approval takes days.** TCPA basics are
   enforced in code: DNC hard stops, STOP auto-opt-out, calling hours.
4. **Billing (when charging)**: Stripe account, a Pro price, set
   `STRIPE_SECRET_KEY`, `STRIPE_PRICE_ID_PRO`, and point a webhook at
   `/api/webhooks/stripe` (secret in `STRIPE_WEBHOOK_SECRET`). Checkout,
   portal, and plan mirroring are built. Public membership enrollment uses
   `POST /api/membership/checkout` and activates when `STRIPE_SECRET_KEY`
   and `STRIPE_MEMBERSHIP_PRICE_ID` are set.
5. **Property data (when contracted)**: `DATATREE_API_KEY` and
   `DATATREE_MOCK=false`. The connector normalizes live payloads into the
   same shape the whole app already runs on.
6. **Domain + Sentry**: point the domain at Render, set both Sentry DSNs.

What no code can shortcut: A2P/TCPA registration approval, DataTree
contracting, and live end-to-end carrier testing with a real number. Plan a
week of shakedown between credentials landing and charging customers.

## What is deliberately out

No real estate payment processing, ever; closings happen at title companies and brokerages. Stripe subscriptions, Twilio sending, email/calendar sync, and Lob mail fulfillment are out of this build with connector slots and schema hooks in place. The core deal engine is asset-class agnostic: everything vertical-specific lives in `backend/app/role_configs.json` and the role modules, never in the core.
