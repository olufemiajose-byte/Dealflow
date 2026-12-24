import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import PublicChrome from "../components/PublicChrome";

const STEPS = ["Company", "Scale", "Constraint"];

export default function Diagnostic() {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({
    website: "", industry: "professional-services", revenue_range: "1m_5m",
    employees: "", objectives: "", challenges: "",
  });
  const [result, setResult] = useState<any>(null);
  const [openOpp, setOpenOpp] = useState<number | null>(0);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (step < STEPS.length - 1) {
      if (step === 0 && !form.website.trim()) {
        setErr("Enter a public website URL.");
        return;
      }
      setErr("");
      setStep(step + 1);
      return;
    }
    if (!form.objectives.trim() || !form.challenges.trim()) {
      setErr("Share the primary objective and the top constraint.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      setResult(await api.post("/api/funnel/diagnostic", form));
    } catch (e: any) {
      setErr(e.message);
    }
    setBusy(false);
  }

  return (
    <PublicChrome current="diagnostic">
      <section className="public-section public-form-wrap">
        <p className="public-kicker">Public diagnostic</p>
        <h1>See what public information can already support.</h1>
        <p className="public-lead">Share what is already public. DealFlow will not claim access to private systems.</p>
        {!result && (
          <>
            <div className="public-steps">{STEPS.map((s, i) => <span key={s} className={i === step ? "on" : ""}>{s}</span>)}</div>
            <form className="public-form" onSubmit={submit}>
              {step === 0 && (
                <>
                  <label>Website URL<input value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} placeholder="https://" required /></label>
                  <label>Industry
                    <select value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })}>
                      <option value="roofing">Roofing</option>
                      <option value="real-estate">Real estate / land investing</option>
                      <option value="agency">Agency</option>
                      <option value="professional-services">Professional services</option>
                      <option value="plumbing-hvac">Plumbing / HVAC</option>
                      <option value="ecommerce">E-commerce</option>
                      <option value="construction">Construction</option>
                      <option value="consulting">Consulting</option>
                    </select>
                  </label>
                </>
              )}
              {step === 1 && (
                <>
                  <label>Approximate revenue
                    <select value={form.revenue_range} onChange={(e) => setForm({ ...form, revenue_range: e.target.value })}>
                      <option value="under_1m">Under $1M</option>
                      <option value="1m_5m">$1M–$5M</option>
                      <option value="5m_20m">$5M–$20M</option>
                      <option value="20m_50m">$20M–$50M</option>
                      <option value="over_50m">Over $50M</option>
                    </select>
                  </label>
                  <label>Employees<input value={form.employees} onChange={(e) => setForm({ ...form, employees: e.target.value })} required /></label>
                </>
              )}
              {step === 2 && (
                <>
                  <label>Primary objective<textarea value={form.objectives} onChange={(e) => setForm({ ...form, objectives: e.target.value })} rows={3} required /></label>
                  <label>Top constraint<textarea value={form.challenges} onChange={(e) => setForm({ ...form, challenges: e.target.value })} rows={3} required /></label>
                </>
              )}
              {err && <div className="login-error" role="alert">{err}</div>}
              <div className="public-cta">
                {step > 0 && <button type="button" onClick={() => setStep(step - 1)}>Back</button>}
                <button className="primary" disabled={busy} type="submit">
                  {step < STEPS.length - 1 ? "Continue" : busy ? "Reviewing public information…" : "Run diagnostic"}
                </button>
              </div>
            </form>
          </>
        )}

        {result && (
          <div className="public-result">
            <p className="public-note">{result.disclaimer}</p>
            <section>
              <h2>Verified public observations</h2>
              {(result.observations || []).length === 0 && <p>No public page was inspected.</p>}
              {(result.observations || []).map((o: any, i: number) => <p key={i}>{o.text}</p>)}
            </section>
            <section>
              <h2>Hypotheses worth investigating</h2>
              {(result.hypotheses || []).map((o: any, i: number) => <p key={i}>{o.text}</p>)}
            </section>
            <section>
              <h2>Missing private data</h2>
              <ul>{(result.missing || []).map((m: string) => <li key={m}>{m}</li>)}</ul>
              <p className="public-note">Private CRM, advertising, and finance access is never claimed without authorization.</p>
            </section>
            <section>
              <h2>Personalized opportunities</h2>
              {(result.opportunities || []).map((opp: any, i: number) => (
                <article key={opp.title} className="opp-card">
                  <button type="button" className="opp-toggle" onClick={() => setOpenOpp(openOpp === i ? null : i)}>
                    <strong>{opp.title}</strong>
                    <span>{openOpp === i ? "Hide evidence" : "View evidence"}</span>
                  </button>
                  <p>{opp.summary}</p>
                  {openOpp === i && (
                    <ul>{(opp.evidence || []).map((line: string) => <li key={line}>{line}</li>)}</ul>
                  )}
                </article>
              ))}
            </section>
            <div className="public-cta">
              <Link to="/apply" className="primary public-btn">Apply for membership</Link>
              <Link to="/briefing" className="public-btn">Open the briefing</Link>
            </div>
          </div>
        )}
      </section>
    </PublicChrome>
  );
}
