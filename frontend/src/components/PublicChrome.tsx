import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import BrandMark from "./BrandMark";

export default function PublicChrome({
  children,
  current,
}: {
  children: ReactNode;
  current?: "diagnostic" | "briefing" | "apply" | "login";
}) {
  const [navOpen, setNavOpen] = useState(false);

  return (
    <div className="public-shell funnel-shell">
      <header className="public-top">
        <Link to="/" className="public-brand"><BrandMark size={18} /> DealFlow</Link>
        <button
          type="button"
          className="public-menu-btn"
          aria-expanded={navOpen}
          aria-label={navOpen ? "Close menu" : "Open menu"}
          onClick={() => setNavOpen((v) => !v)}
        >
          {navOpen ? "Close" : "Menu"}
        </button>
        <nav className={`public-nav${navOpen ? " open" : ""}`}>
          <Link to="/diagnostic" className={current === "diagnostic" ? "on" : ""} onClick={() => setNavOpen(false)}>90-Day Plan</Link>
          <Link to="/briefing" className={current === "briefing" ? "on" : ""} onClick={() => setNavOpen(false)}>Briefing</Link>
          <Link to="/apply" className={`public-nav-cta${current === "apply" ? " on" : ""}`} onClick={() => setNavOpen(false)}>Apply for Membership</Link>
          <Link to="/login" className={current === "login" ? "on" : ""} onClick={() => setNavOpen(false)}>Member access</Link>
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
