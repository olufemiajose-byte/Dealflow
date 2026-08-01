// The brand page. Minimal. Sign up, sign in, and the positioning, verbatim.
import { useState } from "react";
import { api, setToken } from "../api";
import { useSession } from "../store";

const AUDIENCES = [
  "investors", "brokers", "agents", "wholesalers", "land",
  "multifamily", "property managers",
];

export default function Landing() {
  const { refresh, config } = useSession();
  const [mode, setMode] = useState<"signup" | "login">("signup");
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
        mode === "signup"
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
    <div className="onboard-shell" style={{ justifyContent: "center" }}>
      <div style={{ width: "100%", maxWidth: 420, padding: 20 }}>
        <div style={{ textAlign: "center", marginBottom: 30 }}>
          <div style={{ fontWeight: 800, fontSize: 34, letterSpacing: "-0.03em" }}>
            Deal<span style={{ color: "var(--emerald-strong)" }}>Flow</span>
          </div>
          <div style={{ fontSize: 16, fontWeight: 600, marginTop: 8 }}>
            The Operating System for Real Estate.
          </div>
          <div style={{ color: "var(--text-dim)", fontSize: 13, marginTop: 12, lineHeight: 1.7 }}>
            {AUDIENCES.map((a) => `Built for ${a}.`).join(" ")}
          </div>
        </div>

        <form className="card" onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {mode === "signup" && (
            <>
              <div>
                <label>Full name</label>
                <input value={fullName} onChange={(e) => setFullName(e.target.value)} required maxLength={120} />
              </div>
              <div>
                <label>Business name (optional)</label>
                <input value={orgName} onChange={(e) => setOrgName(e.target.value)} maxLength={120} />
              </div>
            </>
          )}
          <div>
            <label>Email</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div>
            <label>Password</label>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
          </div>
          {err && <div style={{ color: "var(--red)", fontSize: 13 }}>{err}</div>}
          <button className="primary" disabled={busy} type="submit">
            {mode === "signup" ? "Start. Your AI is waiting to meet you." : "Sign in"}
          </button>
          {config.auth_mode === "supabase" && (
            <div style={{ fontSize: 12.5, color: "var(--text-dim)", textAlign: "center" }}>
              This deployment signs in through Supabase Auth, including Google.
            </div>
          )}
          <button
            type="button"
            className="ghost small"
            onClick={() => setMode(mode === "signup" ? "login" : "signup")}
          >
            {mode === "signup" ? "Already run your business here? Sign in" : "New here? Create your operating system"}
          </button>
        </form>
      </div>
    </div>
  );
}
