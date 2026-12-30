// Long-form public membership funnel. Sample visuals are labeled previews.
// Honest membership page: no invented social proof, income guarantees, or scarcity.
import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import BrandMark from "../components/BrandMark";
import FunnelVideoSlot, { UseCaseVideoTabs } from "../components/FunnelVideoSlot";
import {
  AwardPlaques,
  CostScaleBar,
  DoctorScan,
  EvidenceScorecard,
  FunnelWaterfall,
  HubSpokeDiagram,
  IcebergGraphic,
  MessageThread,
  ResearchRadar,
  VoiceCallCard,
} from "../components/FunnelGraphics";
import ProviderLogo from "../components/ProviderLogo";
import Waveform from "../components/Waveform";
import { funnelMedia } from "../data/funnelMedia";

const DEMOS = [
  {
    id: "roofing",
    label: "Roofing",
    finding: "Unsold estimates totaling $48,200 sat past 14 days with no dated follow-up.",
    explanations: [
      { status: "Confirmed", text: "Proposals stalled after the estimate, before a second conversation." },
      { status: "Ruled out", text: "The only problem is not enough paid traffic." },
      { status: "Needs check", text: "Crew capacity cannot be confirmed until job costs are connected." },
    ],
    intervention: "Prepare follow-up on unsold estimates and a job-profit review.",
    approval: "Nothing goes to a customer until you say yes.",
  },
  {
    id: "agency",
    label: "Agency",
    finding: "Retainer revenue grew, while $31,400 of monthly margin leaked through unscoped change orders.",
    explanations: [
      { status: "Confirmed", text: "Scope creep and team load explain the margin gap." },
      { status: "Ruled out", text: "The issue is only a weaker close rate." },
      { status: "Needs check", text: "True margin needs your books connected." },
    ],
    intervention: "Prepare a client-margin review and a change-order checklist.",
    approval: "No client note is sent until you say yes.",
  },
  {
    id: "real-estate",
    label: "Real Estate",
    finding: "$126,000 of pipeline value has no dated next action in 21 days.",
    explanations: [
      { status: "Confirmed", text: "Idle deals have no dated next step." },
      { status: "Ruled out", text: "The only path is buying more lists." },
      { status: "Needs check", text: "Hold-period profit needs your books connected." },
    ],
    intervention: "Prepare a next-step sweep on stalled deals.",
    approval: "No pipeline change happens until you say yes.",
  },
  {
    id: "advisory",
    label: "Advisory",
    finding: "$19,800 in collections is more than 30 days past due while ad spend held flat.",
    explanations: [
      { status: "Confirmed", text: "Cash collected slipped while ad spend stayed stable." },
      { status: "Ruled out", text: "Sales conversion fell." },
      { status: "Needs check", text: "Team capacity needs delivery data connected." },
    ],
    intervention: "Prepare a collections follow-up and a morning brief.",
    approval: "No collections outreach is sent until you say yes.",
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
  ["Private counsel", "8", [
    "Remembers the company from one conversation to the next",
    "Thinks like a CFO, sales director, and operator all at once",
    "Checks every possible reason before blaming the wrong thing",
    "Reads files, spreadsheets, and P&Ls",
    "Looks at the live website and funnel",
    "Shows the proof when you ask",
    "Sets a date to check whether the fix worked",
    "Runs exact financial math—never guesses a number",
  ]],
  ["Ads & Acquisition", "6", [
    "Connects Meta and Google Ads",
    "Compares ad spend with cash collected",
    "Spots tired ads and funnel drop-off",
    "Checks landing pages and mobile forms",
    "Drafts the fix",
    "Asks before any live change",
  ]],
  ["The systems you already keep", "6", [
    "Stripe, QuickBooks, Xero, Whop",
    "HubSpot, GoHighLevel, Close, Salesforce",
    "GA4 and PostHog",
    "Gmail, Outlook, Slack, Twilio",
    "And 1,000+ tools your team already runs on",
    "Spreadsheet import on day one",
  ]],
  ["Daily Heartbeat", "6", [
    "Checks the numbers at 9 AM and 3 PM",
    "Looks overnight for cash and follow-up gaps",
    "Watches for sudden drops in collections or conversion",
    "Only reaches out when real money or conversion actually moves",
    "Stays quiet after hours unless you ask otherwise",
    "Stays silent when nothing moved",
  ]],
  ["Reaches the principal first", "6", [
    "Morning brief inside DealFlow",
    "Text and WhatsApp alerts",
    "Slack and email summaries",
    "A short call when something material breaks",
    "Shows what will change, and the risk, before you say yes",
    "Never sends an email, changes an ad, or touches the CRM without your yes",
  ]],
  ["Fixes and follow-through", "6", [
    "Runs exact financial math—never guesses a number",
    "Waits for your yes before any outside change",
    "Creates the tasks and the fix",
    "Checks the result on the date you set",
    "Measures cash collected, not activity",
    "Updates what it knows after the result is in",
  ]],
  ["Market study", "6", [
    "Competitor pricing and offers",
    "Public positioning and ads",
    "How buyers move from first click to paid",
    "Market and industry benchmarks",
    "Reviews and the objections buyers repeat",
    "A running log of what competitors changed",
  ]],
  ["DealFlow Academy", "5", [
    "Ready-to-run strategy plays",
    "One click: Run on my business",
    "Checks what must be connected first",
    "Industry packs for Roofing, HVAC, Agency, Real Estate, E-commerce, Advisory",
    "Tracks whether the play moved cash or conversion",
  ]],
  ["Named Human CSM", "5", [
    "Day 1 goals and priorities",
    "Done-with-you setup of the tools you already use",
    "30-day implementation plan",
    "Weekly progress reviews",
    "A specialist when the work needs one",
  ]],
  ["Private Owner Network", "5", [
    "Peer circles by verified revenue",
    "Introductions only when both owners agree",
    "Private founder dinners and roundtables",
    "$1M–$1B verified achievement awards",
    "6-month and multi-year loyalty recognition",
  ]],
] as const;

const FAQS = [
  ["Who is membership for?", "Principals of established 7- and 8-figure companies. Admission is based on ownership, maturity, and fit. DealFlow is built for owners who already have a real operating company and want the cash, follow-up, and margin held to a higher standard."],
  ["How is this different from the software already in the company?", "Most tools wait to be asked and forget the company overnight. DealFlow remembers the business, reads the real numbers across accounting, CRM, and ads, checks every possible reason before blaming the wrong thing, prepares the fix, and waits for your yes."],
  ["Is this a conversation window, or operating work?", "Conversation is how you speak with it. The work is finding the leak, preparing the fix, waiting for your yes, and checking cash collected after the work is done. A named CSM stays with the account."],
  ["Must the principal be technical to connect the systems?", "No. The named CSM sets it up with you. You connect the tools the company already uses. If a live connection is not ready, a spreadsheet import works on day one."],
  ["Will DealFlow ever send emails, change ads, or touch the CRM without approval?", "No. It reads first. It never sends an email, changes an ad, or touches the CRM without your yes."],
  ["What if there is only one bottleneck right now?", "That is the usual start. DealFlow finds the one leak that is holding cash back—follow-up, collections, margin, the funnel, or team capacity—before anyone talks about more spend."],
  ["What does the named CSM do, and what does DealFlow do?", "DealFlow finds the leak, prepares the fix, does the approved work, and checks the result. The CSM maps goals, sets up the tools with you, reviews progress weekly, and brings in a specialist when a person is needed."],
  ["How does the daily rhythm avoid filling the inbox?", "It checks at 9 AM and 3 PM, only reaches out when real money or conversion actually moves, stays quiet after hours, and stays silent when nothing changed."],
  ["Which industries does DealFlow serve?", "Established product and service companies. Industry packs cover Roofing, Plumbing and HVAC, Agency, Real Estate, E-commerce, and Advisory."],
  ["What does membership cost, and can it be ended?", "Private Membership is $1,000 per month, $12,000 per year, for one operating company. Portfolio & Institutional begins at $3,500 per month and is arranged after application. There is no long-term lock-in on Private Membership. Cancel anytime."],
  ["What is the Founding 100?", "The first hundred admitted members receive permanent founding recognition. Admission remains selective. Onboarding follows a named standard: a client director, connected systems, and a 30-day plan. Recognition is not a countdown and is not for sale."],
  ["How quickly does the house begin after application?", "After fit is confirmed, Day 1 is a working session with the CSM. Core tools connect in the first days. The first investigation and approved fix sit inside the 30-day plan."],
] as const;

const PLAYBOOKS = [
  "Find the one leak holding cash back",
  "Recover stalled proposals",
  "Compare ad spend with cash collected",
  "Build a 13-week cash forecast",
  "Find where the funnel drops",
  "Get the owner out of every decision",
] as const;

const VERTICALS = [
  ["Roofing", "Unsold estimates and job margin"],
  ["Plumbing & HVAC", "Crew use and maintenance renewals"],
  ["Agencies", "Client margin, scope creep, and churn"],
  ["Real Estate & Land Investing", "Seller follow-up and how long cash is tied up"],
  ["E-commerce", "Margin after ads, and tired creative"],
  ["Advisory / Consulting", "Collections and delivery capacity"],
] as const;

const AWARDS = ["$1M", "$5M", "$10M", "$20M", "$50M", "$100M", "$500M", "$1B"] as const;
const LOYALTY = ["6 mo", "1 yr", "2 yr", "5 yr", "10 yr"] as const;

const PRIVATE_INCLUDES = [
  "One operating business",
  "Full operating partner across the company",
  "All integrations the house already supports",
  "A named CSM",
  "DealFlow Academy",
  "Private owner circles",
  "Verified milestone awards",
] as const;

const PORTFOLIO_INCLUDES = [
  "Multi-entity owners and holding companies",
  "Several businesses under one private operating picture",
  "Dedicated implementation engineering",
  "Private advisory access",
  "Named CSM coverage across the portfolio",
  "Academy, circles, and milestone recognition",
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
        <span className="concierge-frame-meta">Today</span>
      </div>
      <div className="concierge-frame-body">
        <p className="sample-tag">Sample preview</p>
        <Waveform />
        <h2 className="concierge-frame-greeting">Good morning.</h2>
        <div className="concierge-metrics" aria-label="Sample workspace figures">
          <article>
            <span>Cash collected</span>
            <strong>Watching today</strong>
          </article>
          <article>
            <span>Open leak</span>
            <strong>Labeled sample</strong>
          </article>
          <article>
            <span>Next action</span>
            <strong>Waits for your yes</strong>
          </article>
        </div>
        <article className="concierge-frame-finding">
          <p>{demo.finding}</p>
          <div className="concierge-frame-strip">
            <span>Prepared fix</span>
            <span>Waits for your yes</span>
            <span>Checked against cash</span>
          </div>
          <button
            type="button"
            className="evidence-toggle"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? "Hide evidence" : "View evidence"}
          </button>
          <div className={`evidence-panel${open ? " open" : ""}`}>
            <p className="evidence-label">Possible reasons</p>
            {demo.explanations.map((item) => (
              <p key={item.text} className="evidence-line">
                <span>{item.status}</span> {item.text}
              </p>
            ))}
            <p><strong>Prepared fix.</strong> {demo.intervention}</p>
            <p><strong>Your yes.</strong> {demo.approval}</p>
          </div>
        </article>
        {sent && <p className="preview-reply">After admission, DealFlow can check that against the company’s real numbers.</p>}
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
            placeholder="Ask about the company…"
            aria-label="Ask about the company"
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
  const [navOpen, setNavOpen] = useState(false);

  return (
    <div className="public-shell funnel-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <button
          type="button"
          className="public-menu-btn"
          aria-expanded={navOpen}
          aria-label={navOpen ? "Close menu" : "Open menu"}
          onClick={() => setNavOpen((v) => !v)}
        >
          {navOpen ? "Close" : "Menu"}
        </button>
        <nav className={`public-nav${navOpen ? " open" : ""}`}>
          <a href="#capabilities" onClick={() => setNavOpen(false)}>The work</a>
          <a href="#use-cases" onClick={() => setNavOpen(false)}>In practice</a>
          <a href="#membership" onClick={() => setNavOpen(false)}>Membership</a>
          <Link to="/diagnostic" onClick={() => setNavOpen(false)}>90-Day Plan</Link>
          <Link to="/apply" className="public-nav-cta" onClick={() => setNavOpen(false)}>Apply for Membership</Link>
          <Link to="/login" onClick={() => setNavOpen(false)}>Member access</Link>
        </nav>
      </header>

      <section className="funnel-hero funnel-hero-vsl">
        <div className="funnel-hero-copy">
          <p className="public-kicker">PRIVATE MEMBERSHIP · $1,000 / MONTH</p>
          <h1>The private operating partner for owners who already run at scale.</h1>
          <p className="funnel-subhead">
            For principals of 7- and 8-figure companies. DealFlow reads the books, the pipeline, and the paid channels,
            names where cash is leaving, and prepares the work. A named CSM stays with the account. Nothing moves without your yes.
          </p>
        </div>
        <div className="funnel-hero-vsl-player">
          <FunnelVideoSlot slot={funnelMedia.heroOverview} kicker="See the work" layout="hero" />
        </div>
        <div className="public-cta funnel-cta-row">
          <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
          <Link to="/diagnostic" className="funnel-secondary-link">Build your 90-day scaling plan</Link>
        </div>
      </section>

      <section className="funnel-section logo-band">
        <div className="logo-marquee" aria-label="Tools DealFlow can connect">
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
          and 1,000+ tools your team already runs on. It reads first. Nothing changes without your yes.
        </p>
      </section>

      <section className="funnel-section founding-band" id="founding">
        <p className="public-kicker">Founding 100</p>
        <h2>The first hundred members of the house.</h2>
        <p className="funnel-caption">
          Admission is selective. Founding members are recognized permanently. Onboarding follows a named standard:
          a client director, the systems the company already keeps, and a 30-day plan before any live work.
          Recognition is not a countdown, and it is not for sale.
        </p>
        <div className="founding-points">
          <article>
            <p className="evidence-label">Admission</p>
            <h3>Selective, and reviewed by a person</h3>
            <p>Ownership, maturity, and fit are reviewed before membership begins. If the company is not yet the right fit, the house says so plainly.</p>
          </article>
          <article>
            <p className="evidence-label">Recognition</p>
            <h3>Permanent founding standing</h3>
            <p>The Founding 100 keep that standing for as long as membership continues. It is a record of admission, not a promotional device.</p>
          </article>
          <article>
            <p className="evidence-label">Standard</p>
            <h3>A named onboarding, not a login</h3>
            <p>Day 1 is a working session with the CSM. Core systems connect. The first investigation waits for real numbers, then for your yes.</p>
          </article>
        </div>
      </section>

      <section className="funnel-section workspace-preview-band">
        <p className="public-kicker">Inside the membership</p>
        <h2>The morning brief, before admission.</h2>
        <p className="funnel-caption">A labeled sample of the workspace. Industry tabs change the finding. Nothing here is a live member result.</p>
        <WorkspacePreview demoId={demoId} onDemoChange={setDemoId} />
      </section>

      <section className="funnel-section disclaimer-band">
        <details className="disclaimer-bar">
          <summary>Straight talk &amp; disclaimer</summary>
          <p>
            DealFlow does not guarantee financial results. It works best for principals of established 7- and 8-figure
            companies who connect their real systems and execute. DealFlow never invents outcomes and never changes anything without your yes.
            Sample previews on this page are labeled. They are not live member results.
          </p>
        </details>
      </section>

      <section className="funnel-section" id="capabilities">
        <p className="public-kicker">The work of the house</p>
        <h2>What membership actually includes, named in full.</h2>
        <p className="funnel-caption">Ten groups. Fifty-nine named jobs. Each one is a real piece of work, not a slogan.</p>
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
        <p className="public-kicker">Admission by application</p>
        <h2>Built for principals of established 7- and 8-figure companies who intend to keep the house in order.</h2>
        <ol className="apply-steps-long">
          <li><span>01</span> A few questions about the company</li>
          <li><span>02</span> The house reviews fit and prepares the 30-day brief</li>
          <li><span>03</span> If the company is not yet the right fit, you are told plainly. There is no pitch.</li>
        </ol>
        <div className="public-cta funnel-cta-row">
          <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
          <Link to="/diagnostic" className="public-btn">Build your 90-day scaling plan</Link>
        </div>
      </section>

      <section className="funnel-section walk-stack" id="membership">
        <p className="public-kicker">Membership</p>
        <h2>What the principal receives on admission</h2>

        <WalkthroughRow
          num="01"
          title="A partner for the company, not another window to query"
          copy={(
            <>
              <p>Ordinary tools wait to be asked, guess from the public web, and forget the company by morning.</p>
              <p>DealFlow remembers the business, reads the real numbers across accounting, CRM, and ads, thinks like a CFO, sales director, and operator all at once, and checks every possible reason before blaming the wrong thing.</p>
            </>
          )}
          visual={<IcebergGraphic />}
        />

        <WalkthroughRow
          num="02"
          title="Day 1 with a named CSM"
          copy={(
            <>
              <p>Day 1 is a working session with the named CSM. Goals, cash leaks, and the tools the company already runs are mapped before any live work is proposed.</p>
              <p>You leave with a 30-day plan: what gets connected, what gets checked first, and which actions wait for your yes.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Day 1 with your CSM">
              <ol className="mock-steps">
                <li>Company goals</li>
                <li>Tools to connect</li>
                <li>First look at the leak</li>
                <li>30-day plan</li>
              </ol>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="03"
          title="A complete 90-day plan"
          copy={(
            <>
              <p>The plan starts with simple funnel math, then names the leaks in order. The figures beside this copy are a sample. They are not a forecast or a promise.</p>
              <p>Weeks 1–4 fix the leak. Weeks 5–8 scale only what held. Weeks 9–12 add the next lever. The costly mistake is buying more ads before the mobile form leak is fixed.</p>
            </>
          )}
          visual={<FunnelWaterfall />}
        />

        <WalkthroughRow
          num="04"
          title="Done-with-you setup of the systems already in the company"
          copy={(
            <>
              <p>The CSM connects payments, books, CRM, ads, inbox, and messaging with you. A missing connection stays labeled as missing.</p>
              <p>DealFlow reads first. It never sends an email, changes an ad, or touches the CRM without your yes. A spreadsheet import works on day one if a live connection is not ready.</p>
            </>
          )}
          flip
          visual={<HubSpokeDiagram />}
        />

        <WalkthroughRow
          num="05"
          title="Weekly follow-through with the CSM"
          copy={(
            <>
              <p>Every week, the CSM checks whether cash collected moved. Activity is not the score.</p>
              <p>The sample thread uses Sam Okonkwo from the DealFlow CSM roster. Customer outreach waits until you review the list.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Week 2 with Sam">
              <MessageThread
                status="Watching the numbers"
                lines={[
                  { who: "dealflow", text: "Sam Okonkwo: Week 2 collections follow-up is drafted. Cash collected is still the measure." },
                  { who: "owner", text: "Approve the internal task. Hold the customer send until I review the list." },
                  { who: "dealflow", text: "Logged. Customer outreach stays held. Next check is the date we set." },
                ]}
              />
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="06"
          title="Plays ready to run on the company"
          copy={(
            <>
              <p>These are jobs, not slogans: find the leak, recover stalled proposals, compare ad spend with cash collected, build a 13-week cash forecast, find where the funnel drops, and get the owner out of every decision.</p>
              <p>Each play can run on the company after the needed tools are connected. A cash forecast stays blocked until the books are connected. DealFlow does not invent the missing numbers.</p>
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
          title="One house, any serious industry"
          copy={(
            <>
              <p>Roofing looks at unsold estimates and job margin. Plumbing and HVAC look at crew use and maintenance renewals. Agencies look at client margin, scope creep, and churn.</p>
              <p>Real estate looks at seller follow-up and how long cash is tied up. E-commerce looks at margin after ads. Advisory looks at collections and delivery capacity.</p>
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
              <p>Academy is the set of plays behind the membership: what must be connected first, and how the result will be judged.</p>
              <p>A lesson is not done because it was opened. The result is cash collected, follow-up closed, or the leak actually fixed.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Academy tracker">
              <ul className="academy-track">
                <li><strong>Find the one leak holding cash back</strong><span>Ready · Result: the leak moved</span></li>
                <li><strong>Build a 13-week cash forecast</strong><span>Blocked until the books are connected</span></li>
                <li><strong>Compare ad spend with cash collected</strong><span>Result: cash in versus ad spend</span></li>
              </ul>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="09"
          title="A private circle of owners, and gatherings that stay private"
          copy={(
            <>
              <p>Peer circles are grouped by verified revenue. Introductions happen only when both owners agree. Dinners and roundtables stay private.</p>
              <p>DealFlow does not publish member names, revenue, or results without consent.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Private Circle">
              <ul className="academy-track">
                <li><strong>$5M–$20M operators</strong><span>Revenue-verified peer circle</span></li>
                <li><strong>Introduction</strong><span>Waiting on both owners</span></li>
                <li><strong>Private dinner and roundtable</strong><span>Invitation only after verification</span></li>
              </ul>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="10"
          title="Verified achievement awards, and loyalty that cannot be purchased"
          copy={(
            <>
              <p>Awards run from $1M through $1B as individually numbered physical pieces. A milestone is not granted from a screenshot or a self-reported figure. Cash has to reconcile.</p>
              <p>Loyalty marks are time-based: 6 months, 1 year, 2 years, 5 years, and 10 years. They are not for sale, and they are not a claim that DealFlow caused the revenue.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Milestone plaques">
              <AwardPlaques marks={AWARDS} />
              <div className="award-rail loyalty">
                {LOYALTY.map((mark) => <span key={mark}>{mark}</span>)}
              </div>
            </MockCard>
          )}
        />
      </section>

      <section className="funnel-section" id="use-cases">
        <p className="public-kicker">In practice</p>
        <h2>A partner that already knows the company.</h2>
        <UseCaseVideoTabs slots={funnelMedia.useCaseDemo} />

        <WalkthroughRow
          num="01"
          title="It learns the company once, and remembers."
          copy={(
            <>
              <p>Most tools start from zero every morning. DealFlow learns the company once: goals, leaks, tools, offers, and what already worked.</p>
              <p>When the business changes, it asks before it updates what it knows. You say yes, and the new fact is kept.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Company profile">
              <p>Meridian Advisory · $12.4M sample company</p>
              <p>Goal: protect cash collected. Leak: invoices aging past due.</p>
              <div className="approve-row">
                <span>The company changed. Update what DealFlow knows?</span>
                <button type="button" className="primary public-btn">Approve</button>
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="02"
          title="It finds what needs work, and reaches the principal first."
          copy={(
            <>
              <p>A hire who only answers when asked still waits on you to notice the leak. DealFlow checks the numbers and reaches out when cash collected, conversion, or follow-up actually moved.</p>
              <p>It prepares the fix, logs it, and waits. Nothing goes out on its own.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Morning alert">
              <MessageThread
                lines={[
                  { who: "dealflow", text: "Collections fell $48,200 while ad spend stayed flat after Tuesday’s mobile release. Want me to prepare the fix and assign it?" },
                  { who: "owner", text: "Yes" },
                  { who: "dealflow", text: "Prepared and waiting for your approval." },
                ]}
              />
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="03"
          title="The principal need not arrive knowing what is broken."
          copy={(
            <>
              <p>You don’t walk into a doctor’s office already knowing what is wrong. Tell DealFlow what hurts—leads dried up, proposals stopped closing, cash feels tight despite record revenue—and it checks offers, cash, marketing, sales follow-up, and delivery to find the one leak.</p>
              <p>More traffic is the wrong move if proposals are sitting unsold. DealFlow names the leak first, then prepares the fix.</p>
            </>
          )}
          visual={<DoctorScan />}
        />

        <WalkthroughRow
          num="04"
          title="Every possible reason is checked before the wrong one is blamed."
          copy={(
            <>
              <p>One guess can waste a quarter. DealFlow holds every possible reason in the open: confirmed, ruled out, or still needs a check.</p>
              <p>The sample card checks a mobile form release against sales conversion, incomplete tracking, and traffic mix.</p>
            </>
          )}
          flip
          visual={<EvidenceScorecard />}
        />

        <WalkthroughRow
          num="05"
          title="The market is studied in public, and kept on file."
          copy={(
            <>
              <p>DealFlow looks at competitor pricing, offers, ads, reviews, and search trends, then writes a short brief. Prior looks stay on file.</p>
              <p>The work uses public sources. It never claims a competitor’s private CRM, ad account, or books.</p>
            </>
          )}
          visual={<ResearchRadar />}
        />

        <WalkthroughRow
          num="06"
          title="Real work in the systems the company already keeps—only with your yes."
          copy={(
            <>
              <p>DealFlow can create tasks, draft the fix, and prepare the change. You see what will happen, what will be touched, and the risk before anything leaves.</p>
              <p>After you say yes, it does only that work, then checks the result against cash collected.</p>
            </>
          )}
          flip
          visual={(
            <MockCard kicker="Sample preview" title="Waiting on your yes">
              <p><strong>The work.</strong> Create follow-up tasks for 14 unsold estimates.</p>
              <p><strong>What it touches.</strong> Internal tasks only. No customer send.</p>
              <p><strong>Risk.</strong> Low. Easy to undo. No customer contact.</p>
              <button type="button" className="primary public-btn">Approve and run</button>
              <p className="public-note">Result checked and logged.</p>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="07"
          title="A daily rhythm, and a line that should not be ignored."
          copy={(
            <>
              <p>Tell DealFlow what matters, which tools it may read, and the drop that counts. It checks at 9 AM and 3 PM. If collections fall more than 15%, it looks into why.</p>
              <p>If nothing changed, it stays quiet. A partner that pings all day is just another inbox.</p>
            </>
          )}
          visual={(
            <MockCard kicker="Sample preview" title="Daily rhythm">
              <div className="routine-steps">
                <p>The company + the tools + the drop that matters</p>
                <p>Checks at 9 AM and 3 PM</p>
                <p>Collections drop more than 15%</p>
                <p>Stays quiet if nothing changed</p>
              </div>
            </MockCard>
          )}
        />

        <WalkthroughRow
          num="08"
          title="Speak with it—and take a short call when something real breaks."
          copy={(
            <>
              <p>You can speak with DealFlow. When cash or conversion actually moves, it can call with a short brief: what moved, what stayed flat, what was prepared, and what still needs your yes.</p>
              <p>A call is not permission to change anything. You still decide.</p>
            </>
          )}
          flip
          visual={<VoiceCallCard />}
        />
      </section>

      <section className="funnel-section offer-stack" id="pricing">
        <p className="public-kicker">Membership</p>
        <h2>Two memberships. One standard of work.</h2>
        <p className="funnel-caption">
          Private Membership is the house for one operating company. Portfolio &amp; Institutional is for principals who keep several companies under one roof.
        </p>

        <div className="tier-grid">
          <article className="membership-card tier-card tier-card-primary">
            <p className="public-kicker">Private Membership</p>
            <h3>One operating company</h3>
            <p className="membership-price">$1,000 <span>/ month</span></p>
            <p className="funnel-caption">$12,000 / year. No long-term lock-in. Cancel anytime.</p>
            <ul>
              {PRIVATE_INCLUDES.map((item) => <li key={item}>{item}</li>)}
            </ul>
            <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
          </article>

          <article className="membership-card tier-card">
            <p className="public-kicker">Portfolio &amp; Institutional</p>
            <h3>Several companies, one standard</h3>
            <p className="membership-price membership-price-custom">Custom <span>starting at $3,500 / month</span></p>
            <p className="funnel-caption">For multi-entity owners, holding companies, and $20M+ operators.</p>
            <ul>
              {PORTFOLIO_INCLUDES.map((item) => <li key={item}>{item}</li>)}
            </ul>
            <Link to="/apply?tier=portfolio" className="public-btn">Apply for Membership</Link>
          </article>
        </div>

        <div className="justify-block">
          <h2>The membership is priced against a senior hire, not a software seat.</h2>
          <p className="justify-lead">A principal already knows what one leaked quarter costs.</p>
          <CostScaleBar />
          <div className="justify-grid">
            <article>
              <p className="evidence-label">Senior hire</p>
              <h3>$120,000–$250,000 / yr</h3>
              <p>A single senior ops, finance, or marketing hire, before benefits.</p>
            </article>
            <article>
              <p className="evidence-label">Private Membership</p>
              <h3>$12,000 / yr</h3>
              <p>$1,000 / month. The membership only needs to find and fix one leaked funnel, stalled proposal backlog, or margin leak for the annual figure to look small beside the company.</p>
            </article>
          </div>
          <p>
            This is not a guarantee of recovered cash or any financial result. The work is to find the leak, prepare the fix, and wait for your yes.
          </p>
          <FunnelVideoSlot slot={funnelMedia.priceJustification} kicker="The comparison, on camera" />
        </div>
      </section>

      <section className="funnel-section funnel-faq-wrap">
        <p className="public-kicker">Questions principals ask</p>
        <h2>Straight answers before admission</h2>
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
        <h2>If the company is already serious, the next step is admission.</h2>
        <div className="public-cta funnel-cta-row">
          <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
          <Link to="/diagnostic" className="public-btn">Build your 90-day scaling plan</Link>
          <Link to="/login" className="public-btn">Member access</Link>
        </div>
      </section>

      <footer className="public-foot">
        <span>DealFlow. Understand the company. Name what needs attention. Carry out the work.</span>
        <span>Membership admission is selective. Outcomes are published only when verified and consented.</span>
      </footer>

      <div className="funnel-mobile-cta">
        <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
        <Link to="/diagnostic" className="public-btn">90-Day Plan</Link>
      </div>
    </div>
  );
}
