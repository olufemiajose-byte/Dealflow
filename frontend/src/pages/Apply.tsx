import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import BrandMark from "../components/BrandMark";

const STEPS = ["Identity", "Company", "Fit"];

export default function Apply() {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({
    full_name: "", email: "", company: "", website: "", industry: "professional-services",
    ownership_role: "Owner", revenue_range: "1m_5m", employees: "",
    objectives: "", constraints: "", systems: "", attribution: "",
  });
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  function set<K extends keyof typeof form>(key: K, value: string) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (step < STEPS.length - 1) {
      setStep(step + 1);
      return;
    }
    setBusy(true);
    setErr("");
    try {
      setResult(await api.post("/api/funnel/apply", form));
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
          <Link to="/">Home</Link>
          <Link to="/diagnostic">Diagnostic</Link>
          <Link to="/webinar">Briefing</Link>
        </nav>
      </header>
      <section className="public-section public-form-wrap">
        <h1>Membership application</h1>
        <p className="public-lead">A private-organization application. Qualification is based on ownership, maturity, and fit. Data is used to review admission and prepare onboarding.</p>
        <div className="public-steps">{STEPS.map((s, i) => <span key={s} className={i === step ? "on" : ""}>{s}</span>)}</div>
        {result ? (
          <div className="public-result">
            <h2>Application received</h2>
            <p>{result.message}</p>
            <p>Qualification: {result.qualification}. Next route: {result.route}.</p>
          </div>
        ) : (
          <form className="public-form" onSubmit={submit}>
            {step === 0 && (
              <>
                <label>Full name<input value={form.full_name} onChange={(e) => set("full_name", e.target.value)} required /></label>
                <label>Email<input type="email" value={form.email} onChange={(e) => set("email", e.target.value)} required /></label>
                <label>Ownership role<input value={form.ownership_role} onChange={(e) => set("ownership_role", e.target.value)} required /></label>
              </>
            )}
            {step === 1 && (
              <>
                <label>Company<input value={form.company} onChange={(e) => set("company", e.target.value)} required /></label>
                <label>Website<input value={form.website} onChange={(e) => set("website", e.target.value)} /></label>
                <label>Industry<input value={form.industry} onChange={(e) => set("industry", e.target.value)} required /></label>
                <label>Employees<input value={form.employees} onChange={(e) => set("employees", e.target.value)} required /></label>
              </>
            )}
            {step === 2 && (
              <>
                <label>Revenue range
                  <select value={form.revenue_range} onChange={(e) => set("revenue_range", e.target.value)}>
                    <option value="under_1m">Under $1M</option>
                    <option value="1m_5m">$1M–$5M</option>
                    <option value="5m_20m">$5M–$20M</option>
                    <option value="20m_50m">$20M–$50M</option>
                    <option value="over_50m">Over $50M</option>
                  </select>
                </label>
                <label>Objectives<textarea value={form.objectives} onChange={(e) => set("objectives", e.target.value)} rows={3} /></label>
                <label>Current constraints<textarea value={form.constraints} onChange={(e) => set("constraints", e.target.value)} rows={3} /></label>
                <label>Current systems<input value={form.systems} onChange={(e) => set("systems", e.target.value)} placeholder="CRM, accounting, ads" /></label>
                <label>How did you hear about DealFlow<input value={form.attribution} onChange={(e) => set("attribution", e.target.value)} placeholder="Briefing, referral, diagnostic" /></label>
              </>
            )}
            {err && <div style={{ color: "var(--red)" }}>{err}</div>}
            <div className="public-cta">
              {step > 0 && <button type="button" onClick={() => setStep(step - 1)}>Back</button>}
              <button className="primary" disabled={busy} type="submit">{step < STEPS.length - 1 ? "Continue" : busy ? "Submitting…" : "Submit application"}</button>
            </div>
          </form>
        )}
      </section>
    </div>
  );
}
