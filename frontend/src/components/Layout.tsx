// The OS shell. Sidebar is the five pillars as configured for this role;
// modules the role does not need are absent, not grayed out.
import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useSession } from "../store";
import Chat from "./Chat";

const I = {
  agent: <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />,
  dash: <path d="M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z" />,
  markets: <path d="M3 21h18M6 21V10l6-7 6 7v11M10 21v-6h4v6" />,
  campaigns: <path d="M3 11l18-7-7 18-2.5-7.5L3 11z" />,
  dialer: <path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3 19.5 19.5 0 0 1-6-6 19.8 19.8 0 0 1-3-8.7A2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 2 .7 2.9a2 2 0 0 1-.5 2.1L8 10a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.5c1 .3 2 .6 3 .7a2 2 0 0 1 1.6 2z" />,
  messages: <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />,
  pipeline: <path d="M4 4h4v16H4zM10 4h4v10h-4zM16 4h4v7h-4z" />,
  map: <path d="M9 20l-6-3V4l6 3 6-3 6 3v13l-6-3-6 3zM9 7v13M15 4v13" />,
  buyers: <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8" />,
  manage: <path d="M12 2v4M12 18v4M4.9 4.9l2.9 2.9M16.2 16.2l2.9 2.9M2 12h4M18 12h4M4.9 19.1l2.9-2.9M16.2 7.8l2.9-2.9" />,
  contacts: <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z" />,
  documents: <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M9 13h6M9 17h6" />,
  settings: <path d="M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3h0a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5h0a1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9v0a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />,
  menu: <path d="M3 6h18M3 12h18M3 18h18" />,
  work: <path d="M9 11l3 3L22 4M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />,
  connections: <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />,
  academy: <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20M4 19.5A2.5 2.5 0 0 0 6.5 22H20V2H6.5A2.5 2.5 0 0 0 4 4.5z" />,
  network: <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8" />,
  membership: <path d="M12 2l3 7h7l-5.5 4.5L18.5 21 12 16.8 5.5 21l2-7.5L2 9h7z" />,
};

function Icon({ d }: { d: React.ReactNode }) {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {d}
    </svg>
  );
}

interface NavEntry {
  to: string;
  label: string;
  icon: React.ReactNode;
  needs?: string[]; // module keys; entry appears if any is unlocked
}

const PILLAR_NAV: Record<string, NavEntry[]> = {
  select_markets: [
    { to: "/markets", label: "Markets", icon: I.markets },
  ],
  marketing: [
    { to: "/marketing", label: "Campaigns", icon: I.campaigns, needs: ["mail_campaigns", "sms_campaigns", "lead_intake", "listing_marketing", "broker_outreach", "sphere_cadences", "marketing_kpis"] },
    { to: "/dialer", label: "Dialer", icon: I.dialer, needs: ["dialer"] },
    { to: "/messages", label: "Messages", icon: I.messages, needs: ["texting"] },
  ],
  acquire: [
    { to: "/pipeline", label: "Pipeline", icon: I.pipeline },
    { to: "/map", label: "Map", icon: I.map },
  ],
  sell: [
    { to: "/contacts?type=buyer", label: "Buyers", icon: I.buyers, needs: ["buyer_list", "buyer_crm", "blast_lists"] },
  ],
  manage: [
    { to: "/manage", label: "Manage", icon: I.manage },
    { to: "/contacts", label: "Contacts", icon: I.contacts },
  ],
};

function getTheme(): string {
  return localStorage.getItem("df_theme") || "light";
}

export function applyTheme(t: string) {
  document.documentElement.dataset.theme = t;
  localStorage.setItem("df_theme", t);
}

export default function Layout() {
  const { flags, user, org, logout } = useSession();
  const { pathname } = useLocation();
  const [chatOpen, setChatOpen] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const [theme, setTheme] = useState(getTheme());
  const isAgentHome = pathname === "/";
  const hideFab = ["/", "/work", "/connections", "/academy", "/network", "/membership"].includes(pathname);
  const pickTheme = (t: string) => {
    applyTheme(t);
    setTheme(t);
  };
  const modules = new Set(flags.modules || []);
  const pillarOrder = flags.pillar_order || ["select_markets", "marketing", "acquire", "sell", "manage"];
  const pillars = flags.pillars || {};

  const visible = (e: NavEntry) => !e.needs || e.needs.some((m) => modules.has(m));
  const initials = (user?.full_name || "?").split(" ").map((w: string) => w[0]).slice(0, 2).join("");

  return (
    <div className="app-shell">
      {navOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setNavOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside className={`sidebar${navOpen ? " open" : ""}`}>
        <div className="side-brand">
          <div className="logo">Deal<span>Flow</span></div>
          <div className="logo-sub">{flags.label || "Operating System"}{flags.tier === "light" ? " · Expanding" : ""}</div>
        </div>

        <div className="side-nav-scroll">
          <div className="nav-pillar">Intelligence</div>
          <NavLink to="/" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)} end>
            <Icon d={I.agent} /> COO Workspace
          </NavLink>
          <NavLink to="/work" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.work} /> Work
          </NavLink>
          <NavLink to="/connections" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.connections} /> Connections
          </NavLink>
          <NavLink to="/academy" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.academy} /> Academy
          </NavLink>
          <NavLink to="/network" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.network} /> Network
          </NavLink>
          <NavLink to="/membership" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.membership} /> Membership
          </NavLink>
          <div className="nav-pillar">Operations</div>
          <NavLink to="/dashboard" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.dash} /> Dashboard
          </NavLink>
          {pillarOrder.map((pk) => {
            const entries = (PILLAR_NAV[pk] || []).filter(visible);
            if (!entries.length) return null;
            return (
              <div key={pk}>
                <div className="nav-pillar">{(pillars as any)[pk]?.label || pk.replace("_", " ")}</div>
                {entries.map((e) => (
                  <NavLink
                    key={e.to}
                    to={e.to}
                    onClick={() => setNavOpen(false)}
                    className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
                  >
                    <Icon d={e.icon} /> {e.label}
                  </NavLink>
                ))}
              </div>
            );
          })}
          <div className="nav-pillar">System</div>
          <NavLink to="/documents" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.documents} /> Documents
          </NavLink>
          <NavLink to="/settings" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
            <Icon d={I.settings} /> Settings
          </NavLink>
        </div>

        <div className="side-foot">
          <div className="theme-toggle">
            <button type="button" className={theme === "light" ? "on" : ""} onClick={() => pickTheme("light")}>Light</button>
            <button type="button" className={theme === "dark" ? "on" : ""} onClick={() => pickTheme("dark")}>Dark</button>
          </div>
          <div className="side-user">
            <div className="avatar">{initials}</div>
            <div style={{ overflow: "hidden" }}>
              <div style={{ fontSize: 13, fontWeight: 600, whiteSpace: "nowrap", textOverflow: "ellipsis", overflow: "hidden" }}>{user?.full_name}</div>
              <div style={{ fontSize: 11.5, color: "var(--side-dim)", whiteSpace: "nowrap", textOverflow: "ellipsis", overflow: "hidden" }}>{org?.name}</div>
            </div>
            <button type="button" className="ghost small" style={{ marginLeft: "auto" }} onClick={logout} title="Sign out">Exit</button>
          </div>
        </div>
      </aside>

      <div className="app-content">
        <div className="mobile-topbar">
          <button
            type="button"
            className="ghost small mobile-menu-btn"
            aria-label="Open navigation"
            onClick={() => setNavOpen(true)}
          >
            <Icon d={I.menu} />
          </button>
          <div className="mobile-brand">Deal<span>Flow</span></div>
          <span className="mobile-role">{flags.label || "Operating System"}</span>
        </div>

        <main className={`main${isAgentHome ? " main-workspace" : ""}`}>
          {isAgentHome ? (
            <Outlet />
          ) : (
            <div className="main-narrow">
              <Outlet />
            </div>
          )}
        </main>
      </div>

      {!hideFab && (
        chatOpen ? (
          <Chat onClose={() => setChatOpen(false)} />
        ) : (
          <button type="button" className="primary coo-fab" onClick={() => setChatOpen(true)}>
            Ask your COO
          </button>
        )
      )}
    </div>
  );
}
