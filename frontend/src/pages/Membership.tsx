import { useEffect, useState } from "react";
import { api } from "../api";

export default function Membership() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { api.get("/api/membership").then(setData).catch(() => {}); }, []);
  if (!data) return <div className="empty">Loading membership.</div>;
  const steps = data.onboarding?.steps || [];
  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Membership</h1>
          <div className="page-sub">Named CSM, onboarding, and verified recognition.</div>
        </div>
      </div>
      <section className="platform-block">
        <h2>Customer success</h2>
        <p><strong>{data.csm?.csm_name}</strong></p>
        <p className="page-sub">{data.csm?.csm_email}</p>
        <p className="page-sub">{data.membership_price?.note}</p>
      </section>
      <section className="platform-block">
        <h2>Onboarding</h2>
        {steps.map((s: any) => (
          <div key={s.title} className="platform-row">
            <div>
              <strong>{s.title}</strong>
              <p className="page-sub">Day {s.day}</p>
            </div>
            <span className={`pill ${s.status === "complete" ? "" : "dim"}`}>{s.status}</span>
          </div>
        ))}
      </section>
      <section className="platform-block">
        <h2>Achievements and loyalty</h2>
        <p className="page-sub">Revenue awards stay locked until collections are verified. Loyalty is time-based and cannot be purchased.</p>
        {(data.achievements || []).map((a: any) => (
          <div key={a.id} className="platform-row">
            <div>
              <strong>{a.kind === "revenue" ? "Revenue award" : "Loyalty"} · {a.threshold_label}</strong>
              <p className="page-sub">{a.evidence?.reason || a.evidence?.note}</p>
            </div>
            <span className={`pill ${a.status === "locked" ? "dim" : ""}`}>{a.status}</span>
          </div>
        ))}
      </section>
    </div>
  );
}
