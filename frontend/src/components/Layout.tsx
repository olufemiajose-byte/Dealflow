// The OS shell. Sidebar is the five pillars as configured for this role;
// modules the role does not need are absent, not grayed out.
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useSession } from "../store";
import Chat from "./Chat";

interface NavEntry {
  to: string;
  label: string;
  needs?: string[]; // module keys; entry appears if any is unlocked
}

const PILLAR_NAV: Record<string, NavEntry[]> = {
  select_markets: [
    { to: "/markets", label: "Markets" },
  ],
  marketing: [
    { to: "/marketing", label: "Campaigns", needs: ["mail_campaigns", "sms_campaigns", "lead_intake", "listing_marketing", "broker_outreach", "sphere_cadences", "marketing_kpis"] },
  ],
  acquire: [
    { to: "/pipeline", label: "Pipeline" },
    { to: "/map", label: "Map", needs: ["parcel_map", "datatree_lookup"] },
  ],
  sell: [
    { to: "/contacts?type=buyer", label: "Buyers", needs: ["buyer_list", "buyer_crm", "blast_lists"] },
  ],
  manage: [
    { to: "/manage", label: "Manage" },
    { to: "/contacts", label: "Contacts" },
  ],
};

export default function Layout() {
  const { flags, user, logout } = useSession();
  const [chatOpen, setChatOpen] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const modules = new Set(flags.modules || []);
  const pillarOrder = flags.pillar_order || ["select_markets", "marketing", "acquire", "sell", "manage"];
  const pillars = flags.pillars || {};

  const visible = (e: NavEntry) => !e.needs || e.needs.some((m) => modules.has(m));

  return (
    <div className="app-shell">
      <aside className={`sidebar${navOpen ? " open" : ""}`}>
        <div className="logo">Deal<span>Flow</span></div>
        <div className="logo-sub">{flags.label || "Operating System"}{flags.tier === "light" ? " · Expanding" : ""}</div>
        <NavLink to="/" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)} end>
          Dashboard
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
                  {e.label}
                </NavLink>
              ))}
            </div>
          );
        })}
        <div className="nav-pillar">System</div>
        <NavLink to="/documents" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
          Documents
        </NavLink>
        <NavLink to="/settings" className={({ isActive }) => `nav-item${isActive ? " active" : ""}`} onClick={() => setNavOpen(false)}>
          Settings
        </NavLink>
        <div style={{ marginTop: "auto", padding: "14px 10px 4px" }}>
          <div style={{ fontSize: 12.5, color: "var(--text-dim)", marginBottom: 8 }}>{user?.full_name}</div>
          <button className="ghost small" onClick={logout}>Sign out</button>
        </div>
      </aside>

      <main className="main">
        <div style={{ display: "flex", gap: 10, marginBottom: 6 }}>
          <button className="ghost small" style={{ display: "none" }} onClick={() => setNavOpen(!navOpen)}>Menu</button>
        </div>
        <div className="main-narrow">
          <Outlet />
        </div>
      </main>

      {chatOpen ? (
        <Chat onClose={() => setChatOpen(false)} />
      ) : (
        <button
          className="primary"
          style={{ position: "fixed", bottom: 22, right: 22, borderRadius: 99, padding: "12px 20px", zIndex: 30 }}
          onClick={() => setChatOpen(true)}
        >
          Ask your COO
        </button>
      )}
    </div>
  );
}
