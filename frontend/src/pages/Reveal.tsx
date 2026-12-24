// The workspace reveal. One screen: here is your operating system.
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

export default function Reveal() {
  const nav = useNavigate();
  const { refresh } = useSession();
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.get("/api/onboarding/reveal").then(setData).catch((e) => setErr(e.message));
  }, []);

  async function enter() {
    await refresh();
    nav("/");
  }

  if (err) return <div className="empty" style={{ paddingTop: 120 }}>{err}</div>;
  if (!data) return <div className="empty" style={{ paddingTop: 120 }}>Configuring.</div>;

  const order: string[] = data.pillar_order || Object.keys(data.pillars || {});

  return (
    <div className="onboard-shell" style={{ overflowY: "auto" }}>
      <div style={{ width: "100%", maxWidth: 900, padding: "56px 20px" }}>
        <div style={{ textAlign: "center", marginBottom: 36 }}>
          <div className="pill" style={{ marginBottom: 14 }}>{data.role_label}{data.tier === "light" ? " · Expanding" : ""}</div>
          <h1 style={{ fontSize: 34 }}>{data.headline}</h1>
          <p className="page-sub" style={{ marginTop: 10 }}>
            Intelligence, execution, Academy, and network. Configured for how this company actually operates.
            {data.goal ? ` The goal on file: ${data.goal}.` : ""}
          </p>
        </div>
        <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))" }}>
          {order.map((pk: string, i: number) => {
            const p = data.pillars?.[pk];
            if (!p) return null;
            return (
              <div key={pk} className="card">
                <div className="stat-label">Pillar {i + 1}</div>
                <h3 style={{ margin: "6px 0" }}>{p.label}</h3>
                <p style={{ color: "var(--text-dim)", fontSize: 13 }}>{p.description}</p>
              </div>
            );
          })}
        </div>
        <div style={{ textAlign: "center", marginTop: 36 }}>
          <button className="primary" style={{ padding: "12px 30px", fontSize: 15 }} onClick={enter}>
            Open my operating system
          </button>
          <p style={{ color: "var(--text-faint)", fontSize: 12.5, marginTop: 12 }}>
            Your first briefing is already waiting.
          </p>
        </div>
      </div>
    </div>
  );
}
