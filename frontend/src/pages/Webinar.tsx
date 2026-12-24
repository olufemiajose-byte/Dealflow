import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import PublicChrome from "../components/PublicChrome";

const DEMOS = [
  ["Roofing", "Investigate unsold estimates and job profit before buying more leads."],
  ["Agency", "Separate revenue growth from utilization, scope, and contribution margin."],
  ["Real Estate / Land Investing", "Find viable opportunities already inside the company."],
  ["Professional Services", "Surface collections, capacity, and the morning constraint."],
];

export default function Webinar() {
  const [form, setForm] = useState({
    full_name: "", email: "", industry: "agency", revenue_range: "1m_5m",
    employees: "", constraint_note: "", software: "",
  });
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      setResult(await api.post("/api/funnel/webinar", form));
    } catch (e: any) {
      setErr(e.message);
    }
  }

  return (
    <PublicChrome current="briefing">
      <section className="public-section public-form-wrap briefing-wrap">
        <p className="public-kicker">Briefing</p>
        <h1>How to Install an AI Executive Team Into Your Business</h1>
        <p className="public-lead">
          A multi-industry briefing. Demonstrations are labeled simulations. No invented results, guarantees, or urgency.
        </p>
        <ol className="public-points">
          <li>Shared problems: fragmented data, missed opportunities, inefficient execution, owner dependency.</li>
          <li>Why reactive AI and more software are insufficient.</li>
          <li>Four industry demonstrations on the same platform.</li>
          <li>Approval-controlled execution and verification.</li>
          <li>Membership, named CSM, Academy, network, and realistic expectations.</li>
        </ol>
        <div className="briefing-demos">
          {DEMOS.map(([title, line]) => (
            <article key={title}>
              <p className="preview-sim">Simulation</p>
              <h2>{title}</h2>
              <p>{line}</p>
            </article>
          ))}
        </div>
        {result ? (
          <div className="public-result">
            <h2>Registration received</h2>
            <p>{result.message}</p>
            <Link to="/apply" className="primary public-btn">Apply for membership</Link>
          </div>
        ) : (
          <form className="public-form" onSubmit={submit}>
            <label>Full name<input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></label>
            <label>Email<input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
            <label>Industry
              <select value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })}>
                <option value="roofing">Roofing</option>
                <option value="agency">Agency</option>
                <option value="real-estate">Real estate / land investing</option>
                <option value="professional-services">Professional services</option>
              </select>
            </label>
            <label>Revenue range
              <select value={form.revenue_range} onChange={(e) => setForm({ ...form, revenue_range: e.target.value })}>
                <option value="under_1m">Under $1M</option>
                <option value="1m_5m">$1M–$5M</option>
                <option value="5m_20m">$5M–$20M</option>
                <option value="20m_50m">$20M–$50M</option>
                <option value="over_50m">Over $50M</option>
              </select>
            </label>
            <label>Employees<input value={form.employees} onChange={(e) => setForm({ ...form, employees: e.target.value })} /></label>
            <label>Primary constraint<input value={form.constraint_note} onChange={(e) => setForm({ ...form, constraint_note: e.target.value })} /></label>
            <label>Current software<input value={form.software} onChange={(e) => setForm({ ...form, software: e.target.value })} /></label>
            {err && <div className="login-error" role="alert">{err}</div>}
            <button className="primary" type="submit">Register for the briefing</button>
          </form>
        )}
        <p className="public-note">Ready to apply? <Link to="/apply">Open the membership application</Link>.</p>
      </section>
    </PublicChrome>
  );
}
