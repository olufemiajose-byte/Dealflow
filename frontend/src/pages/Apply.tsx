import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import PublicChrome from "../components/PublicChrome";

const STEPS = ["Identity", "Company", "Fit"];
const DRAFT_KEY = "dealflow-apply-draft";

type ApplyForm = {
  full_name: string; email: string; company: string; website: string; industry: string;
  ownership_role: string; revenue_range: string; employees: string;
  objectives: string; constraints: string; systems: string; attribution: string;
};

const EMPTY: ApplyForm = {
  full_name: "", email: "", company: "", website: "", industry: "professional-services",
  ownership_role: "Owner", revenue_range: "1m_5m", employees: "",
  objectives: "", constraints: "", systems: "", attribution: "",
};

function loadDraft() {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return { step: 0, form: EMPTY };
    const parsed = JSON.parse(raw);
    return { step: parsed.step || 0, form: { ...EMPTY, ...(parsed.form || {}) } };
  } catch {
    return { step: 0, form: EMPTY };
  }
}

export default function Apply() {
  const draft = loadDraft();
  const [step, setStep] = useState(draft.step);
  const [form, setForm] = useState<ApplyForm>(draft.form);
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (result) return;
    localStorage.setItem(DRAFT_KEY, JSON.stringify({ step, form }));
  }, [step, form, result]);

  function set<K extends keyof ApplyForm>(key: K, value: string) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  function validateStep() {
    if (step === 0 && (!form.full_name.trim() || !form.email.trim() || !form.ownership_role.trim())) {
      return "Name, email, and ownership role are required.";
    }
    if (step === 1 && (!form.company.trim() || !form.industry.trim() || !form.employees.trim())) {
      return "Company, industry, and employees are required.";
    }
    if (step === 2 && (!form.objectives.trim() || !form.constraints.trim())) {
      return "Share the objective and the current constraint so qualification can be reviewed.";
    }
    return "";
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const problem = validateStep();
    if (problem) {
      setErr(problem);
      return;
    }
    if (step < STEPS.length - 1) {
      setErr("");
      setStep(step + 1);
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await api.post("/api/funnel/apply", form);
      setResult(res);
      localStorage.removeItem(DRAFT_KEY);
    } catch (e: any) {
      setErr(e.message);
    }
    setBusy(false);
  }

  return (
    <PublicChrome current="apply">
      <section className="public-section public-form-wrap">
        <p className="public-kicker">Private organization</p>
        <h1>Membership application</h1>
        <p className="public-lead">Qualification is based on ownership, maturity, and fit. There is no fake scarcity and no generic sales form.</p>
        <p className="public-note">Data-use note: the application is used to review admission, prepare onboarding, and contact you about membership. It is not sold.</p>
        <div className="public-steps">{STEPS.map((s, i) => <span key={s} className={i === step ? "on" : ""}>{s}</span>)}</div>
        {result ? (
          <div className="public-result">
            <h2>Application received</h2>
            <p>{result.message}</p>
            <p>Qualification: {result.qualification}. Next route: {result.route}.</p>
            {result.brief && (
              <article className="apply-brief">
                <h3>Implementation brief preview</h3>
                <p>{result.brief.title}</p>
                <p><strong>Objective.</strong> {result.brief.objective}</p>
                <p><strong>Constraint.</strong> {result.brief.constraint}</p>
                <ol>{(result.brief.first_30_days || []).map((line: string) => <li key={line}>{line}</li>)}</ol>
                <p className="public-note">{result.brief.note}</p>
              </article>
            )}
            <Link to="/login" className="public-btn">Member access</Link>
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
                <label>Industry
                  <select value={form.industry} onChange={(e) => set("industry", e.target.value)}>
                    <option value="roofing">Roofing</option>
                    <option value="real-estate">Real estate / land investing</option>
                    <option value="agency">Agency</option>
                    <option value="professional-services">Professional services</option>
                  </select>
                </label>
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
            {err && <div className="login-error" role="alert">{err}</div>}
            <div className="public-cta">
              {step > 0 && <button type="button" onClick={() => setStep(step - 1)}>Back</button>}
              <button className="primary" disabled={busy} type="submit">{step < STEPS.length - 1 ? "Continue" : busy ? "Submitting…" : "Submit application"}</button>
            </div>
          </form>
        )}
      </section>
    </PublicChrome>
  );
}
