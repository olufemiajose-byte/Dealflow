// Public front door. Luxury private-membership editorial page with a live
// Concierge workspace preview. Industry findings are labeled sample previews.
import { useMemo, useState } from "react";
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

const LOOP = [
  ["Understand", "Persistent company memory, connected systems, and investigations that test competing explanations."],
  ["Implement", "Prepared interventions, approval-gated execution, verification, and measured collected cash."],
  ["Develop", "Academy playbooks that run on the member’s business, with prerequisites and measurement."],
  ["Connect", "A private owner network organized by verified operating context, with mutual-consent introductions."],
] as const;

const COMPARE = [
  ["Reports the symptom after you ask.", "Investigates the root cause across finance, CRM, ads, and operations."],
  ["Stops at a plausible answer.", "Tests competing hypotheses against authorized records."],
  ["Leaves the next step to the owner.", "Prepares the intervention, with scope, consequences, and missing data."],
  ["Cannot act in the business.", "Executes only after owner approval, then verifies the result."],
  ["Talks about pipeline and activity.", "Measures collected cash and whether the constraint moved."],
] as const;

const INCLUDED = [
  "Proactive Intelligence and Heartbeat",
  "Autonomous execution, gated by owner approval",
  "20+ integrations across finance, CRM, ads, and operations",
  "Named human CSM and 30-day done-with-you onboarding",
  "DealFlow Academy and playbooks that run on the member’s business",
  "Private owner network and $1M+ verified achievement awards",
] as const;

const FAQS = [
  ["What does the free diagnostic inspect?", "Only the information you submit and any public page that can be fetched. Private CRM, finance, and advertising systems are never claimed."],
  ["Is the $1,000 membership a software seat?", "No. It is a private operating membership: Intelligence, Work, Connections, Academy, Network, and a named customer-success lead."],
  ["Will DealFlow write to my systems without approval?", "No. Connections are read-only by default. Every external write waits for owner approval."],
  ["Are the industry findings live member results?", "No. They are labeled sample previews so an owner can see the investigation loop without invented outcomes."],
  ["Who is admission for?", "Established owners with operating maturity and a fit for done-with-you implementation. There is no invented scarcity."],
  ["What happens after I apply?", "The application is saved, a 30-day implementation brief is prepared, and enrollment checkout opens when Stripe billing keys are configured on this host."],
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

export default function Landing() {
  const [demoId, setDemoId] = useState<(typeof DEMOS)[number]["id"]>("roofing");

  return (
    <div className="public-shell funnel-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <Link to="/diagnostic">Diagnostic</Link>
          <Link to="/briefing">Briefing</Link>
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

      <section className="funnel-section">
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
          Connects natively or via Pipedream &amp; Composio. Read-only by default; approval required for every external write.
        </p>
      </section>

      <section className="funnel-section">
        <p className="public-kicker">The autonomous loop</p>
        <h2>Understand · Implement · Develop · Connect</h2>
        <div className="loop-grid">
          {LOOP.map(([title, copy]) => (
            <article key={title}>
              <h3>{title}</h3>
              <p>{copy}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="funnel-section">
        <p className="public-kicker">Why owners switch</p>
        <h2>Reactive AI vs. DealFlow</h2>
        <div className="compare-table" role="table" aria-label="Reactive AI versus DealFlow">
          <div className="compare-head" role="row">
            <span role="columnheader">Reactive AI</span>
            <span role="columnheader">DealFlow</span>
          </div>
          {COMPARE.map(([left, right]) => (
            <div className="compare-row" role="row" key={left}>
              <p role="cell">{left}</p>
              <p role="cell">{right}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="funnel-section membership-stage">
        <article className="membership-card">
          <p className="public-kicker">Private membership</p>
          <h2>The $1,000 / month membership</h2>
          <p className="membership-price">$1,000 <span>per month</span></p>
          <ul>
            {INCLUDED.map((item) => <li key={item}>{item}</li>)}
          </ul>
          <Link to="/apply" className="primary public-btn">Apply for membership</Link>
        </article>
      </section>

      <section className="funnel-section funnel-faq-wrap">
        <p className="public-kicker">Questions owners ask</p>
        <h2>Concise executive FAQs</h2>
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
        <h2>See what public information can already support.</h2>
        <p>Run the free diagnostic, or apply for private membership.</p>
        <div className="public-cta funnel-cta-row">
          <Link to="/diagnostic" className="primary public-btn">Run free diagnostic</Link>
          <Link to="/apply" className="public-btn">Apply for membership</Link>
        </div>
      </section>

      <footer className="public-foot">
        <span>DealFlow. Understand the business. Identify what needs improvement. Implement the work.</span>
        <span>Membership admission is selective. Outcomes are published only when verified and consented.</span>
      </footer>
    </div>
  );
}
