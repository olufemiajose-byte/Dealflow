import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import PublicChrome from "../components/PublicChrome";

const STEPS = [
  ["01", "Identity"],
  ["02", "Company"],
  ["03", "Operating Fit"],
] as const;
const DRAFT_KEY = "dealflow-apply-draft";
const WHOP_CHECKOUT = "https://whop.com/checkout/plan_Lqw2ejcMvo7HG";
const CHECKOUT_FALLBACK =
  "Your application is saved. Enrollment checkout opens once billing is configured on this host. You may also continue to the live membership checkout.";

type MembershipTier = "private" | "portfolio";

type ApplyForm = {
  full_name: string; email: string; company: string; website: string; industry: string;
  ownership_role: string; revenue_range: string; employees: string;
  objectives: string; constraints: string; systems: string; attribution: string;
  tier: MembershipTier;
};

const EMPTY: ApplyForm = {
  full_name: "", email: "", company: "", website: "", industry: "advisory",
  ownership_role: "Owner", revenue_range: "1m_5m", employees: "",
  objectives: "", constraints: "", systems: "", attribution: "",
  tier: "private",
};

function readTier(raw: string | null): MembershipTier {
  return raw === "portfolio" ? "portfolio" : "private";
}

function loadDraft(tier: MembershipTier) {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return { step: 0, form: { ...EMPTY, tier, revenue_range: tier === "portfolio" ? "20m_50m" : EMPTY.revenue_range } };
    const parsed = JSON.parse(raw);
    return {
      step: parsed.step || 0,
      form: { ...EMPTY, ...(parsed.form || {}), tier },
    };
  } catch {
    return { step: 0, form: { ...EMPTY, tier } };
  }
}

export default function Apply() {
  const [params] = useSearchParams();
  const tier = readTier(params.get("tier"));
  const draft = useMemo(() => loadDraft(tier), [tier]);
  const [step, setStep] = useState(draft.step);
  const [form, setForm] = useState<ApplyForm>(draft.form);
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [checkoutBusy, setCheckoutBusy] = useState(false);
  const [checkoutNote, setCheckoutNote] = useState("");
  const [checkoutUrl, setCheckoutUrl] = useState("");

  useEffect(() => {
    setForm((current) => ({ ...current, tier }));
  }, [tier]);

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
      return "Share the objective and the current constraint so admission can be reviewed.";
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
      const res = await api.post("/api/funnel/apply", { ...form, tier });
      setResult(res);
      localStorage.removeItem(DRAFT_KEY);
    } catch (e: any) {
      setErr(e.message || "The application could not be submitted. Please try again.");
    }
    setBusy(false);
  }

  async function enroll() {
    if (!result?.id) return;
    setCheckoutBusy(true);
    setCheckoutNote("");
    setCheckoutUrl("");
    setErr("");
    try {
      const res = await api.post("/api/membership/checkout", {
        application_id: result.id,
        email: form.email,
      });
      const nextUrl = res?.checkout_url || res?.url;
      if (nextUrl) {
        window.location.href = nextUrl;
        return;
      }
      setCheckoutUrl(WHOP_CHECKOUT);
      setCheckoutNote(res?.message || CHECKOUT_FALLBACK);
    } catch (e: any) {
      setCheckoutUrl(WHOP_CHECKOUT);
      setCheckoutNote(e.message || CHECKOUT_FALLBACK);
    }
    setCheckoutBusy(false);
  }

  const portfolio = tier === "portfolio";

  return (
    <PublicChrome current="apply">
      <section className="funnel-page apply-page">
        <header className="funnel-page-head">
          <p className="public-kicker">{portfolio ? "Portfolio & Institutional" : "Private membership"}</p>
          <h1>{portfolio ? "Portfolio application" : "Membership application"}</h1>
          <p className="funnel-subhead">
            {portfolio
              ? "For multi-entity owners, holding companies, and $20M+ operators. Admission is reviewed privately. Pricing begins at $3,500 / month."
              : "For principals of one operating company. Qualification is based on ownership, maturity, and fit."}
          </p>
          <p className="public-note">
            Data-use note: the application is used to review admission, prepare onboarding, and contact you about membership. It is not sold.
          </p>
        </header>

        <div className="apply-card">
          <div className="funnel-steps apply-steps" aria-label="Application progress">
            {STEPS.map(([num, label], i) => (
              <span key={label} className={i === step || result ? "on" : ""}>
                {num} {label}
              </span>
            ))}
          </div>

          {result ? (
            <div className="apply-confirm">
              <h2>Application received</h2>
              <p>{result.message}</p>
              <p>Qualification: {result.qualification}. Next step: {result.next_step || result.route}</p>
              {result.brief && (
                <article className="apply-brief">
                  <p className="public-kicker">30-Day Implementation Brief</p>
                  <h3>{result.brief.title}</h3>
                  <p><strong>Objective.</strong> {result.brief.objective}</p>
                  <p><strong>Constraint.</strong> {result.brief.constraint}</p>
                  <ol>{(result.brief.first_30_days || []).map((line: string) => <li key={line}>{line}</li>)}</ol>
                  <p className="public-note">{result.brief.note}</p>
                </article>
              )}
              <div className="public-cta">
                {portfolio || result.tier === "portfolio" ? (
                  <p className="checkout-note" role="status">
                    A principal from the house will contact you to arrange Portfolio &amp; Institutional admission. There is no public checkout for this membership.
                  </p>
                ) : (
                  <button className="primary" type="button" disabled={checkoutBusy} onClick={enroll}>
                    {checkoutBusy ? "Opening enrollment…" : "Proceed to $1,000/mo Enrollment"}
                  </button>
                )}
                <Link to="/login" className="public-btn">Member access</Link>
              </div>
              {checkoutNote && <p className="checkout-note" role="status">{checkoutNote}</p>}
              {checkoutUrl && (
                <p className="checkout-note">
                  <a href={checkoutUrl}>Continue to membership enrollment</a>
                </p>
              )}
            </div>
          ) : (
            <form className="funnel-form" onSubmit={submit}>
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
                  <label>{portfolio ? "Companies in the portfolio" : "Employees"}<input value={form.employees} onChange={(e) => set("employees", e.target.value)} required /></label>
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
                  <label>How did you hear about DealFlow<input value={form.attribution} onChange={(e) => set("attribution", e.target.value)} placeholder="Briefing, referral, 90-day plan" /></label>
                </>
              )}
              {err && <div className="login-error" role="alert">{err}</div>}
              <div className="public-cta">
                {step > 0 && <button type="button" onClick={() => setStep(step - 1)}>Back</button>}
                <button className="primary" disabled={busy} type="submit">{step < STEPS.length - 1 ? "Continue" : busy ? "Submitting…" : "Submit application"}</button>
              </div>
            </form>
          )}
        </div>
      </section>
    </PublicChrome>
  );
}
