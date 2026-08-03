// Settings: role reconfiguration (flags, not data), automations, team, AI usage.
import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Settings() {
  const { profile, org, refresh, toast, config } = useSession();
  const [roles, setRoles] = useState<Record<string, any>>({});
  const [autos, setAutos] = useState<any>(null);
  const [usage, setUsage] = useState<any[]>([]);
  const [roleKey, setRoleKey] = useState("");
  const [billing, setBilling] = useState<any>(null);
  const [invite, setInvite] = useState({ email: "", full_name: "", password: "" });
  const [showInvite, setShowInvite] = useState(false);

  const load = () => {
    api.get("/api/org/roles").then(setRoles).catch(() => {});
    api.get("/api/org/automations").then(setAutos).catch(() => {});
    api.get("/api/ai/usage").then(setUsage).catch(() => {});
    api.get("/api/billing/status").then(setBilling).catch(() => {});
  };
  useEffect(() => {
    load();
    setRoleKey(profile?.role_key || "");
  }, [profile]);

  async function reconfigure() {
    try {
      await api.post("/api/org/reconfigure", { role_key: roleKey, secondary_roles: profile?.secondary_roles || [] });
      await refresh();
      toast("Reconfigured. Same data, different operating system.");
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function toggle(key: string, enabled: boolean) {
    try {
      const res = await api.post("/api/org/automations", { automation_key: key, enabled });
      setAutos((a: any) => ({ ...a, settings: res.settings }));
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function doInvite(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.post("/api/org/invite", invite);
      setShowInvite(false);
      toast("Team member added. New opportunities can round-robin to them.");
      refresh();
    } catch (e: any) {
      toast(e.message);
    }
  }

  const AUTOMATION_LABELS: Record<string, string> = {
    follow_up_drafts: "Follow-up drafts for stalled deals",
    stage_checklists: "Stage checklists create tasks",
    document_generation: "One-click document generation",
    transaction_checklists: "Transaction checklist at Contract",
    reminders: "Next-action reminders in briefing",
    email_drafting: "AI email drafting to deals",
    pipeline_suggestions: "Pipeline movement suggestions",
    team_assignment: "Round-robin owner assignment",
    weekly_report: "Weekly summary report",
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Settings</h1>
          <div className="page-sub">{org?.name} · plan: {org?.plan}</div>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <h3 style={{ marginBottom: 8 }}>Operating configuration</h3>
          <p style={{ fontSize: 13, color: "var(--text-dim)", marginBottom: 12 }}>
            One codebase, configured to you. Changing role re-flips flags with no data loss.
          </p>
          <label>Primary role</label>
          <select value={roleKey} onChange={(e) => setRoleKey(e.target.value)}>
            {Object.entries(roles).map(([k, r]: any) => (
              <option key={k} value={k}>{r.label}{r.tier === "light" ? " (Expanding)" : ""}</option>
            ))}
          </select>
          <button className="primary" style={{ marginTop: 12 }} onClick={reconfigure}>Apply configuration</button>
        </div>

        <div className="card">
          <h3 style={{ marginBottom: 8 }}>Automations</h3>
          <p style={{ fontSize: 13, color: "var(--text-dim)", marginBottom: 8 }}>
            Repetitive work runs itself. Every automated act lands in the activity log. Nothing fires silently.
          </p>
          {autos && autos.keys.map((k: string) => (
            <label key={k} style={{ display: "flex", alignItems: "center", gap: 10, padding: "7px 0", borderBottom: "1px solid var(--border)", fontSize: 13.5, color: "var(--text)", fontWeight: 500, cursor: "pointer" }}>
              <input
                type="checkbox" style={{ width: 16 }}
                checked={autos.settings[k]}
                onChange={(e) => toggle(k, e.target.checked)}
              />
              {AUTOMATION_LABELS[k] || k}
            </label>
          ))}
        </div>

        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
            <h3>Team</h3>
            {config.auth_mode === "dev" && <button className="small" onClick={() => setShowInvite(true)}>Add member</button>}
          </div>
          {(org?.members || []).map((u: any) => (
            <div key={u.id} style={{ display: "flex", justifyContent: "space-between", padding: "7px 0", borderBottom: "1px solid var(--border)", fontSize: 13.5 }}>
              <span>{u.full_name}</span>
              <span style={{ color: "var(--text-dim)" }}>{u.email}</span>
            </div>
          ))}
        </div>

        <div className="card">
          <h3 style={{ marginBottom: 8 }}>Billing</h3>
          <p style={{ fontSize: 13, color: "var(--text-dim)", marginBottom: 10 }}>
            Current plan: <b style={{ color: "var(--text)" }}>{billing?.plan || org?.plan || "founder"}</b>.
            DealFlow never touches transaction money; the subscription is the only payment here.
          </p>
          {billing?.configured ? (
            billing.plan === "founder" ? (
              <button className="primary" onClick={() => api.post("/api/billing/checkout").then((r) => { window.location.href = r.url; }).catch((e) => toast(e.message))}>
                Upgrade to Pro
              </button>
            ) : (
              <button onClick={() => api.post("/api/billing/portal").then((r) => { window.location.href = r.url; }).catch((e) => toast(e.message))}>
                Manage billing
              </button>
            )
          ) : (
            <div style={{ fontSize: 12.5, color: "var(--text-faint)" }}>
              Billing activates when the Stripe keys are configured. Until then every org runs on the founder plan.
            </div>
          )}
        </div>

        <div className="card">
          <h3 style={{ marginBottom: 8 }}>AI usage (30 days)</h3>
          {usage.length === 0 && <div className="empty">No metered AI calls yet{config.ai_mock ? ". Running in mock mode until a key is set." : "."}</div>}
          {usage.map((u: any, i: number) => (
            <div key={i} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", borderBottom: "1px solid var(--border)", fontSize: 13 }}>
              <span>{u.usage_date} · {u.model}</span>
              <span style={{ color: "var(--text-dim)" }}>{Number(u.input_tokens).toLocaleString()} in / {Number(u.output_tokens).toLocaleString()} out · {u.requests} calls</span>
            </div>
          ))}
        </div>
      </div>

      {showInvite && (
        <div className="modal-scrim" onClick={() => setShowInvite(false)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={doInvite}>
            <h2 style={{ marginBottom: 14 }}>Add team member</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div><label>Full name</label><input value={invite.full_name} onChange={(e) => setInvite({ ...invite, full_name: e.target.value })} required /></div>
              <div><label>Email</label><input type="email" value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} required /></div>
              <div><label>Temporary password</label><input value={invite.password} onChange={(e) => setInvite({ ...invite, password: e.target.value })} required minLength={8} /></div>
              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                <button type="button" className="ghost" onClick={() => setShowInvite(false)}>Cancel</button>
                <button className="primary" type="submit">Add</button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
