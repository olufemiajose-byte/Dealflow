import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import BrandMark from "../components/BrandMark";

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
    <div className="public-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <Link to="/">Home</Link>
          <Link to="/diagnostic">Diagnostic</Link>
          <Link to="/apply">Apply</Link>
        </nav>
      </header>
      <section className="public-section public-form-wrap">
        <p className="public-kicker">Briefing</p>
        <h1>How to install an AI executive team into your business</h1>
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
        {result ? (
          <div className="public-result">
            <h2>Registration received</h2>
            <p>{result.message}</p>
          </div>
        ) : (
          <form className="public-form" onSubmit={submit}>
            <label>Full name<input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></label>
            <label>Email<input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
            <label>Industry<input value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} /></label>
            <label>Revenue range<input value={form.revenue_range} onChange={(e) => setForm({ ...form, revenue_range: e.target.value })} /></label>
            <label>Employees<input value={form.employees} onChange={(e) => setForm({ ...form, employees: e.target.value })} /></label>
            <label>Primary constraint<input value={form.constraint_note} onChange={(e) => setForm({ ...form, constraint_note: e.target.value })} /></label>
            <label>Current software<input value={form.software} onChange={(e) => setForm({ ...form, software: e.target.value })} /></label>
            {err && <div style={{ color: "var(--red)" }}>{err}</div>}
            <button className="primary" type="submit">Register</button>
          </form>
        )}
      </section>
    </div>
  );
}
