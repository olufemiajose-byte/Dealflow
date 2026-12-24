import { type ReactNode } from "react";
import { Link } from "react-router-dom";
import BrandMark from "./BrandMark";

export default function PublicChrome({
  children,
  current,
}: {
  children: ReactNode;
  current?: "diagnostic" | "briefing" | "apply" | "login";
}) {
  return (
    <div className="public-shell funnel-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <nav className="public-nav">
          <Link to="/diagnostic" className={current === "diagnostic" ? "on" : ""}>Diagnostic</Link>
          <Link to="/briefing" className={current === "briefing" ? "on" : ""}>Briefing</Link>
          <Link to="/apply" className={current === "apply" ? "on" : ""}>Apply</Link>
          <Link to="/login" className={current === "login" ? "on" : ""}>Member access</Link>
        </nav>
      </header>
      {children}
      <footer className="public-foot">
        <span>DealFlow. Understand the business. Identify what needs improvement. Implement the work.</span>
        <span>Membership admission is selective. Outcomes are published only when verified and consented.</span>
      </footer>
    </div>
  );
}
