import { useEffect, useState } from "react";
import { api } from "../api";

export default function Network() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { api.get("/api/network").then(setData).catch(() => {}); }, []);
  if (!data) return <div className="empty">Loading network.</div>;
  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Network</h1>
          <div className="page-sub">Private circles. Introductions require mutual consent.</div>
        </div>
      </div>
      <p className="page-sub" style={{ marginBottom: 16 }}>{data.note}</p>
      <div className="platform-stack">
        {(data.circles || []).map((c: any) => (
          <div key={c.id} className="platform-row">
            <div>
              <strong>{c.name}</strong>
              <p>{c.description}</p>
              <p className="page-sub">{c.criteria}</p>
            </div>
          </div>
        ))}
      </div>
      <div className="empty">No introductions or events are scheduled in this environment.</div>
    </div>
  );
}
