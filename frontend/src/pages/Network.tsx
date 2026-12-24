import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Network() {
  const { toast } = useSession();
  const [data, setData] = useState<any>(null);
  const [revenue, setRevenue] = useState("all");
  const [industry, setIndustry] = useState("all");
  const [objective, setObjective] = useState("all");

  const load = () => {
    const params = new URLSearchParams({ revenue_band: revenue, industry, objective });
    api.get(`/api/network?${params}`).then(setData).catch((e) => toast(e.message));
  };
  useEffect(() => { load(); }, [revenue, industry, objective]);

  async function requestIntro(circle: any) {
    try {
      await api.post("/api/network/introductions", { target_label: circle.name, circle_slug: circle.slug });
      toast("Introduction requested. Mutual consent is required.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function decide(id: string, status: "accepted" | "declined") {
    await api.post(`/api/network/introductions/${id}`, { status });
    load();
  }

  async function rsvp(eventId: string) {
    await api.post(`/api/network/events/${eventId}/rsvp`);
    load();
  }

  if (!data) return <div className="empty">Loading network.</div>;
  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Network</h1>
          <div className="page-sub">Private circles. Introductions require mutual consent.</div>
        </div>
      </div>
      <div className="filter-pills">
        {["all", "1m_5m", "5m_20m", "20m_50m"].map((v) => (
          <button key={v} className={`suggest-pill${revenue === v ? " on" : ""}`} onClick={() => setRevenue(v)}>{v === "all" ? "All revenue" : v.replace("_", "–")}</button>
        ))}
        {["all", "trades", "real-estate"].map((v) => (
          <button key={v} className={`suggest-pill${industry === v ? " on" : ""}`} onClick={() => setIndustry(v)}>{v === "all" ? "All industries" : v}</button>
        ))}
        {["all", "operating-constraint", "job-profit", "pipeline"].map((v) => (
          <button key={v} className={`suggest-pill${objective === v ? " on" : ""}`} onClick={() => setObjective(v)}>{v === "all" ? "All objectives" : v}</button>
        ))}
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
            <button className="primary small" onClick={() => requestIntro(c)}>Request intro</button>
          </div>
        ))}
      </div>
      <section className="platform-block" style={{ marginTop: 28 }}>
        <h2>Introductions</h2>
        {(data.introductions || []).length === 0 && <div className="empty">No introduction requests yet.</div>}
        {(data.introductions || []).map((intro: any) => (
          <div key={intro.id} className="platform-row">
            <div>
              <strong>{intro.target_label}</strong>
              <p className="page-sub">{intro.status}</p>
            </div>
            {intro.status === "pending" && (
              <div className="platform-actions">
                <button className="small" onClick={() => decide(intro.id, "accepted")}>Accept</button>
                <button className="small" onClick={() => decide(intro.id, "declined")}>Decline</button>
              </div>
            )}
          </div>
        ))}
      </section>
      <section className="platform-block">
        <h2>Events</h2>
        {(data.events || []).map((ev: any) => (
          <div key={ev.id} className="platform-row">
            <div>
              <strong>{ev.title}</strong>
              <p>{ev.description}</p>
              <p className="page-sub">{ev.location} · {ev.starts_at ? new Date(ev.starts_at).toLocaleString() : ""}</p>
            </div>
            <button className="small" onClick={() => rsvp(ev.id)}>{ev.rsvp ? "Cancel RSVP" : "RSVP"}</button>
          </div>
        ))}
      </section>
    </div>
  );
}
