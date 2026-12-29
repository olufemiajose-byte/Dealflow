import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import PublicChrome from "../components/PublicChrome";

const CHAPTERS = [
  ["01", "Roofing", "Investigate unsold estimates and job profit before buying more leads."],
  ["02", "Agency", "Separate revenue growth from utilization, scope, and contribution margin."],
  ["03", "Real Estate", "Find viable opportunities already inside the company."],
  ["04", "Advisory", "Surface collections, capacity, and the morning constraint."],
] as const;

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
      <section className="funnel-page briefing-page">
        <header className="funnel-page-head">
          <p className="public-kicker">Private briefing</p>
          <h1>How to put a real operating partner into your business.</h1>
          <p className="funnel-subhead">
            Four industry demonstration chapters on the same platform. Simulations are labeled. No invented results, guarantees, or urgency.
          </p>
        </header>

        <ol className="briefing-agenda">
          <li>Shared problems: fragmented data, missed opportunities, inefficient execution, owner dependency.</li>
          <li>Why waiting on another dashboard, or another hire alone, is not enough.</li>
          <li>Four industry demonstrations on the same platform.</li>
          <li>Approval-controlled execution and verification.</li>
          <li>Membership, named CSM, Academy, network, and realistic expectations.</li>
        </ol>

        <div className="briefing-chapters">
          {CHAPTERS.map(([num, title, line]) => (
            <article key={title}>
              <p className="public-kicker">Chapter {num} · Sample preview</p>
              <h2>{title}</h2>
              <p>{line}</p>
            </article>
          ))}
        </div>

        <div className="apply-card briefing-register">
          {result ? (
            <div className="apply-confirm">
              <h2>Registration received</h2>
              <p>{result.message}</p>
              <div className="public-cta">
                <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
                <Link to="/diagnostic" className="public-btn">Build your 90-day scaling plan</Link>
              </div>
            </div>
          ) : (
            <form className="funnel-form" onSubmit={submit}>
              <p className="public-kicker">Reserve a seat for the briefing</p>
              <label>Full name<input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></label>
              <label>Email<input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
              <label>Industry
                <select value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })}>
                  <option value="roofing">Roofing</option>
                  <option value="agency">Agency</option>
                  <option value="real-estate">Real estate</option>
                  <option value="advisory">Advisory</option>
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
        </div>

        <div className="next-step-bar briefing-handoff">
          <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
          <Link to="/diagnostic" className="public-btn">Build your 90-day scaling plan</Link>
        </div>
      </section>
    </PublicChrome>
  );
}
