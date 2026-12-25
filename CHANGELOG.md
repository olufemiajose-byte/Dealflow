# Changelog

## 2026-12-25 — Phase 2 brain, connectors, proactivity, security

### Added
- Deep paginated sync for the remaining 16 catalog providers, plus real Pipedream Connect and Composio HTTP adapters.
- Approval-gated external writes with remote read-back verification.
- Multi-department Brain, live competing explanations, isolated Python sandbox, hybrid vector/FTS memory, and SSRF-safe funnel audit.
- Two-way WhatsApp, SMS, iMessage, Slack, email, and executive voice approval.
- Non-owner Postgres RLS role, fail-closed production secrets, distributed rate limits, SSRF fencing, and prompt-injection delimiters.

## 2026-12-24 — Phase 1 production core

### Fixed
- Nightly no longer overwrites stored org HubSpot or Stripe credentials from host environment status.
- Workspace data mode is labeled `sample`, `csv`, `live`, or `none` from real synced provider records.
- Inbound SMS resolves the workspace from the Twilio destination number or Messaging Service SID.
- Connection webhooks require HMAC or shared-secret verification, persist events idempotently, and evaluate triggers.
- `/api/health` checks Postgres with `SELECT 1`.
- Chat voice dictation works because `Permissions-Policy` allows `microphone=(self)`.

### Added
- Deep paginated sync for Stripe, HubSpot, QuickBooks, and Gmail, with OAuth refresh and honest status for the remaining providers.
- Deterministic finance engine, 13-week cash forecast, multi-step tool calling, live investigation from source records, and an always-on worker.
- Stripe `$1,000` membership checkout now provisions the org, owner invite, membership, and onboarding plan idempotently.

## 2026-12-24 — Funnel visuals, video slots, and owner-facing copy

### Changed
- Public funnel copy now uses owner English: cash collected, leaked leads, stalled proposals, and fixes that wait for a yes.
- Landing visuals now include an illustrated iceberg, funnel waterfall, hub-and-spoke connections, live message threads, a five-part health scan, evidence bars, research radar, voice-call waveform, award plaques, and a cost scale bar.
- Faceless video slots sit under the hero, at the top of Use Cases, and inside the price justification. Drop a URL in `frontend/src/data/funnelMedia.ts` to go live.

## 2026-12-24 — Long-form public membership funnel

### Changed
- The public landing page is now a long-form membership funnel: disclaimer, counted capability index, three-minute apply band, numbered 01–10 walkthrough, eight use-case chapters, itemized offer, price justification, and ten executive FAQs.
- Header anchors now point to Capabilities, Use Cases, Membership, Diagnostic, Apply, and Member access.

## 2026-12-24 — Public funnel editorial elevation

### Changed
- Public landing, diagnostic, application, and briefing now use a centered luxury editorial layout: obsidian canvas, warm ivory type, and a Concierge workspace preview with industry tabs in the frame.
- Diagnostic uses a split intake and executive-brief layout so the page stays balanced before and after results.
- Application confirmation includes the 30-day implementation brief and a membership enrollment action.

### Added
- `POST /api/membership/checkout` creates a Stripe Checkout Session when `STRIPE_SECRET_KEY` and `STRIPE_MEMBERSHIP_PRICE_ID` are set, and otherwise returns an honest unconfigured state.

## 2026-12-24 — Concierge Intelligence and horizontal identity

### Changed
- Default product identity is a horizontal operating partner for established businesses. Land investing remains an optional skill pack.
- Default sample workspace is Meridian Advisory, a labeled $12.4M professional-services company.
- Signed-in shell uses a thin header instead of a left sidebar.
- Intelligence home follows the Concierge layout: waveform, greeting, one finding, floating composer, and suggestion pills.
- Connections catalog covers the Section V business stack with honest not-connected states.
- Academy playbooks cover constraint, profit, revenue recovery, marketing, sales, 13-week cash, owner dependency, website diagnosis, and executive meeting prep.

## 2026-12-24 — Platform increment

### Added
- Persistent company memory with source, timestamp, confidence, and permission scope.
- Investigation lifecycle: competing hypotheses, quantified pipeline impact, prepared intervention, approval, execution, verification, and outcome records.
- Capability registry for connections, with honest connected / fallback / not-connected states and sample-vs-live labels.
- Signed-in spaces for Work, Connections, Academy, Network, and Membership, while keeping the chat-first COO workspace as home.
- Academy playbooks that run on the member’s business. Cash forecasting stays blocked until finance is connected.
- Named CSM assignment, onboarding plan, locked revenue awards, and time-based loyalty marks.
- Public funnel: industry pages, diagnostic, membership application, and briefing registration.
- Untrusted-content sanitization and public-URL checks for the diagnostic.
- Implementation plan, automated tests, and this changelog.

### Preserved
- Chat-first COO/Coach workspace, skills rail, confirmed writes, and existing operating modules (pipeline, contacts, map, documents, markets, dialer, messages).
- Multi-tenant RLS and existing auth, billing, telephony, and property connectors.

### Not in this increment
- Live OAuth for HubSpot, Gmail, QuickBooks, Meta, and GA4.
- Production voice approval calls.
- $1,000 membership checkout.
- Physical awards and event operations.
