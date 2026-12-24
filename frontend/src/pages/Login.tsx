import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, setToken } from "../api";
import { useSession } from "../store";
import BrandMark from "../components/BrandMark";

const SAMPLE_EMAIL = "demo@dealflow.app";
const SAMPLE_PASSWORD = "demo-password-1";

export default function Login() {
  const { refresh } = useSession();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function enter(nextEmail: string, nextPassword: string) {
    setErr("");
    if (!nextEmail.trim() || !nextPassword) {
      setErr("Enter the member email and password.");
      return;
    }
    if (nextPassword.length < 8) {
      setErr("Password must be at least 8 characters.");
      return;
    }
    setBusy(true);
    try {
      const res = await api.post("/api/auth/login", { email: nextEmail.trim(), password: nextPassword });
      setToken(res.token);
      await refresh();
      navigate("/intelligence", { replace: true });
    } catch (e: any) {
      setErr(e.message || "Those credentials were not accepted.");
    }
    setBusy(false);
  }

  return (
    <div className="login-shell">
      <div className="login-card">
        <Link to="/" className="login-brand">
          <BrandMark size={28} />
          <span>DealFlow</span>
        </Link>
        <p className="public-kicker">Private membership</p>
        <h1>Member access</h1>
        <p className="public-lead">Enter the workspace. Sample data is labeled and is not a live company.</p>
        <form
          className="public-form"
          onSubmit={(e) => {
            e.preventDefault();
            enter(email, password);
          }}
        >
          <label>Email
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" required />
          </label>
          <label>Password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required minLength={8} />
          </label>
          {err && <div className="login-error" role="alert">{err}</div>}
          <button className="primary" disabled={busy} type="submit">{busy ? "Entering…" : "Enter workspace"}</button>
        </form>
        <button
          type="button"
          className="login-sample"
          disabled={busy}
          onClick={() => enter(SAMPLE_EMAIL, SAMPLE_PASSWORD)}
        >
          Enter sample workspace (Meridian Advisory)
        </button>
        <p className="login-note">Sample workspace data is labeled. It is not a live member company.</p>
        <p className="login-apply">
          Prospective member? <Link to="/apply">Apply for membership</Link>
        </p>
      </div>
    </div>
  );
}
