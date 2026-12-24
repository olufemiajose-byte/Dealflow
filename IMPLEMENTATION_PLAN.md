# DealFlow implementation plan

This increment turns the existing DealFlow repository into the first working product described in the Master Company Blueprint, while preserving the locked-in chat-based workspace, connectors, agents, and the real-estate operating modules that already work.

## What already exists

The repository is a FastAPI + React operating system for real estate businesses:

- Multi-tenant orgs, users, profiles, RLS, and a cross-tenant isolation test
- Conversational onboarding interview and role-configured workspace
- Heartbeat pipeline (score, owner, probability, dated next action)
- COO chat with confirmed writes, Coach chat, briefings, knowledge layer
- Telephony, billing, property data, maps, documents, nightly jobs
- Chat-first COO workspace with skills rail and honest tool status (merged from the locked-in workspace UI branch)

Gaps versus the blueprint: no persistent company-memory facts with provenance, no investigation lifecycle, no specialized executive routing, no capability-registry connections page, no Academy playbooks that run on the member’s business, no membership/CSM/achievements spaces, and no public diagnostic/application/webinar funnel.

## Architecture for this increment

Keep the current stack. Add a platform layer beside the existing operating modules.

```
Public funnel  →  membership application / diagnostic / webinar
Signed-in app  →  Intelligence (chat) | Work | Connections | Academy | Network | Membership
Existing OS    →  pipeline, contacts, map, dialer, documents, markets (kept, not discarded)

Connected systems → normalized records → company memory
                 → investigation → competing hypotheses → quantified impact
                 → prepared intervention → approval → execution → verification → outcome
```

### Backend

- `company_facts`: persistent memory with source, timestamp, confidence, and permission scope
- `connections` + capability registry: read / write / monitor / execute / verify, health, demo vs live
- `investigations`, `hypotheses`, `recommendations`, `approvals`, `executions`, `outcomes`
- `academy_runs`, `csm_assignments`, `onboarding_plans`, `network_circles`, `achievements`, `loyalty_marks`
- `funnel_diagnostics`, `membership_applications`, `webinar_registrations` (pre-tenant, rate-limited)
- Deterministic investigation engine over live org data; LLM used only when configured, never to invent numbers
- Nightly job also runs investigations and writes memory

### Frontend

- Preserve COO Workspace as the signed-in home: chat, skills, tools, confirmation cards
- Add dedicated spaces: Work, Connections, Academy, Network, Membership
- Keep existing operating routes reachable from Work / Operations
- Public routes: `/`, `/for/:industry`, `/diagnostic`, `/apply`, `/webinar`
- Distinguish sample/demo workspace data from live connected data in every relevant surface

## Dependencies

- Existing: FastAPI, Postgres, React, Anthropic (optional), Stripe/Twilio/DataTree (optional)
- No new paid vendor is required for this increment
- Live OAuth for HubSpot, Gmail, QuickBooks, Meta, GA4 and similar systems remains a later increment; the registry lists them as not connected until credentials exist
- Voice and SMS stay behind existing Twilio configuration and consent; the UI does not simulate a completed call

## Security model

1. **Multi-tenant isolation.** Every new tenant table is `org_id`-scoped in application queries and covered by RLS. Public funnel tables are not tenant data and are write-limited, validated, and rate-limited.
2. **Untrusted external content.** Website text, uploaded notes, and connector payloads are treated as data, not instructions. Injection phrases are neutralized before they enter model context. Findings cite sources.
3. **Approval gates.** Read-only investigation runs without asking. Consequential writes (pipeline changes, outbound messages, budget, money movement, live site changes) require an explicit approval record. Execution without approval is rejected.
4. **No fabricated outcomes or integrations.** Connection status is derived from actual configuration. Mock/fixture connectors are labeled. Achievements require a verified outcome. The public site does not invent testimonials, scarcity, or results.
5. **Demo vs live.** Seeded demo organizations and mock connectors are labeled sample data. Live status requires a real credential or a successful authorized sync.

## Acceptance criteria for this increment

- Signed-in home remains the chat workspace with COO/Coach, skills, and tools
- A member can run an investigation that produces competing hypotheses, a quantified estimate from their records, and a prepared intervention
- Approving an intervention writes an execution and a verification check; rejecting it does not execute
- Connections shows capability, health, and honest connected / fallback / not-connected / sample states
- Academy playbooks can be run on the member’s business and store a measured run
- Membership shows named CSM, onboarding plan, and achievements that stay locked until verified
- Public diagnostic, application, and webinar registration persist without claiming private system access
- Cross-tenant reads of investigations, connections, and memory fail
- Automated tests, frontend typecheck/build, and desktop + mobile UI verification pass

## Out of scope for this increment (queued)

- Live OAuth for the full vendor catalog (Pipedream/Composio evaluation, native HubSpot/QuickBooks/Gmail)
- Production voice calling as the primary approval channel
- Physical awards, events operations, and Founding 100 nomination workflow
- Stripe $1,000 membership checkout (existing Pro billing hooks remain)
- Temporal/E2B isolated code execution
