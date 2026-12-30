import { Link, useParams } from "react-router-dom";
import BrandMark from "../components/BrandMark";

const COPY: Record<string, { title: string; line: string; points: string[] }> = {
  roofing: {
    title: "Roofing operators",
    line: "Investigate where estimates and job profit are lost.",
    points: ["Estimate profitability", "Unsold proposals", "Sales capacity", "Geographic performance"],
  },
  "real-estate": {
    title: "Real estate operators",
    line: "Find viable opportunities already inside the company.",
    points: ["Seller conversations", "Offer acceptance", "Hold periods", "Disposition profitability"],
  },
  agency: {
    title: "Agency owners",
    line: "Revenue grows, but profit does not.",
    points: ["Client margins", "Scope creep", "Utilization", "Retention"],
  },
  "professional-services": {
    title: "Professional services",
    line: "Know what needs attention before the day starts.",
    points: ["Acquisition", "Collections", "Delivery capacity", "Client expansion"],
  },
  "plumbing-hvac": {
    title: "Plumbing and HVAC",
    line: "Dispatch, utilization, renewals, and pricing.",
    points: ["Technician utilization", "Maintenance renewals", "Pricing", "Callback rates"],
  },
  ecommerce: {
    title: "E-commerce",
    line: "Contribution margin, creative fatigue, and checkout.",
    points: ["Contribution margin", "Inventory", "Repeat purchase", "Checkout friction"],
  },
  construction: {
    title: "Construction",
    line: "Overruns, subcontractors, receivables, and estimating.",
    points: ["Job cost", "Receivables", "Estimating accuracy", "Subcontractor performance"],
  },
  consulting: {
    title: "Consulting firms",
    line: "Acquisition, collections, delivery capacity, and expansion.",
    points: ["Pipeline quality", "Collections", "Utilization", "Expansion"],
  },
};

export default function Vertical() {
  const { industry } = useParams();
  const page = COPY[industry || ""] || COPY["professional-services"];
  return (
    <div className="public-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <Link to="/diagnostic">90-Day Plan</Link>
          <Link to="/apply">Apply for Membership</Link>
        </nav>
      </header>
      <section className="public-hero">
        <p className="public-kicker">Industry entry</p>
        <h1>{page.title}</h1>
        <p className="public-lead">{page.line}</p>
        <div className="public-cta">
          <Link to="/apply" className="primary public-btn">Apply for Membership</Link>
          <Link to="/diagnostic" className="public-btn">Build your 90-day scaling plan</Link>
        </div>
      </section>
      <section className="public-section">
        <h2>What DealFlow investigates first</h2>
        <ul className="public-points">
          {page.points.map((p) => <li key={p}>{p}</li>)}
        </ul>
        <p className="public-note">These are investigation areas, not claimed results.</p>
      </section>
    </div>
  );
}
