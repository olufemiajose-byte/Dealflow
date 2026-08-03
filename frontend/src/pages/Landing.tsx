// The public front door. Positioning, proof, one call to action that flows
// straight into signup and the AI interview. No marketing site to maintain
// separately; this page ships with the product.
import { useState } from "react";
import { api, setToken } from "../api";
import { useSession } from "../store";

const AUDIENCES = ["investors", "brokers", "agents", "wholesalers", "land", "multifamily", "property managers"];

const PILLARS = [
  { n: "01", t: "Select Markets", d: "County research, buy boxes, and market hot spots. Reject slow markets before they cost you." },
  { n: "02", t: "Marketing", d: "Campaigns, a power dialer with an AI cold caller, and texting. Opportunities enter the system every day." },
  { n: "03", t: "Acquire", d: "One pipeline where every deal carries a score, an owner, a probability, and a next action. Nothing sits." },
  { n: "04", t: "Sell", d: "Dispo boards, buyer lists, listings, and contracts generated from the deal in one click." },
  { n: "05", t: "Manage", d: "Capital recycling, client relationships, weekly reports. Operate what you hold." },
];

const AI_POINTS = [
  ["The morning briefing", "Every day opens with what actually needs your attention: stalled deals, defects, due tasks, relationship gaps, idle capital, and one recommendation tied to your goal."],
  ["An AI that knows your business", "It interviews you on day one, configures your workspace, and compounds a private knowledge layer from your deals, documents, and decisions."],
  ["Calls, drafts, underwriting", "The AI works dialer queues, drafts follow-ups and texts, and pressure-tests every deal against your buy box. You confirm; it writes."],
];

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
    <div style={{ minHeight: "100vh", overflowY: "auto", background: "var(--bg)" }}>
      {/* Top bar */}
      <div style={{ display: "flex", alignItems: "center", gap: 14, padding: "16px 6vw", borderBottom: "1px solid var(--border)", background: "var(--card)" }}>
        <div style={{ fontWeight: 800, fontSize: 19, letterSpacing: "-0.02em" }}>
          Deal<span style={{ color: "var(--emerald-strong)" }}>Flow</span>
        </div>
        <span style={{ flex: 1 }} />
        <button className="ghost" onClick={() => setAuthOpen("login")}>Sign in</button>
        <button className="primary" onClick={() => setAuthOpen("signup")}>Get started</button>
      </div>

      {/* Hero */}
      <div style={{ textAlign: "center", padding: "9vh 6vw 6vh", background: "radial-gradient(900px 400px at 50% -10%, var(--emerald-dim), transparent)" }}>
        <div className="pill" style={{ marginBottom: 18 }}>Built for {AUDIENCES.length} kinds of operators. Configured for one: you.</div>
        <h1 style={{ fontSize: "clamp(34px, 5.5vw, 58px)", lineHeight: 1.08, letterSpacing: "-0.03em", maxWidth: 860, margin: "0 auto" }}>
          The Operating System for Real Estate.
        </h1>
        <p style={{ color: "var(--text-dim)", fontSize: 17, maxWidth: 620, margin: "18px auto 0", lineHeight: 1.6 }}>
          Deals, CRM, marketing, dialer, AI, documents, underwriting, maps, and KPIs in one place.
          Stop running your business across seven apps. Run it on the system that runs it with you.
        </p>
        <div style={{ marginTop: 28, display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
          <button className="primary" style={{ padding: "13px 30px", fontSize: 15.5 }} onClick={() => setAuthOpen("signup")}>
            Start. Your AI is waiting to meet you.
          </button>
        </div>
        <p style={{ color: "var(--text-faint)", fontSize: 12.5, marginTop: 14 }}>
          {AUDIENCES.map((a) => `Built for ${a}.`).join(" ")}
        </p>
      </div>

      {/* How it starts */}
      <div style={{ padding: "5vh 6vw", maxWidth: 1100, margin: "0 auto" }}>
        <div className="card" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 22, padding: "26px 28px" }}>
          {[
            ["1. The AI interviews you", "No forms, no setup wizard. A real conversation about your business, your goals, your markets, and your bottleneck."],
            ["2. Your OS configures itself", "A land investor gets county research and parcel maps. A broker gets listings and commissions. What you do not need is absent, not hidden."],
            ["3. Every morning it manages with you", "Good morning. Here is what needs your attention today. Every item ends in a one-click action."],
          ].map(([t, d]) => (
            <div key={t as string}>
              <h3 style={{ marginBottom: 6 }}>{t}</h3>
              <p style={{ color: "var(--text-dim)", fontSize: 13.5 }}>{d}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Pillars */}
      <div style={{ padding: "4vh 6vw 2vh", maxWidth: 1100, margin: "0 auto" }}>
        <h2 style={{ fontSize: 26, textAlign: "center" }}>Five pillars. One pipeline. One AI.</h2>
        <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", marginTop: 24 }}>
          {PILLARS.map((p) => (
            <div className="card" key={p.n}>
              <div className="stat-label">{p.n}</div>
              <h3 style={{ margin: "6px 0" }}>{p.t}</h3>
              <p style={{ color: "var(--text-dim)", fontSize: 13 }}>{p.d}</p>
            </div>
          ))}
        </div>
      </div>

      {/* AI section */}
      <div style={{ padding: "6vh 6vw", maxWidth: 1100, margin: "0 auto" }}>
        <div className="card briefing-card" style={{ padding: "30px 32px" }}>
          <h2 style={{ marginBottom: 18 }}>Most software waits for input. An operating system tells you what to do next.</h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 20 }}>
            {AI_POINTS.map(([t, d]) => (
              <div key={t}>
                <h3 style={{ marginBottom: 6 }}>{t}</h3>
                <p style={{ color: "var(--text-dim)", fontSize: 13.5 }}>{d}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Final CTA */}
      <div style={{ textAlign: "center", padding: "4vh 6vw 10vh" }}>
        <h2 style={{ fontSize: 24 }}>If you run a real estate business, run it on DealFlow.</h2>
        <button className="primary" style={{ padding: "13px 30px", fontSize: 15.5, marginTop: 20 }} onClick={() => setAuthOpen("signup")}>
          Create your operating system
        </button>
      </div>

      <div style={{ borderTop: "1px solid var(--border)", padding: "18px 6vw", fontSize: 12.5, color: "var(--text-faint)", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <span>DealFlow. The Operating System for Real Estate.</span>
        <span>Deals are tracked here. Closings happen at title companies and brokerages.</span>
      </div>

      {/* Auth modal */}
      {authOpen && (
        <div className="modal-scrim" onClick={() => setAuthOpen(null)}>
          <form className="modal" style={{ width: 420 }} onClick={(e) => e.stopPropagation()} onSubmit={submit}>
            <h2 style={{ marginBottom: 6 }}>{authOpen === "signup" ? "Create your operating system" : "Welcome back"}</h2>
            {authOpen === "signup" && (
              <p style={{ color: "var(--text-dim)", fontSize: 13, marginBottom: 14 }}>
                Two minutes to sign up. Then the AI interviews you and builds your workspace.
              </p>
            )}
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
                {authOpen === "signup" ? "Already run your business here? Sign in" : "New here? Create your operating system"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
