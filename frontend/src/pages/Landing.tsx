// Public front door. Black editorial membership page with a live-looking
// preview of the chat-first Intelligence workspace.
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import BrandMark from "../components/BrandMark";
import ProviderLogo from "../components/ProviderLogo";
import Waveform from "../components/Waveform";

const DEMOS = [
  {
    id: "roofing",
    label: "Roofing",
    objective: "Protect job profit on open estimates before adding more lead spend.",
    intelligence: "Public site reviewed. Sample CRM snapshot labeled. No live ads or accounting access claimed.",
    explanations: [
      { status: "supported", text: "Unsold proposals stalled after estimate delivery." },
      { status: "rejected", text: "The constraint is only more traffic." },
      { status: "unknown", text: "Crew capacity cannot be confirmed without job-cost records." },
    ],
    intervention: "Prepare a follow-up sequence for unsold estimates and a job-profit review.",
    approval: "Owner approval is required before any outbound follow-up is sent.",
  },
  {
    id: "agency",
    label: "Agency",
    objective: "Find why revenue grew while profit stayed flat.",
    intelligence: "Public offer reviewed. Sample finance snapshot labeled. Private retainers are not accessed.",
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
    label: "Real Estate / Land Investing",
    objective: "Find viable opportunities already inside the company.",
    intelligence: "Public listings reviewed. Sample pipeline snapshot labeled. No private seller files claimed.",
    explanations: [
      { status: "supported", text: "Idle opportunities lack a dated next action." },
      { status: "rejected", text: "The only path is buying more lists." },
      { status: "unknown", text: "Hold-period profit needs authorized finance records." },
    ],
    intervention: "Prepare a next-action sweep on stalled opportunities.",
    approval: "Owner approval is required before any pipeline write is executed.",
  },
  {
    id: "professional-services",
    label: "Professional Services",
    objective: "Know what needs attention before the day starts.",
    intelligence: "Public site reviewed. Sample collections snapshot labeled. Private CRM access is not claimed.",
    explanations: [
      { status: "supported", text: "Collections slipped while acquisition spend stayed stable." },
      { status: "rejected", text: "Sales conversion deteriorated." },
      { status: "unknown", text: "Delivery capacity needs authorized utilization data." },
    ],
    intervention: "Prepare a collections follow-up and a morning constraint brief.",
    approval: "Owner approval is required before any collections outreach is sent.",
  },
] as const;

const LOGOS = ["stripe", "hubspot", "gohighlevel", "meta_ads", "google_ads", "quickbooks", "slack", "gmail", "salesforce", "xero"] as const;

const FAQS = [
  ["What does the public diagnostic access?", "Only the information you submit and any public page that can be fetched. Private CRM, finance, and advertising systems are never claimed."],
  ["Is the $1,000 membership a software seat?", "No. It is a private operating membership with a named CSM, Academy, and a private network."],
  ["Are the industry demos live member results?", "No. They are labeled simulations so an owner can see the investigation loop without invented outcomes."],
  ["Who is admission for?", "Established owners with operating maturity and a fit for done-with-you implementation. There is no fake scarcity."],
];

function WorkspacePreview({ demoId }: { demoId: string }) {
  const demo = useMemo(() => DEMOS.find((d) => d.id === demoId) || DEMOS[0], [demoId]);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [sent, setSent] = useState("");

  return (
    <div className="preview-shell" aria-label="DealFlow Intelligence workspace preview">
      <div className="preview-chrome">
        <span className="preview-brand">DealFlow</span>
        <nav>
          <span className="on">Intelligence</span>
          <span>Work</span>
          <span>Connections</span>
        </nav>
      </div>
      <div className="preview-body">
        <p className="preview-sim">Simulation · {demo.label}</p>
        <Waveform />
        <h2 className="preview-greeting">Good morning.</h2>
        <article className="intel-finding">
          <p className="preview-objective"><strong>Objective.</strong> {demo.objective}</p>
          <p className="intel-finding-text">{demo.intelligence}</p>
          <button type="button" className="ghost small intel-disclose" onClick={() => setOpen((v) => !v)}>
            {open ? "Hide evidence" : "View evidence"}
          </button>
          {open && (
            <div className="intel-evidence">
              <p className="preview-label">Competing explanations</p>
              {demo.explanations.map((item) => (
                <p key={item.text}><span className="pill dim">{item.status}</span> {item.text}</p>
              ))}
              <p><strong>Prepared intervention.</strong> {demo.intervention}</p>
              <p><strong>Approval gate.</strong> {demo.approval}</p>
              <p className="intel-impact">Preview only. Sample workspace, not a live company.</p>
            </div>
          )}
        </article>
        {sent && <p className="preview-reply">DealFlow: I can investigate that against connected records after you sign in.</p>}
        <form
          className="preview-composer"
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
            aria-label="Preview composer"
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
  const [demoId, setDemoId] = useState<(typeof DEMOS)[number]["id"]>("professional-services");

  return (
    <div className="public-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <Link to="/diagnostic">Diagnostic</Link>
          <Link to="/briefing">Briefing</Link>
          <Link to="/apply">Apply</Link>
          <Link to="/login">Member access</Link>
        </nav>
      </header>

      <section className="public-hero public-hero-split">
        <div>
          <p className="public-kicker">Private membership for established owners</p>
          <h1>An intelligent partner for your entire business.</h1>
          <p className="public-lead">
            DealFlow investigates the company, identifies what needs to happen next, and helps implement it
            with a named customer-success lead. The signed-in product is a chat workspace, with evidence
            revealed only when you ask for it.
          </p>
          <div className="public-cta">
            <Link to="/diagnostic" className="primary public-btn">Run a public diagnostic</Link>
            <Link to="/apply" className="public-btn">Apply for membership</Link>
          </div>
          <p className="public-note">Flagship membership is $1,000 per month. No invented results or scarcity.</p>
        </div>
        <div>
          <div className="industry-switcher" role="tablist" aria-label="Industry Demo Switcher">
            {DEMOS.map((demo) => (
              <button
                key={demo.id}
                type="button"
                role="tab"
                aria-selected={demoId === demo.id}
                className={`suggest-pill${demoId === demo.id ? " on" : ""}`}
                onClick={() => setDemoId(demo.id)}
              >
                {demo.label}
              </button>
            ))}
          </div>
          <WorkspacePreview demoId={demoId} />
        </div>
      </section>

      <section className="public-section">
        <h2>The 4 Pillars</h2>
        <div className="public-pillars">
          {[
            ["Understand", "Persistent company memory, connected systems, and investigations that test competing explanations."],
            ["Implement", "Prepared interventions, approval-gated execution, verification, and outcome measurement."],
            ["Develop", "Academy playbooks that run on the member’s business, with prerequisites and measurement."],
            ["Connect", "A private network organized by verified operating context, with mutual-consent introductions."],
          ].map(([t, d]) => (
            <article key={t}>
              <h3>{t}</h3>
              <p>{d}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="public-section">
        <h2>Proactive intelligence and autonomous execution</h2>
        <ol className="public-loop">
          <li><strong>Investigate.</strong> Competing explanations are tested against authorized records.</li>
          <li><strong>Prepare.</strong> An intervention is drafted with scope, consequences, and missing data.</li>
          <li><strong>Approve.</strong> Consequential writes wait for the owner.</li>
          <li><strong>Verify.</strong> Heartbeat routines check whether the constraint moved.</li>
        </ol>
      </section>

      <section className="public-section">
        <h2>Integration ecosystem</h2>
        <p className="public-lead">Authorize the systems you already run. Authentication is never simulated.</p>
        <div className="integration-strip">
          {LOGOS.map((id) => (
            <span key={id} className="integration-logo">
              <ProviderLogo provider={id} badge />
            </span>
          ))}
        </div>
      </section>

      <section className="public-section public-split">
        <article>
          <h2>Done-with-you onboarding</h2>
          <p>A named CSM runs Day 1–30 discovery, connection, first investigation, and the first approval-gated intervention.</p>
        </article>
        <article>
          <h2>Academy and private network</h2>
          <p>Playbooks run on the member’s business. Introductions require mutual consent and verified operating context.</p>
        </article>
      </section>

      <section className="public-section public-pricing">
        <h2>Membership pricing</h2>
        <p className="pricing-amount">$1,000 <span>per month</span></p>
        <p className="public-lead">Private membership for established owners. Includes the Intelligence workspace, Work, Connections, Academy, Network, and a named CSM.</p>
      </section>

      <section className="public-section">
        <h2>Frequently asked questions</h2>
        <div className="public-faq">
          {FAQS.map(([q, a]) => (
            <details key={q}>
              <summary>{q}</summary>
              <p>{a}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="public-section public-close">
        <h2>Apply for private membership.</h2>
        <p>Private CRM, finance, and advertising data are never claimed without authorization.</p>
        <div className="public-cta">
          <Link to="/apply" className="primary public-btn">Apply for membership</Link>
          <Link to="/briefing" className="public-btn">Open the briefing</Link>
        </div>
      </section>

      <footer className="public-foot">
        <span>DealFlow. Understand the business. Identify what needs improvement. Implement the work.</span>
        <span>Membership admission is selective. Outcomes are published only when verified and consented.</span>
      </footer>
    </div>
  );
}
