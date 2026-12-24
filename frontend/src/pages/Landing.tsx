// Public front door. Black editorial membership page with a live-looking
// preview of the chat-first Intelligence workspace.
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, setToken } from "../api";
import { useSession } from "../store";
import BrandMark from "../components/BrandMark";
import Waveform from "../components/Waveform";

const VERTICALS = [
  { slug: "roofing", label: "Roofing", line: "Investigate where estimates and job profit are lost." },
  { slug: "real-estate", label: "Real estate", line: "Find viable opportunities already inside the company." },
  { slug: "agency", label: "Agencies", line: "Revenue grows, but profit does not." },
  { slug: "professional-services", label: "Professional services", line: "Know what needs attention before the day starts." },
];

function WorkspacePreview() {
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
        <Waveform />
        <h2 className="preview-greeting">Good morning.</h2>
        <article className="intel-finding">
          <p className="intel-finding-text">
            Collections fell while ad spend stayed stable. Mobile qualified applications dropped after a funnel release.
          </p>
          <button type="button" className="ghost small intel-disclose" onClick={() => setOpen((v) => !v)}>
            {open ? "Hide evidence" : "View evidence"}
          </button>
          {open && (
            <div className="intel-evidence">
              <p><span className="pill dim">supported</span> Mobile form drop-off after the funnel release.</p>
              <p><span className="pill dim">rejected</span> Sales conversion deteriorated.</p>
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
  const { refresh, config } = useSession();
  const [authOpen, setAuthOpen] = useState<null | "signup" | "login">(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const res =
        authOpen === "signup"
          ? await api.post("/api/auth/signup", { email, password, full_name: fullName, org_name: orgName || undefined })
          : await api.post("/api/auth/login", { email, password });
      setToken(res.token);
      await refresh();
    } catch (e: any) {
      setErr(e.message);
    }
    setBusy(false);
  }

  return (
    <div className="public-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <Link to="/diagnostic">Diagnostic</Link>
          <Link to="/webinar">Briefing</Link>
          <Link to="/apply">Apply</Link>
          <button className="ghost" onClick={() => setAuthOpen("login")}>Sign in</button>
          <button className="primary" onClick={() => setAuthOpen("signup")}>Open workspace</button>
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
          <p className="public-note">Flagship membership is $1,000 per month. No invented results, testimonials, or scarcity.</p>
        </div>
        <WorkspacePreview />
      </section>

      <section className="public-section">
        <h2>What the membership is for</h2>
        <div className="public-grid">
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
        <h2>Industry entry points</h2>
        <div className="public-grid">
          {VERTICALS.map((v) => (
            <Link key={v.slug} to={`/for/${v.slug}`} className="public-vertical">
              <h3>{v.label}</h3>
              <p>{v.line}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="public-section public-close">
        <h2>Start with a public diagnostic or an application.</h2>
        <p>Private CRM, finance, and advertising data are never claimed without authorization.</p>
        <div className="public-cta">
          <Link to="/apply" className="primary public-btn">Apply</Link>
          <Link to="/webinar" className="public-btn">Register for the briefing</Link>
        </div>
      </section>

      <footer className="public-foot">
        <span>DealFlow. Understand the business. Identify what needs improvement. Implement the work.</span>
        <span>Membership admission is selective. Outcomes are published only when verified and consented.</span>
      </footer>

      {authOpen && (
        <div className="modal-scrim" onClick={() => setAuthOpen(null)}>
          <form className="modal" style={{ width: 420 }} onClick={(e) => e.stopPropagation()} onSubmit={submit}>
            <h2 style={{ marginBottom: 6 }}>{authOpen === "signup" ? "Open a workspace" : "Welcome back"}</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 8 }}>
              {authOpen === "signup" && (
                <>
                  <div><label>Full name</label><input value={fullName} onChange={(e) => setFullName(e.target.value)} required maxLength={120} autoFocus /></div>
                  <div><label>Business name (optional)</label><input value={orgName} onChange={(e) => setOrgName(e.target.value)} maxLength={120} /></div>
                </>
              )}
              <div><label>Email</label><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></div>
              <div><label>Password</label><input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} /></div>
              {err && <div style={{ color: "var(--red)", fontSize: 13 }}>{err}</div>}
              <button className="primary" disabled={busy} type="submit">
                {authOpen === "signup" ? "Start the interview" : "Sign in"}
              </button>
              {config.auth_mode === "supabase" && (
                <div style={{ fontSize: 12.5, color: "var(--text-dim)", textAlign: "center" }}>
                  This deployment signs in through Supabase Auth, including Google.
                </div>
              )}
              <button type="button" className="ghost small" onClick={() => setAuthOpen(authOpen === "signup" ? "login" : "signup")}>
                {authOpen === "signup" ? "Already a member? Sign in" : "Need a workspace? Create one"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
