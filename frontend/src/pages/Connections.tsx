import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";

export default function Connections() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { api.get("/api/connections").then(setData).catch(() => {}); }, []);
  if (!data) return <div className="empty">Loading connections.</div>;

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Connections</h1>
          <div className="page-sub">Capability, health, and honest status. Authentication is never simulated.</div>
        </div>
        <span className={`pill ${data.data_mode === "sample" ? "amber" : ""}`}>
          {data.data_mode === "sample" ? "Sample workspace data" : "Live workspace"}
        </span>
      </div>
      <p className="page-sub" style={{ marginBottom: 16 }}>{data.note}</p>
      <div className="platform-stack">
        {(data.connections || []).map((c: any) => (
          <div key={c.id} className="platform-row">
            <div>
              <strong>{c.display_name}</strong>
              <p className="page-sub">{c.category} · {(c.capabilities || []).join(", ")}</p>
              <p className="page-sub">
                Read {c.permissions?.read ? "allowed" : "not granted"} · Write {c.permissions?.write ? "approval required" : "not granted"}
              </p>
              <p>{c.detail}</p>
            </div>
            <div className="platform-actions">
              <span className={`pill ${c.status === "connected" ? "" : c.status === "fallback" ? "amber" : "dim"}`}>
                {c.status.replace("_", " ")}
              </span>
              <span className="pill dim">{c.data_mode === "sample" ? "Sample / mock" : c.data_mode === "live" ? "Live" : "No data"}</span>
            </div>
          </div>
        ))}
      </div>
      <section className="platform-block" style={{ marginTop: 28 }}>
        <h2>Operating records</h2>
        <p className="page-sub">Pipeline, contacts, documents, and market tools remain available here.</p>
        <div className="ws-chip-links">
          <Link to="/pipeline" className="pill dim">Pipeline</Link>
          <Link to="/contacts" className="pill dim">Contacts</Link>
          <Link to="/documents" className="pill dim">Documents</Link>
          <Link to="/markets" className="pill dim">Markets</Link>
          <Link to="/map" className="pill dim">Map</Link>
          <Link to="/messages" className="pill dim">Messages</Link>
          <Link to="/dialer" className="pill dim">Dialer</Link>
        </div>
      </section>
    </div>
  );
}
