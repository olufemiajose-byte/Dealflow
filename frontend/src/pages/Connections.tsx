import { useEffect, useState } from "react";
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
    </div>
  );
}
