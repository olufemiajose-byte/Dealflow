// The public front door. Positioning, proof, one call to action that flows
// straight into signup and the AI interview. No marketing site to maintain
// separately; this page ships with the product.
import { useState } from "react";
import { api, setToken } from "../api";
import { useSession } from "../store";

const AGENT_WORKFLOWS = [
  ["Find what’s stalled", "Ask which deals are overdue, what the next action is, and who owns it."],
  ["Draft work for your team", "Use your pipeline and firm procedures to prepare a follow-up or summarize a deal for review."],
  ["Carry out the next step", "Confirm a proposed task, deal update, or draft. DealFlow saves the change and logs it."],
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
        <h1 style={{ fontSize: "clamp(34px, 5.5vw, 60px)", lineHeight: 1.06, letterSpacing: "-0.03em", maxWidth: 900, margin: "0 auto" }}>
          An AI operating agent for real estate firms
        </h1>
        <p style={{ color: "var(--text-dim)", fontSize: 17, maxWidth: 640, margin: "18px auto 0", lineHeight: 1.6 }}>
          Message DealFlow to review active deals, draft follow-ups, and put the next step into motion. It uses your team’s pipeline and procedures to help you spot where work is stalling.
        </p>
        <div style={{ marginTop: 28, display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
          <button className="primary" style={{ padding: "13px 30px", fontSize: 15.5 }} onClick={() => setAuthOpen("signup")}>
            Create a workspace
          </button>
        </div>
        <p style={{ color: "var(--text-faint)", fontSize: 12.5, marginTop: 14 }}>
          For established firms across acquisition, investment, brokerage, development, and property management.
        </p>
      </div>

      {/* Agent workflow */}
      <div style={{ padding: "6vh 6vw", maxWidth: 1100, margin: "0 auto" }}>
        <div className="card briefing-card" style={{ padding: "30px 32px" }}>
          <h2 style={{ marginBottom: 12 }}>What you can delegate</h2>
          <blockquote style={{ margin: "0 0 24px", fontSize: 17, color: "var(--text-dim)" }}>
            “Which deals are waiting on us? Draft a follow-up for the deal closest to a decision.”
          </blockquote>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 20 }}>
            {AGENT_WORKFLOWS.map(([t, d]) => (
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
        <h2 style={{ fontSize: 24 }}>Give DealFlow one workflow to run</h2>
        <p style={{ color: "var(--text-dim)", fontSize: 15, marginTop: 10 }}>
          In setup, tell DealFlow how your team reviews deals and where work tends to slow down.
        </p>
        <button className="primary" style={{ padding: "13px 30px", fontSize: 15.5, marginTop: 20 }} onClick={() => setAuthOpen("signup")}>
          Create a workspace
        </button>
      </div>

      <div style={{ borderTop: "1px solid var(--border)", padding: "18px 6vw", fontSize: 12.5, color: "var(--text-faint)", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <span>DealFlow. The operating agent for real estate firms.</span>
        <span>Deals are tracked here. Closings happen at title companies and brokerages.</span>
      </div>

      {/* Auth modal */}
      {authOpen && (
        <div className="modal-scrim" onClick={() => setAuthOpen(null)}>
          <form className="modal" style={{ width: 420 }} onClick={(e) => e.stopPropagation()} onSubmit={submit}>
            <h2 style={{ marginBottom: 6 }}>{authOpen === "signup" ? "Create a workspace" : "Welcome back"}</h2>
            {authOpen === "signup" && (
              <p style={{ color: "var(--text-dim)", fontSize: 13, marginBottom: 14 }}>
                After signup, the onboarding assistant asks how your team works and helps configure the workspace.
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
                {authOpen === "signup" ? "Already have an account? Sign in" : "New here? Create a workspace"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
