import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import BrandMark from "../components/BrandMark";

export default function Diagnostic() {
  const [form, setForm] = useState({
    website: "", industry: "professional-services", revenue_range: "1m_5m",
    employees: "", objectives: "", challenges: "",
  });
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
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
    <div className="public-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <Link to="/">Home</Link>
          <Link to="/webinar">Briefing</Link>
          <Link to="/apply">Apply</Link>
        </nav>
      </header>
      <section className="public-section public-form-wrap">
        <h1>Public diagnostic</h1>
        <p className="public-lead">Share what is already public. DealFlow will not claim access to private systems.</p>
        <form className="public-form" onSubmit={submit}>
          <label>Website<input value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} placeholder="https://" /></label>
          <label>Industry
            <select value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })}>
              <option value="roofing">Roofing</option>
              <option value="real-estate">Real estate</option>
              <option value="agency">Agency</option>
              <option value="professional-services">Professional services</option>
              <option value="plumbing-hvac">Plumbing / HVAC</option>
              <option value="ecommerce">E-commerce</option>
              <option value="construction">Construction</option>
              <option value="consulting">Consulting</option>
            </select>
          </label>
          <label>Approximate revenue
            <select value={form.revenue_range} onChange={(e) => setForm({ ...form, revenue_range: e.target.value })}>
              <option value="under_1m">Under $1M</option>
              <option value="1m_5m">$1M–$5M</option>
              <option value="5m_20m">$5M–$20M</option>
              <option value="20m_50m">$20M–$50M</option>
              <option value="over_50m">Over $50M</option>
            </select>
          </label>
          <label>Employees<input value={form.employees} onChange={(e) => setForm({ ...form, employees: e.target.value })} /></label>
          <label>Objectives<textarea value={form.objectives} onChange={(e) => setForm({ ...form, objectives: e.target.value })} rows={3} /></label>
          <label>Challenges<textarea value={form.challenges} onChange={(e) => setForm({ ...form, challenges: e.target.value })} rows={3} /></label>
          {err && <div style={{ color: "var(--red)" }}>{err}</div>}
          <button className="primary" disabled={busy} type="submit">{busy ? "Reviewing public information…" : "Run diagnostic"}</button>
        </form>

        {result && (
          <div className="public-result">
            <p className="public-note">{result.disclaimer}</p>
            <h2>Verified public observations</h2>
            {(result.observations || []).length === 0 && <p>No public page was inspected.</p>}
            {(result.observations || []).map((o: any, i: number) => <p key={i}>{o.text}</p>)}
            <h2>Hypotheses</h2>
            {(result.hypotheses || []).map((o: any, i: number) => <p key={i}>{o.text}</p>)}
            <h2>Missing information</h2>
            <ul>{(result.missing || []).map((m: string) => <li key={m}>{m}</li>)}</ul>
            <Link to="/apply" className="primary public-btn">Apply for membership</Link>
          </div>
        )}
      </section>
    </div>
  );
}
