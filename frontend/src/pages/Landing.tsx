// Long-form public membership funnel. Sample visuals are labeled previews.
// Honest membership page: no invented social proof, income guarantees, or scarcity.
import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import BrandMark from "../components/BrandMark";
import ProviderLogo from "../components/ProviderLogo";
import Waveform from "../components/Waveform";

const DEMOS = [
  {
    id: "roofing",
    label: "Roofing",
    finding: "Unsold estimates totaling $48,200 sat past 14 days with no dated follow-up.",
    explanations: [
      { status: "supported", text: "Proposals stalled after estimate delivery, before a second conversation." },
      { status: "rejected", text: "The constraint is only more paid traffic." },
      { status: "unknown", text: "Crew capacity cannot be confirmed without job-cost records." },
    ],
    intervention: "Prepare a follow-up sequence for unsold estimates and a job-profit review.",
    approval: "Owner approval is required before any outbound follow-up is sent.",
  },
  {
    id: "agency",
    label: "Agency",
    finding: "Retainer revenue grew, while $31,400 of monthly contribution leaked through unscoped change orders.",
    explanations: [
      { status: "supported", text: "Scope creep and utilization explain the margin gap." },
      { status: "rejected", text: "The issue is only a weaker close rate." },
      { status: "unknown", text: "True contribution margin needs authorized accounting data." },
    ],
    intervention: "Prepare a client-margin review and a scoped change-order checklist.",
    approval: "Owner approval is required before any client communication is drafted for send.",
  },
  {
    id: "real-estate",
    label: "Real Estate",
    finding: "$126,000 of pipeline value has no dated next action in 21 days.",
    explanations: [
      { status: "supported", text: "Idle opportunities lack a dated next action." },
      { status: "rejected", text: "The only path is buying more lists." },
      { status: "unknown", text: "Hold-period profit needs authorized finance records." },
    ],
    intervention: "Prepare a next-action sweep on stalled opportunities.",
    approval: "Owner approval is required before any pipeline write is executed.",
  },
  {
    id: "advisory",
    label: "Advisory",
    finding: "$19,800 in collections is more than 30 days past due while acquisition spend held flat.",
    explanations: [
      { status: "supported", text: "Collections slipped while acquisition spend stayed stable." },
      { status: "rejected", text: "Sales conversion deteriorated." },
      { status: "unknown", text: "Delivery capacity needs authorized utilization data." },
    ],
    intervention: "Prepare a collections follow-up and a morning constraint brief.",
    approval: "Owner approval is required before any collections outreach is sent.",
  },
] as const;

const LOGOS = [
  ["stripe", "Stripe"],
  ["quickbooks", "QuickBooks"],
  ["hubspot", "HubSpot"],
  ["gohighlevel", "GoHighLevel"],
  ["close", "Close"],
  ["meta_ads", "Meta Ads"],
  ["google_ads", "Google Ads"],
  ["ga4", "GA4"],
  ["slack", "Slack"],
  ["gmail", "Gmail"],
  ["twilio", "Twilio"],
  ["notion", "Notion"],
] as const;

const CAPABILITIES = [
  ["Ask DealFlow", "8", [
    "Persistent company memory",
    "Specialized CEO/CFO/CRO/CMO/COO lenses",
    "Competing-explanation analysis",
    "Reads files, CSVs & P&Ls",
    "Live website & funnel diagnosis",
    "Shows evidence on demand",
    "Sets verification dates",
    "Never guesses financial math",
  ]],
  ["Ads & Acquisition", "6", [
    "Connects Meta & Google Ads",
    "Reconciles spend vs. collected cash",
    "Spots creative fatigue & funnel drops",
    "Audits landing & mobile forms",
    "Drafts corrective interventions",
    "Asks before any live change",
  ]],
  ["Your Business Stack", "6", [
    "Stripe, QuickBooks, Xero, Whop",
    "HubSpot, GoHighLevel, Close, Salesforce",
    "GA4 & PostHog",
    "Gmail, Outlook, Slack, Twilio",
    "1,000+ more via Pipedream & Composio",
    "CSV snapshot import on day one",
  ]],
  ["Autonomous Heartbeat", "6", [
    "Twice-daily 9 AM & 3 PM Heartbeat",
    "Overnight diagnostic scans",
    "Real-time event triggers",
    "Materiality dollar thresholds",
    "Quiet hours & anti-noise discipline",
    "Stays silent when nothing moved",
  ]],
  ["Proactive Escalations", "6", [
    "In-app executive briefings",
    "SMS & WhatsApp alerts",
    "Slack & email summaries",
    "Proactive executive voice call briefs",
    "Explicit approval scope & risk",
    "Full audit trail of every decision",
  ]],
  ["Execution & Verification", "6", [
    "Sandboxed Python analytical calculations",
    "Approval-gated write actions",
    "Task & intervention creation",
    "Scheduled outcome verification",
    "Measured collected-cash attribution",
    "Continuous memory updates",
  ]],
  ["Deep Research", "6", [
    "Competitor pricing & offers",
    "Public positioning & ads",
    "Customer journey teardowns",
    "Market & vertical benchmarks",
    "Review & objection mining",
    "Historical competitor log",
  ]],
  ["DealFlow Academy", "5", [
    "Executable strategy playbooks",
    "One-click “Run on my business”",
    "Prerequisites & permission checks",
    "Vertical skill packs (Roofing, HVAC, Agency, Real Estate, E-commerce, Advisory)",
    "Measured playbook outcomes",
  ]],
  ["Named Human CSM", "5", [
    "Day 1 discovery & goal mapping",
    "Done-with-you integration setup",
    "30-day implementation plan",
    "Weekly progress reviews",
    "Specialist escalation when needed",
  ]],
  ["Private Owner Network", "5", [
    "Revenue-tiered peer circles",
    "Mutual-consent introductions",
    "Private founder dinners & roundtables",
    "$1M–$1B verified achievement awards",
    "6-month & multi-year loyalty recognition",
  ]],
] as const;

const FAQS = [
  ["How is this different from ChatGPT or Claude?", "Those tools answer the question in front of them. DealFlow keeps company memory, reads authorized finance, CRM, ads, and operations records, tests competing explanations, prepares the intervention, and waits for your approval before any external write."],
  ["Is this just a chatbot or a pretty dashboard?", "No. The signed-in product is an operating workspace: Intelligence, Work, Connections, Academy, Network, and Membership, with a named CSM. Chat is the interface. Investigation, approval, execution, and verification are the work."],
  ["Do I need to be technical to connect my systems?", "No. A named CSM runs done-with-you setup. You authorize the systems you already use. CSV snapshot import is available on day one when a live connection is not ready."],
  ["Will DealFlow ever send emails, change ads, or touch my CRM without my approval?", "No. Connections are read-only by default. Every external write waits for owner approval, with scope and risk shown before execution."],
  ["What if I only have one specific bottleneck right now?", "That is the usual starting point. DealFlow isolates the binding constraint first—follow-up, collections, margin, funnel leak, or capacity—before recommending more spend."],
  ["What does my named CSM actually do vs. what DealFlow does?", "DealFlow investigates, prepares, executes approved work, and verifies. Your CSM maps goals, runs done-with-you setup, reviews progress weekly, and escalates to a specialist when the work needs a human."],
  ["How does proactivity avoid spamming me with notifications?", "Heartbeat runs at 9 AM and 3 PM, uses materiality dollar thresholds, respects quiet hours, and stays silent when nothing moved."],
  ["What industries does DealFlow work for?", "Established product and service businesses. Vertical skill packs cover Roofing, Plumbing & HVAC, Agency, Real Estate, E-commerce, and Advisory. Land investing is one optional pack, not the product identity."],
  ["How much is it, and what if I want to cancel?", "Membership is $1,000 per month, $12,000 per year. There is no long-term lock-in. Cancel anytime."],
  ["How quickly do we get set up after applying?", "After fit is confirmed, Day 1 is CSM discovery. Core connections follow in the first days. The first investigation and approval-gated intervention sit inside the 30-day implementation plan."],
] as const;

const PLAYBOOKS = [
  "Find the binding constraint",
  "Recover stalled proposals",
  "Audit ad spend vs. collections",
  "Build 13-week cash forecast",
  "Diagnose funnel drop-off",
  "Reduce owner dependency",
] as const;

const VERTICALS = [
  ["Roofing", "Unsold estimates and job margin"],
  ["Plumbing & HVAC", "Dispatch utilization and maintenance renewals"],
  ["Agencies", "Client margin, scope creep, and churn"],
  ["Real Estate & Land Investing", "Seller follow-up and capital hold period"],
  ["E-commerce", "Contribution margin and creative fatigue"],
  ["Advisory / Consulting", "Collections and delivery capacity"],
] as const;

const AWARDS = ["$1M", "$5M", "$10M", "$20M", "$50M", "$100M", "$500M", "$1B"] as const;
const LOYALTY = ["6 mo", "1 yr", "2 yr", "5 yr", "10 yr"] as const;

const VALUE_STACK = [
  "Executive Intelligence with persistent company memory",
  "90-day scaling plan and executable playbooks",
  "20+ native integrations and 1,000+ more via Pipedream & Composio",
  "Named human CSM and done-with-you onboarding",
  "Autonomous Heartbeat and proactive escalations",
  "DealFlow Academy",
  "Private owner network and verified achievement awards",
] as const;

function WorkspacePreview({
  demoId,
  onDemoChange,
}: {
  demoId: string;
  onDemoChange: (id: (typeof DEMOS)[number]["id"]) => void;
}) {
  const demo = useMemo(() => DEMOS.find((d) => d.id === demoId) || DEMOS[0], [demoId]);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [sent, setSent] = useState("");

  return (
    <div className="concierge-frame" aria-label="DealFlow Concierge workspace preview">
      <div className="concierge-frame-bar">
        <span className="concierge-frame-brand">DealFlow</span>
        <div className="concierge-tabs" role="tablist" aria-label="Industry preview">
          {DEMOS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={demoId === item.id}
              className={`concierge-tab${demoId === item.id ? " on" : ""}`}
              onClick={() => {
                onDemoChange(item.id);
                setOpen(false);
                setSent("");
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
        <span className="concierge-frame-meta">Intelligence</span>
      </div>
      <div className="concierge-frame-body">
        <p className="sample-tag">Sample preview</p>
        <Waveform />
        <h2 className="concierge-frame-greeting">Good morning.</h2>
        <article className="concierge-frame-finding">
          <p>{demo.finding}</p>
          <button
            type="button"
            className="evidence-toggle"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? "Hide evidence" : "View evidence"}
          </button>
          <div className={`evidence-panel${open ? " open" : ""}`}>
            <p className="evidence-label">Competing explanations</p>
            {demo.explanations.map((item) => (
              <p key={item.text} className="evidence-line">
                <span>{item.status}</span> {item.text}
              </p>
            ))}
            <p><strong>Prepared intervention.</strong> {demo.intervention}</p>
            <p><strong>Approval gate.</strong> {demo.approval}</p>
          </div>
        </article>
        {sent && <p className="preview-reply">DealFlow can investigate that against connected records after membership is authorized.</p>}
        <form
          className="concierge-ask"
          onSubmit={(e) => {
            e.preventDefault();
            if (!draft.trim()) return;
            setSent(draft.trim());
            setDraft("");
          }}
        >
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Ask DealFlow anything…"
            aria-label="Ask DealFlow anything"
          />
          <button className="send-orb" type="submit" aria-label="Send">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
              <path d="M12 19V5M6 11l6-6 6 6" />
            </svg>
          </button>
        </form>
      </div>
    </div>
  );
}

function MockCard({ kicker, title, children }: { kicker: string; title: string; children: ReactNode }) {
  return (
    <article className="mock-card">
      <p className="sample-tag">{kicker}</p>
      <h3>{title}</h3>
      {children}
    </article>
  );
}

function WalkthroughRow({
  num,
  title,
  copy,
  visual,
  flip,
}: {
  num: string;
  title: string;
  copy: ReactNode;
  visual: ReactNode;
  flip?: boolean;
}) {
  return (
    <article className={`walk-row${flip ? " flip" : ""}`}>
      <div className="walk-copy">
        <p className="walk-num">{num}</p>
        <h3>{title}</h3>
        {typeof copy === "string" ? <p>{copy}</p> : copy}
      </div>
      <div className="walk-visual">{visual}</div>
    </article>
  );
}

export default function Landing() {
  const [demoId, setDemoId] = useState<(typeof DEMOS)[number]["id"]>("roofing");

  return (
    <div className="public-shell funnel-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <a href="#capabilities">Capabilities</a>
          <a href="#use-cases">Use Cases</a>
          <a href="#membership">Membership</a>
          <Link to="/diagnostic">Diagnostic</Link>
          <Link to="/apply">Apply</Link>
          <Link to="/login">Member access</Link>
        </nav>
      </header>

      <section className="funnel-hero">
        <div className="funnel-hero-copy">
          <p className="public-kicker">Private membership · $1,000 / month</p>
          <h1>An intelligent partner for your entire business.</h1>
          <p className="funnel-subhead">
            DealFlow connects to your finance, CRM, ads, and operations, investigates where money is leaking,
            prepares the fix, and executes with your approval—backed by a named customer-success lead.
          </p>
          <div className="public-cta funnel-cta-row">
            <Link to="/diagnostic" className="primary public-btn">Run free diagnostic</Link>
            <Link to="/apply" className="public-btn">Apply for membership</Link>
          </div>
        </div>
        <WorkspacePreview demoId={demoId} onDemoChange={setDemoId} />
      </section>

      <section className="funnel-section logo-band">
        <div className="logo-marquee" aria-label="Integration ecosystem">
          <div className="logo-track">
            {[...LOGOS, ...LOGOS].map(([id, name], i) => (
              <span key={`${id}-${i}`} className="logo-chip">
                <ProviderLogo provider={id} badge />
                <span>{name}</span>
              </span>
            ))}
          </div>
        </div>
        <p className="funnel-caption">
          Stripe, QuickBooks, HubSpot, GoHighLevel, Close, Meta Ads, Google Ads, GA4, Slack, Gmail, Twilio, Notion,
          and 1,000+ more via Pipedream &amp; Composio. Read-only by default; approval required for every external write.
        </p>
      </section>

      <section className="funnel-section disclaimer-band">
        <details className="disclaimer-bar">
          <summary>Straight talk &amp; disclaimer</summary>
          <p>
            DealFlow does not guarantee financial results. It works best for action-taking $1M–$50M owners who connect
            their real systems and execute. DealFlow never invents outcomes and never takes unapproved writes.
            Sample previews on this page are labeled. They are not live member results.
          </p>
        </details>
      </section>

      <section className="funnel-section" id="capabilities">
        <p className="public-kicker">DealFlow Capabilities</p>
        <h2>A complete operating index, with exact counts.</h2>
        <p className="funnel-caption">Ten capability groups. Fifty-nine named jobs. Every item below is a concrete operating action, not a slogan.</p>
        <div className="capability-index">
          {CAPABILITIES.map(([title, count, items]) => (
            <article key={title}>
              <header>
                <h3>{title}</h3>
                <span>{count}</span>
              </header>
              <ul>
                {items.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </article>
          ))}
        </div>
      </section>

      <section className="funnel-section apply-band">
        <p className="public-kicker">Apply in three minutes</p>
        <h2>Built for established $1M–$50M product and service businesses looking to solve their real operating constraints.</h2>
        <ol className="apply-steps-long">
          <li><span>01</span> A few questions about your business</li>
          <li><span>02</span> Finish, and our team reviews fit &amp; prepares your 30-day brief</li>
          <li><span>03</span> Not the right fit yet? We tell you plainly, and we don’t pitch you.</li>
        </ol>
        <div className="public-cta funnel-cta-row">
          <Link to="/apply" className="primary public-btn">Apply in 3 minutes</Link>
          <Link to="/diagnostic" className="public-btn">Run free diagnostic</Link>
        </div>
      </section>

      <section className="funnel-section walk-stack" id="membership">
        <p className="public-kicker">Membership</p>
        <h2>Everything you get when you join</h2>

        <WalkthroughRow
          num="01"
          title="Executive Intelligence (Not a Chatbot)"
          copy={(
            <>
              <p>Generic AI waits for a prompt, guesses from the public web, and forgets yesterday. That is the part above the water: a fluent answer with no company memory and no authorized records.</p>
              <p>DealFlow works below the water. It keeps persistent company memory, reads normalized finance, CRM, and ads records, applies CEO, CFO, CRO, CMO, and COO lenses, tests competing hypotheses, and records verified outcomes. Chat is the interface. The operating record is the product.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Iceberg comparison">
              <div className="iceberg">
                <div>
                  <p className="evidence-label">Above the water · generic AI</p>
                  <ul>
                    <li>Waits for prompts</li>
                    <li>Guesses from the public web</li>
                    <li>Forgets yesterday</li>
                  </ul>
                </div>
                <div>
                  <p className="evidence-label">Below the water · DealFlow</p>
                  <ul>
                    <li>Persistent company memory</li>
                    <li>Normalized finance, CRM, and ads records</li>
                    <li>CEO, CFO, CRO, CMO, and COO lenses</li>
                    <li>Competing-hypothesis testing</li>
                    <li>Verified outcomes</li>
                  </ul>
                </div>
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="02"
          title="Day-1 Onboarding with Your Named CSM"
          copy={(
            <>
              <p>Day 1 is a working session with your named CSM, not a self-serve setup wizard. Goals, constraints, and the systems you already run are mapped before DealFlow is asked to investigate.</p>
              <p>The output is a 30-day implementation plan: what will be connected, what the baseline investigation will test, and which writes stay gated until you approve them.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Onboarding card">
              <ol className="mock-steps">
                <li>Business goals</li>
                <li>System connections</li>
                <li>Baseline investigation</li>
                <li>30-day implementation plan</li>
              </ol>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="03"
          title="The Complete 90-Day Constraint & Scaling Plan"
          copy={(
            <>
              <p>The 90-day plan starts with deterministic funnel math, then names the levers in the order they actually bind. Sample figures beside this copy are illustrative. They are not a forecast, a benchmark, or a promise.</p>
              <p>Weeks 1–4 isolate and repair the constraint. Weeks 5–8 scale only the channel that held. Weeks 9–12 add the second lever. The most expensive mistake is scaling ad spend before the mobile funnel leak is fixed.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview · illustrative math" title="90-day constraint plan">
              <p className="funnel-math">Leads 120 → Qualified 36 (30%) → Proposals 25 (70%) → Closed 8 (32%)</p>
              <ol className="mock-steps">
                <li>01 Isolate the binding constraint</li>
                <li>02 Repair the leaking stage</li>
                <li>03 Verify collected cash</li>
                <li>04 Scale only after the constraint holds</li>
              </ol>
              <p>Weeks 1–4 set up and fix the constraint. Weeks 5–8 scale the working channel. Weeks 9–12 add the second lever.</p>
              <p className="mock-warn">Biggest mistake to avoid: scaling ad spend before fixing the mobile funnel leak.</p>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="04"
          title="Done-With-You Integration Setup"
          copy={(
            <>
              <p>Your CSM runs done-with-you setup across the stack you already pay for: payments, books, CRM, ads, analytics, inbox, and messaging. Authentication is never simulated. A missing connection stays labeled as missing.</p>
              <p>Reads come first. Every external write shows scope and risk, then waits. CSV snapshot import is available on day one when a live connection is not ready.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Connect your stack">
              <div className="connect-grid">
                {[
                  ["stripe", "Stripe"],
                  ["quickbooks", "QuickBooks"],
                  ["gohighlevel", "GoHighLevel"],
                  ["hubspot", "HubSpot"],
                  ["meta_ads", "Meta Ads"],
                  ["gmail", "Gmail"],
                ].map(([id, name]) => (
                  <div key={id} className="connect-chip">
                    <ProviderLogo provider={id} badge />
                    <div>
                      <strong>{name}</strong>
                      <span>Read · Write with approval</span>
                    </div>
                  </div>
                ))}
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="05"
          title="Weekly Implementation & CSM Accountability"
          copy={(
            <>
              <p>Implementation is reviewed every week with your named CSM. The measure is collected cash and constraint movement, not activity volume or drafted documents.</p>
              <p>The sample thread uses Sam Okonkwo from the DealFlow CSM roster. Outbound work stays gated until the owner reviews the list. The next checkpoint is the verification date, not a vanity status update.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Week-2 CSM thread">
              <div className="thread-mock">
                <p><strong>Sam Okonkwo · CSM.</strong> Week 2: collections follow-up is drafted. Collected cash is still the measure, not activity.</p>
                <p><strong>Owner.</strong> Approve the internal task. Hold the outbound send until I review the list.</p>
                <p><strong>Sam Okonkwo · CSM.</strong> Logged. Outbound remains gated. Next review is the verification date.</p>
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="06"
          title="Executable Playbook & Prompt Library"
          copy={(
            <>
              <p>The library is a set of executable jobs: find the binding constraint, recover stalled proposals, audit ad spend against collections, build a 13-week cash forecast, diagnose funnel drop-off, and reduce owner dependency.</p>
              <p>Each playbook can run on the member’s business after prerequisites and permissions are checked. A cash forecast stays blocked until finance is connected. DealFlow does not invent the missing numbers.</p>
            </>
          )}
          flip
          visual={(
            <div className="playbook-grid">
              {PLAYBOOKS.map((title) => (
                <article key={title} className="playbook-card">
                  <h3>{title}</h3>
                  <span>Run on my business</span>
                </article>
              ))}
            </div>
          )}
        />

        <WalkthroughRow
          num="07"
          title="Vertical Skill Packs (One Platform, Any Industry)"
          copy={(
            <>
              <p>DealFlow is one platform with vertical skill packs, not a different product for every industry. Roofing work looks at unsold estimates and job margin. Plumbing and HVAC look at dispatch utilization and maintenance renewals.</p>
              <p>Agencies look at client margin, scope creep, and churn. Real estate looks at seller follow-up and capital hold period. E-commerce looks at contribution margin and creative fatigue. Advisory looks at collections and delivery capacity. Land investing remains an optional pack inside Real Estate.</p>
            </>
          )}
          visual={(
            <div className="vertical-grid">
              {VERTICALS.map(([title, job]) => (
                <article key={title}>
                  <h3>{title}</h3>
                  <p>{job}</p>
                </article>
              ))}
            </div>
          )}
        />

        <WalkthroughRow
          num="08"
          title="DealFlow Academy"
          copy={(
            <>
              <p>DealFlow Academy is the operating curriculum behind the membership: strategy playbooks, permission checks, and a record of what happened after the run.</p>
              <p>A lesson is not complete because it was opened. Prerequisites, required connections, and the outcome measure sit on the tracker before anyone clicks Run on my business.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Academy tracker">
              <ul className="academy-track">
                <li><strong>Find the binding constraint</strong><span>Prerequisites met · Read company records · Measurement: constraint moved</span></li>
                <li><strong>Build 13-week cash forecast</strong><span>Blocked until finance is connected · No invented cash</span></li>
                <li><strong>Audit ad spend vs. collections</strong><span>Ads read when authorized · Outcome: collected cash vs. spend</span></li>
              </ul>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="09"
          title="Private Owner Network & Live Gatherings"
          copy={(
            <>
              <p>The private owner network is organized by verified operating context, not by an open social feed. Peer circles, introductions, dinners, and roundtables stay inside the membership.</p>
              <p>Introductions require mutual consent. Gatherings are invitation-only after verification. DealFlow does not publish member names, revenue, or outcomes without consent.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Private Circle">
              <ul className="academy-track">
                <li><strong>$5M–$20M operators</strong><span>Revenue-verified peer circle</span></li>
                <li><strong>Mutual-consent introduction</strong><span>Pending both owners</span></li>
                <li><strong>Private dinner · roundtable</strong><span>Invitation only after verification</span></li>
              </ul>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="10"
          title="$1M+ Verified Achievement Awards & Loyalty Recognition"
          copy={(
            <>
              <p>Achievement awards run from $1M through $1B as individually numbered physical objects. Attribution is conservative and payment-reconciled. A milestone is not granted from a screenshot or a self-reported figure.</p>
              <p>Loyalty recognition is time-based: 6 months, 1 year, 2 years, 5 years, and 10 years. Those marks are not purchasable, and they are not a claim that DealFlow caused the underlying revenue.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Milestone rail">
              <div className="award-rail">
                {AWARDS.map((mark, i) => (
                  <span key={mark}><em>{String(i + 1).padStart(2, "0")}</em>{mark}</span>
                ))}
              </div>
              <div className="award-rail loyalty">
                {LOYALTY.map((mark) => <span key={mark}>{mark}</span>)}
              </div>
            </MockCard>
          )}
        />
      </section>

      <section className="funnel-section" id="use-cases">
        <p className="public-kicker">Use Cases</p>
        <h2>Not another AI tool. Your next great hire.</h2>

        <WalkthroughRow
          num="01"
          title="It learns your business once, and remembers."
          copy={(
            <>
              <p>Most tools start from zero every morning. DealFlow learns the company once: goals, constraints, systems, offers, and the outcomes already verified. The next conversation starts from that record.</p>
              <p>When the business changes, DealFlow does not silently rewrite memory. It asks. The owner approves the update, and the new fact is stored with source and permission scope.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Business profile">
              <p>Meridian Advisory · $12.4M sample workspace</p>
              <p>Objective: protect collected cash. Constraint: receivables aging.</p>
              <div className="approve-row">
                <span>Your business changed → Update company memory?</span>
                <button type="button" className="primary public-btn">Approve</button>
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="02"
          title="It finds what needs work, and reaches out first."
          copy={(
            <>
              <p>A hire who only answers when asked is still waiting on the owner to notice the leak. DealFlow runs Heartbeat, watches material thresholds, and reaches out when collected cash, funnel conversion, or follow-up actually moved.</p>
              <p>The sample thread is labeled preview copy. The operating rule is real: prepare the fix, log it, and wait. DealFlow does not execute the write on its own.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Heartbeat · SMS">
              <div className="thread-mock sms-thread">
                <p>Heartbeat scan complete. Collections fell $48,200 while ad spend stayed flat after Tuesday’s mobile release. Want me to prepare the fix and assign it?</p>
                <p className="owner">Yes</p>
                <p>Prepared and logged. Waiting on your approval to execute.</p>
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="03"
          title="You don’t need to know what’s broken."
          copy={(
            <>
              <p>You don’t walk into a doctor’s office knowing your diagnosis. Tell DealFlow what hurts—leads dried up, proposals stopped closing, cash feels tight despite record revenue—and it audits Offers, Revenue & Cash, Marketing & Funnels, Sales & Follow-Up, and Delivery Capacity to isolate the one binding constraint.</p>
              <p>The point of the audit is sequence. More traffic is the wrong prescription if proposals are sitting unsold. A new hire is the wrong prescription if collections are the leak. DealFlow names the constraint first, then prepares the intervention.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Constraint audit">
              <ul className="academy-track">
                <li><strong>Offers</strong><span>Reviewed</span></li>
                <li><strong>Revenue &amp; Cash</strong><span>Collections aging</span></li>
                <li><strong>Marketing &amp; Funnels</strong><span>Mobile form leak</span></li>
                <li><strong>Sales &amp; Follow-Up</strong><span>Supported constraint</span></li>
                <li><strong>Delivery Capacity</strong><span>Unknown without utilization data</span></li>
              </ul>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="04"
          title="It tests competing explanations instead of guessing."
          copy={(
            <>
              <p>A single explanation is how operators waste a quarter. DealFlow holds competing hypotheses in the open: supported, rejected, or unknown. Unknown stays unknown when the authorized evidence is incomplete.</p>
              <p>The sample card tests a mobile form release against sales conversion, tracking telemetry, and traffic mix. The owner sees why one explanation survived and why the others did not.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Four-hypothesis card">
              <p className="evidence-line"><span>supported</span> Mobile form release broke completion.</p>
              <p className="evidence-line"><span>rejected</span> Sales conversion deteriorated.</p>
              <p className="evidence-line"><span>unknown</span> Tracking telemetry is incomplete.</p>
              <p className="evidence-line"><span>rejected</span> Traffic mix alone explains the drop.</p>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="05"
          title="It runs deep competitive & market research."
          copy={(
            <>
              <p>Deep research covers competitor pricing and offers, public positioning and ads, customer-journey teardowns, market and vertical benchmarks, and review and objection mining. Prior scans stay in a historical competitor log.</p>
              <p>The work uses public sources. DealFlow does not claim access to a competitor’s private CRM, ad account, or books.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Research report">
              <ul className="academy-track">
                <li><strong>Competitor pricing &amp; offers</strong><span>Public pages only</span></li>
                <li><strong>Ads &amp; positioning</strong><span>Visible creative and claims</span></li>
                <li><strong>Reviews &amp; objections</strong><span>Recurring buyer language</span></li>
                <li><strong>Historical log</strong><span>Prior scans retained</span></li>
              </ul>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="06"
          title="It executes real work across your connected systems—only with your approval."
          copy={(
            <>
              <p>DealFlow can create tasks, draft interventions, and prepare writes across connected systems. The approval card shows the action, the scope, and the risk before anything leaves the workspace.</p>
              <p>After the owner approves, DealFlow executes only that scoped work, then verifies the outcome and logs it. Unapproved writes do not run.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Approval card">
              <p><strong>Action.</strong> Create follow-up tasks for 14 unsold estimates.</p>
              <p><strong>Scope.</strong> Internal tasks only. No outbound send.</p>
              <p><strong>Risk.</strong> Low. Reversible. No customer contact.</p>
              <button type="button" className="primary public-btn">Approve &amp; Execute</button>
              <p className="public-note">Verified outcome logged.</p>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="07"
          title="Give it recurring routines and event triggers."
          copy={(
            <>
              <p>Give DealFlow a routine: the company context, the authorized integrations, and the threshold that counts as material. Heartbeat runs at 9 AM and 3 PM. An event trigger can fire when collections drop more than 15%.</p>
              <p>Quiet hours and anti-noise discipline are part of the job. If nothing changed, DealFlow stays silent. A proactive partner that pings all day is just another inbox.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Routine builder">
              <div className="routine-steps">
                <p>Context + Integrations + Threshold</p>
                <p>Heartbeat 9 AM &amp; 3 PM</p>
                <p>Collections drop &gt; 15%</p>
                <p>Stays quiet if nothing changed</p>
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="08"
          title="Talk to it out loud—and let it call you when something material breaks."
          copy={(
            <>
              <p>Owners can talk to DealFlow out loud. When something material breaks, DealFlow can place a concise executive call brief: what moved, what stayed flat, what was prepared, and what still needs approval.</p>
              <p>The sample call is a labeled preview. The decision controls stay with the owner: approve, or defer to the named CSM. A voice brief is not permission to write.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="DealFlow Executive Call">
              <p className="call-meta">Connected 04:18</p>
              <p>Collections fell after Tuesday’s mobile release. Ad spend is unchanged. I prepared an internal follow-up and I am waiting on your approval before any customer contact.</p>
              <div className="public-cta">
                <button type="button" className="primary public-btn">Approve</button>
                <button type="button" className="public-btn">Defer to CSM</button>
              </div>
            </MockCard>
          )}
        />
      </section>

      <section className="funnel-section offer-stack">
        <p className="public-kicker">Membership</p>
        <h2>What you get, and what you pay</h2>
        <ul className="value-stack">
          {VALUE_STACK.map((item) => <li key={item}>{item}</li>)}
        </ul>
        <article className="membership-card">
          <p className="public-kicker">Your membership</p>
          <p className="membership-price">$1,000 <span>/ month</span></p>
          <p className="funnel-caption">$12,000 / year. No long-term lock-in. Cancel anytime.</p>
          <Link to="/apply" className="primary public-btn">Apply for membership</Link>
        </article>

        <div className="justify-block">
          <h2>How to justify $12,000 a year.</h2>
          <p className="justify-lead">It’s priced on leverage, not software seats.</p>
          <div className="justify-grid">
            <article>
              <p className="evidence-label">Senior hire</p>
              <h3>$120,000–$250,000 / yr</h3>
              <p>A single senior ops, finance, or marketing hire, before benefits.</p>
            </article>
            <article>
              <p className="evidence-label">DealFlow membership</p>
              <h3>$12,000 / yr</h3>
              <p>$1,000 / month. The membership only needs to uncover and fix one leaked funnel, stalled proposal backlog, or margin constraint to make the cost look small.</p>
            </article>
          </div>
          <p>
            The day you join, we’re ahead. Our job in the first 30 days is to swing the math back in your favor as fast as possible.
            This is not a guarantee of recovered cash or any financial result.
          </p>
        </div>
      </section>

      <section className="funnel-section funnel-faq-wrap">
        <p className="public-kicker">Questions owners ask</p>
        <h2>Executive FAQs before you apply</h2>
        <div className="public-faq">
          {FAQS.map(([q, a]) => (
            <details key={q}>
              <summary>{q}</summary>
              <p>{a}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="funnel-section funnel-close">
        <h2>Know what needs to happen next. Make it happen.</h2>
        <div className="public-cta funnel-cta-row">
          <Link to="/diagnostic" className="primary public-btn">Run free diagnostic</Link>
          <Link to="/apply" className="public-btn">Apply for membership</Link>
          <Link to="/login" className="public-btn">Member access</Link>
        </div>
      </section>

      <footer className="public-foot">
        <span>DealFlow. Understand the business. Identify what needs improvement. Implement the work.</span>
        <span>Membership admission is selective. Outcomes are published only when verified and consented.</span>
      </footer>
    </div>
  );
}
