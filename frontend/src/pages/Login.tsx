import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { setToken } from "../api";
import { loadAppConfig, signInWithPassword, signUpWithPassword, type AppAuthConfig } from "../auth";
import { useSession } from "../store";
import BrandMark from "../components/BrandMark";

const SAMPLE_EMAIL = "demo@dealflow.app";
const SAMPLE_PASSWORD = "demo-password-1";

export default function Login() {
  const { refresh, config } = useSession();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [err, setErr] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [authConfig, setAuthConfig] = useState<AppAuthConfig>(config || {});

  useEffect(() => {
    if (config?.auth_mode) {
      setAuthConfig(config);
      return;
    }
    loadAppConfig().then(setAuthConfig).catch(() => {});
  }, [config]);

  async function resolveConfig(): Promise<AppAuthConfig> {
    if (authConfig.auth_mode) return authConfig;
    const loaded = await loadAppConfig();
    setAuthConfig(loaded);
    return loaded;
  }

  async function enter(nextEmail: string, nextPassword: string, nextName = "") {
    setErr("");
    setNote("");
    if (!nextEmail.trim() || !nextPassword) {
      setErr("Enter the member email and password.");
      return;
    }
    if (nextPassword.length < 8) {
      setErr("Password must be at least 8 characters.");
      return;
    }
    if (mode === "signup" && !nextName.trim()) {
      setErr("Enter your name to create an account.");
      return;
    }
    setBusy(true);
    try {
      const cfg = await resolveConfig();
      const res = mode === "signup"
        ? await signUpWithPassword(cfg, nextEmail.trim(), nextPassword, nextName.trim())
        : await signInWithPassword(cfg, nextEmail.trim(), nextPassword);
      if (res.needsConfirmation) {
        setNote(res.message || "Check your email to confirm your account, then sign in.");
        setMode("signin");
        setBusy(false);
        return;
      }
      if (!res.token) {
        throw new Error("Sign-in did not return a session.");
      }
      setToken(res.token);
      await refresh();
      navigate("/intelligence", { replace: true });
    } catch (e: any) {
      setErr(e.message || "Those credentials were not accepted.");
    }
    setBusy(false);
  }

  const supabaseMode = authConfig.auth_mode === "supabase";

  return (
    <div className="login-shell">
      <div className="login-card">
        <Link to="/" className="login-brand">
          <BrandMark size={28} />
          <span>DealFlow</span>
        </Link>
        <p className="public-kicker">Private membership</p>
        <h1>{mode === "signup" ? "Create account" : "Member access"}</h1>
        <p className="public-lead">Enter the workspace. Sample data is labeled and is not a live company.</p>
        <form
          className="public-form"
          onSubmit={(e) => {
            e.preventDefault();
            enter(email, password, fullName);
          }}
        >
          {mode === "signup" && (
            <label>Name
              <input type="text" value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" required />
            </label>
          )}
          <label>Email
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" required />
          </label>
          <label>Password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === "signup" ? "new-password" : "current-password"} required minLength={8} />
          </label>
          {err && <div className="login-error" role="alert">{err}</div>}
          {note && <div className="login-note" role="status">{note}</div>}
          <button className="primary" disabled={busy} type="submit">
            {busy ? (mode === "signup" ? "Creating…" : "Entering…") : (mode === "signup" ? "Create account" : "Enter workspace")}
          </button>
        </form>
        <button
          type="button"
          className="login-sample"
          disabled={busy}
          onClick={() => {
            setMode(mode === "signup" ? "signin" : "signup");
            setErr("");
            setNote("");
          }}
        >
          {mode === "signup" ? "Already a member? Sign in" : "Need an account? Create one"}
        </button>
        {!supabaseMode && (
          <button
            type="button"
            className="login-sample"
            disabled={busy}
            onClick={() => enter(SAMPLE_EMAIL, SAMPLE_PASSWORD)}
          >
            Enter sample workspace (Meridian Advisory)
          </button>
        )}
        {supabaseMode && (
          <p className="login-note">Sign in with the email and password for this membership.</p>
        )}
        {!supabaseMode && (
          <p className="login-note">Sample workspace data is labeled. It is not a live member company.</p>
        )}
        <p className="login-apply">
          Prospective member? <Link to="/apply">Apply for Membership</Link>
        </p>
      </div>
    </div>
  );
}
