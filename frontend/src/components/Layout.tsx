// Signed-in shell. Thin full-width header, no left sidebar.
// Navigation: Intelligence | Work | Connections | Academy | Network | Membership.
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useSession } from "../store";
import BrandMark from "./BrandMark";
import Chat from "./Chat";

const PRIMARY_NAV = [
  { to: "/intelligence", label: "Intelligence", end: true },
  { to: "/work", label: "Work" },
  { to: "/connections", label: "Connections" },
  { to: "/academy", label: "Academy" },
  { to: "/network", label: "Network" },
  { to: "/membership", label: "Membership" },
];

export default function Layout() {
  const { user, org, logout } = useSession();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [chatOpen, setChatOpen] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const isAgentHome = pathname === "/" || pathname === "/intelligence";
  const hideFab = ["/", "/intelligence", "/work", "/connections", "/academy", "/network", "/membership"].includes(pathname);
  const initials = (user?.full_name || "?").split(" ").map((w: string) => w[0]).slice(0, 2).join("");

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setNavOpen(false);
        setMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    setNavOpen(false);
    setMenuOpen(false);
  }, [pathname]);

  return (
    <div className="app-shell app-shell-header">
      <header className="app-header">
        <NavLink to="/intelligence" className="app-brand" onClick={() => setNavOpen(false)}>
          <BrandMark />
          <span>DealFlow</span>
        </NavLink>

        <nav className={`app-nav${navOpen ? " open" : ""}`} aria-label="Primary">
          {PRIMARY_NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `app-nav-link${isActive ? " active" : ""}`}
              onClick={() => setNavOpen(false)}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="app-header-right">
          <button
            type="button"
            className="avatar-pill"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((v) => !v)}
          >
            <span className="avatar">{initials}</span>
            <span className="avatar-name">{user?.full_name?.split(" ")[0] || "Member"}</span>
          </button>
          {menuOpen && (
            <div className="avatar-menu">
              <div className="avatar-menu-meta">{org?.name}</div>
              <button type="button" className="ghost small" onClick={() => { setMenuOpen(false); navigate("/settings"); }}>Settings</button>
              <button type="button" className="ghost small" onClick={() => { logout(); navigate("/login"); }}>Sign out</button>
            </div>
          )}
          <button
            type="button"
            className="ghost small mobile-menu-btn"
            aria-label={navOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={navOpen}
            onClick={() => setNavOpen((v) => !v)}
          >
            {navOpen ? "Close" : "Menu"}
          </button>
        </div>
      </header>

      {navOpen && (
        <button
          type="button"
          className="app-nav-backdrop"
          aria-label="Close navigation"
          onClick={() => setNavOpen(false)}
        />
      )}

      <div className="app-content">
        <main className={`main${isAgentHome ? " main-workspace" : ""}`}>
          {isAgentHome ? <Outlet /> : <div className="main-narrow"><Outlet /></div>}
        </main>
      </div>

      {!hideFab && (
        chatOpen ? (
          <Chat onClose={() => setChatOpen(false)} />
        ) : (
          <button type="button" className="primary coo-fab" onClick={() => setChatOpen(true)}>
            Ask DealFlow
          </button>
        )
      )}
    </div>
  );
}
