import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Membership() {
  const { toast } = useSession();
  const [data, setData] = useState<any>(null);
  const [agenda, setAgenda] = useState<string[] | null>(null);
  const [profile, setProfile] = useState<any>({});

  const load = () => api.get("/api/membership").then((res) => {
    setData(res);
    setProfile(res.profile || {});
  }).catch((e) => toast(e.message));
  useEffect(() => { load(); }, []);

  async function toggle(index: number, complete: boolean) {
    const res = await api.post(`/api/membership/onboarding/${index}`, { complete });
    setData(res);
  }

  async function prepareAgenda() {
    const res = await api.post("/api/membership/agenda");
    setAgenda(res.agenda || []);
  }

  async function saveProfile() {
    const res = await api.post("/api/membership/profile", {
      ...profile,
      annual_revenue: profile.annual_revenue ? Number(profile.annual_revenue) : null,
      employees: profile.employees ? Number(profile.employees) : null,
    });
    setData(res);
    toast("Workspace profile saved.");
  }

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
        <button className="primary small" onClick={prepareAgenda}>Prepare CSM check-in agenda</button>
        {agenda && (
          <div className="platform-detail">
            {agenda.map((line) => <p key={line}>{line}</p>)}
          </div>
        )}
      </section>
      <section className="platform-block">
        <h2>Day 1–30 onboarding</h2>
        {steps.map((s: any, i: number) => (
          <div key={s.title} className="platform-row">
            <div>
              <strong>{s.title}</strong>
              <p className="page-sub">Day {s.day}</p>
            </div>
            <label className="toggle-row">
              <input type="checkbox" checked={s.status === "complete"} onChange={(e) => toggle(i, e.target.checked)} />
              {s.status}
            </label>
          </div>
        ))}
      </section>
      <section className="platform-block">
        <h2>Workspace profile</h2>
        <div className="connect-import">
          <input placeholder="Legal name" value={profile.legal_name || ""} onChange={(e) => setProfile({ ...profile, legal_name: e.target.value })} />
          <input placeholder="Website" value={profile.website || ""} onChange={(e) => setProfile({ ...profile, website: e.target.value })} />
          <input placeholder="Industry" value={profile.industry || ""} onChange={(e) => setProfile({ ...profile, industry: e.target.value })} />
          <input placeholder="Annual revenue" value={profile.annual_revenue || ""} onChange={(e) => setProfile({ ...profile, annual_revenue: e.target.value })} />
          <input placeholder="Employees" value={profile.employees || ""} onChange={(e) => setProfile({ ...profile, employees: e.target.value })} />
          <textarea placeholder="Goals" value={profile.goals || ""} onChange={(e) => setProfile({ ...profile, goals: e.target.value })} />
          <textarea placeholder="Constraints" value={profile.constraints || ""} onChange={(e) => setProfile({ ...profile, constraints: e.target.value })} />
          <button className="primary small" onClick={saveProfile}>Save profile</button>
        </div>
      </section>
      <section className="platform-block">
        <h2>$1M+ verified awards and loyalty</h2>
        <p className="page-sub">Revenue awards stay locked until collections are verified. Attribution stays conservative. Loyalty is time-based and cannot be purchased.</p>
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
