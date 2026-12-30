import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import PublicChrome from "../components/PublicChrome";

const STEPS = ["Company", "Scale", "Constraint"];

const EMPTY_BRIEF = {
  observations: ["Public observations appear here after the 90-day scaling plan is built."],
  hypotheses: ["Possible reasons stay labeled until your private systems are connected."],
  missing: ["Private CRM records", "Accounting and collections", "Advertising accounts"],
  opportunities: [
    { title: "Investigate the stated objective", summary: "The brief prioritizes the owner’s objective before any recommendation to add spend." },
    { title: "Separate constraint from unconfirmed performance", summary: "Private CRM, finance, and advertising data are never claimed without authorization." },
  ],
};

export default function Diagnostic() {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({
    website: "", industry: "advisory", revenue_range: "1m_5m",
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

  const observations = result
    ? ((result.observations || []).length ? result.observations.map((o: any) => o.text) : ["No public page was inspected."])
    : EMPTY_BRIEF.observations;
  const hypotheses = result
    ? (result.hypotheses || []).map((o: any) => o.text)
    : EMPTY_BRIEF.hypotheses;
  const missing = result ? (result.missing || []) : EMPTY_BRIEF.missing;
  const opportunities = result ? (result.opportunities || []) : EMPTY_BRIEF.opportunities;

  return (
    <PublicChrome current="diagnostic">
      <section className="funnel-page diagnostic-page">
        <header className="funnel-page-head">
          <p className="public-kicker">90-Day Scaling Plan</p>
          <h1>90-Day Scaling Plan</h1>
          <p className="funnel-subhead">
            For principals who want the next ninety days named in order. Share what is already public. DealFlow will not claim access to private systems.
          </p>
        </header>

        <div className="diagnostic-split">
          <div className="diagnostic-intake">
            {!result ? (
              <>
                <div className="funnel-steps" aria-label="90-day scaling plan progress">
                  {STEPS.map((s, i) => (
                    <span key={s} className={i === step ? "on" : ""}>{String(i + 1).padStart(2, "0")} {s}</span>
                  ))}
                </div>
                <form className="funnel-form" onSubmit={submit}>
                  {step === 0 && (
                    <>
                      <label>Website URL<input value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} placeholder="https://" required /></label>
                      <label>Industry
                        <select value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })}>
                          <option value="roofing">Roofing</option>
                          <option value="real-estate">Real estate</option>
                          <option value="agency">Agency</option>
                          <option value="advisory">Advisory</option>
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
                      {step < STEPS.length - 1 ? "Continue" : busy ? "Reviewing public information…" : "Build the 90-day scaling plan"}
                    </button>
                  </div>
                </form>
              </>
            ) : (
              <div className="diagnostic-complete">
                <p className="public-kicker">90-Day Scaling Plan ready</p>
                <h2>The executive brief is ready.</h2>
                <p className="public-note">{result.disclaimer}</p>
                <button type="button" className="public-btn" onClick={() => { setResult(null); setStep(0); }}>
                  Build another 90-day scaling plan
                </button>
              </div>
            )}
          </div>

          <aside className="diagnostic-brief" aria-label="Executive brief">
            <p className="public-kicker">{result ? "Executive brief" : "Executive brief preview"}</p>
            <section className="brief-card">
              <h2>What public pages already show</h2>
              {observations.map((text: string, i: number) => <p key={i}>{text}</p>)}
            </section>
            <section className="brief-card">
              <h2>Possible reasons worth checking</h2>
              {hypotheses.map((text: string, i: number) => <p key={i}>{text}</p>)}
            </section>
            <section className="brief-card">
              <h2>Private numbers still needed</h2>
              <ul>{missing.map((m: string) => <li key={m}>{m}</li>)}</ul>
              <p className="public-note">Private CRM, advertising, and finance access is never claimed without authorization.</p>
            </section>
            <section className="brief-card">
              <h2>Where to look first</h2>
              {opportunities.map((opp: any, i: number) => (
                <article key={opp.title} className="opp-card">
                  <button type="button" className="opp-toggle" onClick={() => setOpenOpp(openOpp === i ? null : i)}>
                    <strong>{opp.title}</strong>
                    <span>{openOpp === i ? "Hide evidence" : "View evidence"}</span>
                  </button>
                  <p>{opp.summary}</p>
                  {openOpp === i && result && (
                    <ul>{(opp.evidence || []).map((line: string) => <li key={line}>{line}</li>)}</ul>
                  )}
                </article>
              ))}
            </section>
            <div className="next-step-bar">
              <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
              <Link to="/briefing" className="public-btn">Watch 4-industry briefing</Link>
            </div>
          </aside>
        </div>
      </section>
    </PublicChrome>
  );
}
