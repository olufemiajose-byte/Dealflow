import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Work() {
  const { toast } = useSession();
  const [data, setData] = useState<any>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [detail, setDetail] = useState<any>(null);
  const [impact, setImpact] = useState<Record<string, string>>({});
  const [brief, setBrief] = useState<any>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});

  const load = () => api.get("/api/work").then((next) => {
    setData(next);
    const settings = next?.proactivity?.settings || {};
    setDraft({
      owner_phone: settings.owner_phone || "",
      owner_whatsapp: settings.owner_whatsapp || "",
      owner_imessage: settings.owner_imessage || "",
      owner_email: settings.owner_email || "",
      slack_channel: settings.slack_channel || "",
      funnel_url: settings.funnel_url || "",
    });
  }).catch((e) => toast(e.message));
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
      const res = await api.post(`/api/work/routines/${key}/run`);
      toast(res.outcome || "Routine ran against current workspace data.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function evaluateTriggers() {
    try {
      const res = await api.post("/api/proactivity/evaluate");
      toast(res.outcome || "Triggers evaluated.");
      if (res.escalation) setBrief(res.escalation);
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function previewBrief() {
    try {
      const res = await api.post("/api/proactivity/brief");
      setBrief(res);
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function decideEscalation(id: string, decision: "approve" | "defer" | "dismiss") {
    try {
      await api.post(`/api/proactivity/escalations/${id}/decide`, { decision });
      toast(decision === "approve" ? "Approved. Implementation task created and verification scheduled." : decision === "defer" ? "Deferred to CSM." : "Dismissed and snoozed.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function patchSettings(patch: any, reload = true) {
    await api.patch("/api/proactivity/settings", patch);
    if (reload) load();
  }

  async function patchTrigger(key: string, enabled: boolean) {
    await api.patch(`/api/proactivity/triggers/${key}`, { enabled });
    load();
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

      <section className="platform-block proactivity-block">
        <h2>Proactivity</h2>
        <p className="page-sub">Monitor, investigate, test alternatives, quantify, prepare, approve, verify, measure, learn. Heartbeat stays quiet unless a material threshold is crossed.</p>
        <div className="proactive-loop">
          {(data.proactivity?.loop || []).map((step: string) => <span key={step}>{step}</span>)}
        </div>

        <h3>Scheduled Heartbeat & Routines</h3>
        {(data.routines || []).map((r: any) => (
          <div key={r.routine_key} className="platform-row">
            <div>
              <strong>{r.title}</strong>
              <p className="page-sub">{r.schedule} · {r.timezone}</p>
              <p className="page-sub">Last run: {r.last_run_at ? new Date(r.last_run_at).toLocaleString() : "never"}</p>
              <p>{r.last_result?.outcome || (r.last_result?.finding ? "Surfaced 1 finding" : "No scan yet")}</p>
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

        <h3>Real Event Triggers</h3>
        <p className="page-sub">Collections drop &gt; 15% while ad spend stays flat. Qualified applications drop &gt; 20% after site/funnel release. High-value pipeline opportunities stalled &gt; 48h. Connected system sync failure or token expiry.</p>
        {(data.proactivity?.triggers || []).map((t: any) => (
          <div key={t.trigger_key} className="platform-row">
            <div>
              <strong>{t.title}</strong>
              <p className="page-sub">{t.last_result?.detail || "Not evaluated yet."}</p>
            </div>
            <label className="toggle-row">
              <input type="checkbox" checked={Boolean(t.enabled)} onChange={(e) => patchTrigger(t.trigger_key, e.target.checked)} />
              {t.enabled ? "Enabled" : "Disabled"}
            </label>
          </div>
        ))}
        <button className="primary small" onClick={evaluateTriggers}>Evaluate triggers now</button>

        <h3>Escalation Routing, Consent & Quiet Hours</h3>
        <div className="connect-import">
          <label>SMS / Slack materiality
            <input
              type="number"
              value={data.proactivity?.settings?.materiality_sms ?? 10000}
              onChange={(e) => patchSettings({ materiality_sms: Number(e.target.value) })}
            />
          </label>
          <label>Voice materiality
            <input
              type="number"
              value={data.proactivity?.settings?.materiality_voice ?? 25000}
              onChange={(e) => patchSettings({ materiality_voice: Number(e.target.value) })}
            />
          </label>
          <label className="toggle-row">
            Quiet hours
            <input type="number" min={0} max={23} value={data.proactivity?.settings?.quiet_hours_start ?? 20} onChange={(e) => patchSettings({ quiet_hours_start: Number(e.target.value) })} />
            to
            <input type="number" min={0} max={23} value={data.proactivity?.settings?.quiet_hours_end ?? 7} onChange={(e) => patchSettings({ quiet_hours_end: Number(e.target.value) })} />
          </label>
          {["in_app", "email", "sms", "whatsapp", "imessage", "slack", "voice"].map((channel) => (
            <label key={channel} className="toggle-row">
              <input
                type="checkbox"
                checked={Boolean(data.proactivity?.settings?.consent?.[channel])}
                onChange={(e) => patchSettings({ consent: { ...(data.proactivity?.settings?.consent || {}), [channel]: e.target.checked } })}
              />
              {channel === "sms" ? "SMS" : channel === "whatsapp" ? "WhatsApp" : channel === "imessage" ? "iMessage" : channel === "voice" ? "Proactive Voice Call" : channel === "in_app" ? "In-app" : channel === "slack" ? "Slack" : "Email"}
              <span className="page-sub"> · {data.proactivity?.channel_status?.[channel]?.status || "available"}</span>
            </label>
          ))}
          <label>Owner phone
            <input value={draft.owner_phone || ""} onChange={(e) => setDraft((prev) => ({ ...prev, owner_phone: e.target.value }))} onBlur={(e) => patchSettings({ owner_phone: e.target.value }, false)} />
          </label>
          <label>Owner WhatsApp
            <input value={draft.owner_whatsapp || ""} onChange={(e) => setDraft((prev) => ({ ...prev, owner_whatsapp: e.target.value }))} onBlur={(e) => patchSettings({ owner_whatsapp: e.target.value }, false)} />
          </label>
          <label>Owner iMessage
            <input value={draft.owner_imessage || ""} onChange={(e) => setDraft((prev) => ({ ...prev, owner_imessage: e.target.value }))} onBlur={(e) => patchSettings({ owner_imessage: e.target.value }, false)} />
          </label>
          <label>Owner email
            <input value={draft.owner_email || ""} onChange={(e) => setDraft((prev) => ({ ...prev, owner_email: e.target.value }))} onBlur={(e) => patchSettings({ owner_email: e.target.value }, false)} />
          </label>
          <label>Slack channel
            <input value={draft.slack_channel || ""} onChange={(e) => setDraft((prev) => ({ ...prev, slack_channel: e.target.value }))} onBlur={(e) => patchSettings({ slack_channel: e.target.value }, false)} />
          </label>
          <label>Public funnel URL
            <input value={draft.funnel_url || ""} onChange={(e) => setDraft((prev) => ({ ...prev, funnel_url: e.target.value }))} onBlur={(e) => patchSettings({ funnel_url: e.target.value }, false)} />
          </label>
          <p className="page-sub">WhatsApp, SMS, iMessage, Slack, email, and voice stay not_configured until the host keys and owner addresses are set. Reply YES, APPROVE, SNOOZE, or DEFER from the owner number.</p>
        </div>

        <h3>Proactive Voice & Outbound Escalation Brief</h3>
        <button className="small" onClick={previewBrief}>Preview proactive call / escalate</button>
        {(brief || (data.proactivity?.escalations || [])[0]) && (() => {
          const esc = brief || data.proactivity.escalations[0];
          const b = esc.brief || {};
          return (
            <div className="platform-detail proactive-brief">
              <p><strong>Opening.</strong> {b.opening}</p>
              <p><strong>Discovered.</strong> {b.discovered || esc.finding}</p>
              <p><strong>Why it matters.</strong> {b.why_it_matters}</p>
              <p><strong>Preliminary work.</strong> {b.preliminary_work}</p>
              <p><strong>Verified data.</strong> {(b.verified_data || []).join(" ")}</p>
              <p><strong>Labeled estimates.</strong> {(b.labeled_estimates || []).join(" ")}</p>
              <p><strong>Approval request.</strong> {b.approval_request?.action} · {b.approval_request?.scope}</p>
              <p className="page-sub">{b.approval_request?.consequences} {b.approval_request?.risks}</p>
              <p className="page-sub">{esc.routing?.note}</p>
              {esc.id && esc.status === "open" && (
                <div className="platform-actions">
                  <button className="primary small" onClick={() => decideEscalation(esc.id, "approve")}>Approve & execute</button>
                  <button className="small" onClick={() => decideEscalation(esc.id, "defer")}>Defer to CSM</button>
                  <button className="small" onClick={() => decideEscalation(esc.id, "dismiss")}>Dismiss / snooze</button>
                </div>
              )}
            </div>
          );
        })()}
      </section>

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
            <span className="pill dim">{inv.data_mode === "sample" ? "Sample workspace" : inv.data_mode === "csv" || inv.data_mode === "imported" ? "CSV snapshot" : inv.data_mode === "live" ? "Live records" : "No live records"}</span>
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

    </div>
  );
}
