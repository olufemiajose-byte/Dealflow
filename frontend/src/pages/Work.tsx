import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Work() {
  const { toast } = useSession();
  const [data, setData] = useState<any>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [detail, setDetail] = useState<any>(null);
  const [impact, setImpact] = useState<Record<string, string>>({});

  const load = () => api.get("/api/work").then(setData).catch((e) => toast(e.message));
  useEffect(() => { load(); }, []);

  async function openInvestigation(id: string) {
    setOpenId(id);
    setDetail(await api.get(`/api/intelligence/investigations/${id}`));
  }

  async function decide(id: string, decision: "approved" | "rejected") {
    try {
      await api.post(`/api/work/approvals/${id}`, { decision });
      toast(decision === "approved" ? "Approved and executed. Verification is scheduled." : "Rejected. Nothing was written.");
      load();
      if (openId) openInvestigation(openId);
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function investigate() {
    await api.post("/api/intelligence/investigate", { prompt: "Find the binding constraint" });
    load();
  }

  async function verify(id: string) {
    try {
      await api.post(`/api/work/executions/${id}/verify`, { measured_impact: Number(impact[id] || 0) || null });
      toast("Outcome marked verified.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function patchRoutine(key: string, patch: any) {
    await api.patch(`/api/work/routines/${key}`, patch);
    load();
  }

  async function runRoutine(key: string) {
    try {
      await api.post(`/api/work/routines/${key}/run`);
      toast("Routine ran against current workspace data.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  if (!data) return <div className="empty">Loading work.</div>;

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Work</h1>
          <div className="page-sub">Investigations, approvals, verified outcomes, and autonomous routines.</div>
        </div>
        <button className="primary" onClick={investigate}>Run investigation</button>
      </div>

      <section className="platform-block">
        <h2>Pending approvals</h2>
        {(data.approvals || []).filter((a: any) => a.status === "pending").length === 0 && (
          <div className="empty">No pending approvals.</div>
        )}
        {(data.approvals || []).filter((a: any) => a.status === "pending").map((a: any) => (
          <div key={a.id} className="platform-row">
            <div>
              <strong>{a.action_type.replace(/_/g, " ")}</strong>
              <p>{a.scope}</p>
              <p className="page-sub">{a.consequences}</p>
            </div>
            <div className="platform-actions">
              <button className="primary small" onClick={() => decide(a.id, "approved")}>Approve</button>
              <button className="small" onClick={() => decide(a.id, "rejected")}>Reject</button>
            </div>
          </div>
        ))}
      </section>

      <section className="platform-block">
        <h2>Investigations</h2>
        {(data.investigations || []).map((inv: any) => (
          <button key={inv.id} className="platform-row platform-row-btn" onClick={() => openInvestigation(inv.id)}>
            <div>
              <strong>{inv.title}</strong>
              <p>{inv.finding}</p>
              <p className="page-sub">{inv.created_at ? new Date(inv.created_at).toLocaleString() : ""}</p>
            </div>
            <span className="pill dim">{inv.data_mode === "sample" ? "Sample workspace" : inv.data_mode === "imported" ? "Imported snapshot" : "Live records"}</span>
          </button>
        ))}
        {detail && openId && (
          <div className="platform-detail">
            <h3>Competing hypotheses</h3>
            {(detail.hypotheses || []).map((h: any) => (
              <p key={h.id}><span className="pill dim">{h.status}</span> {h.statement}</p>
            ))}
            <p className="page-sub">
              Estimated impact: ${Number(detail.impact_low || 0).toLocaleString()}–${Number(detail.impact_high || 0).toLocaleString()}.
              This is recorded exposure, not collected cash.
            </p>
          </div>
        )}
      </section>

      <section className="platform-block">
        <h2>Execution history</h2>
        {(data.executions || []).length === 0 && <div className="empty">No executions yet.</div>}
        {(data.executions || []).map((ex: any) => (
          <div key={ex.id} className="platform-row">
            <div>
              <strong>{ex.status}</strong>
              <p>{ex.verification_notes || "Verification pending."}</p>
              <p className="page-sub">{ex.created_at ? new Date(ex.created_at).toLocaleString() : ""}</p>
              {!ex.verified && (
                <input
                  value={impact[ex.id] || ""}
                  onChange={(e) => setImpact({ ...impact, [ex.id]: e.target.value })}
                  placeholder="Measured dollar impact"
                />
              )}
            </div>
            <div className="platform-actions">
              <span className={`pill ${ex.verified ? "" : "amber"}`}>{ex.verified ? "Verified" : "Unverified"}</span>
              {!ex.verified && <button className="small" onClick={() => verify(ex.id)}>Mark verified</button>}
            </div>
          </div>
        ))}
      </section>

      <section className="platform-block">
        <h2>Audit log</h2>
        {(data.audit || []).slice(0, 12).map((ev: any) => (
          <div key={ev.id} className="platform-row">
            <div>
              <strong>{ev.event_type}</strong>
              <p className="page-sub">{ev.created_at ? new Date(ev.created_at).toLocaleString() : ""} · actor {ev.actor_id || "system"}</p>
            </div>
          </div>
        ))}
      </section>

      <section className="platform-block">
        <h2>Autonomous Routines</h2>
        <p className="page-sub">Heartbeat runs twice daily at 9:00 AM and 3:00 PM workspace local time. Quiet hours suppress routine delivery. Escalation stays honest when SMS, WhatsApp, Slack, email, or voice are not connected.</p>
        {(data.routines || []).map((r: any) => (
          <div key={r.routine_key} className="platform-row">
            <div>
              <strong>{r.title}</strong>
              <p className="page-sub">{r.schedule} · {r.timezone}</p>
              <label className="toggle-row">
                Quiet hours
                <input type="number" min={0} max={23} value={r.quiet_hours_start} onChange={(e) => patchRoutine(r.routine_key, { quiet_hours_start: Number(e.target.value) })} />
                to
                <input type="number" min={0} max={23} value={r.quiet_hours_end} onChange={(e) => patchRoutine(r.routine_key, { quiet_hours_end: Number(e.target.value) })} />
              </label>
              <p className="page-sub">
                In-app for routine findings. Material opportunities prefer SMS, WhatsApp, Slack, or email.
                High-stakes decisions prefer voice.
              </p>
              <p className="page-sub">
                SMS {r.channel_status?.sms?.status} · Slack {r.channel_status?.slack?.status} · Email {r.channel_status?.email?.status} · Voice {r.channel_status?.voice?.status}
              </p>
            </div>
            <div className="platform-actions">
              <label className="toggle-row">
                <input type="checkbox" checked={Boolean(r.enabled)} onChange={(e) => patchRoutine(r.routine_key, { enabled: e.target.checked })} />
                {r.enabled ? "Enabled" : "Disabled"}
              </label>
              <button className="primary small" onClick={() => runRoutine(r.routine_key)}>Run now</button>
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}
