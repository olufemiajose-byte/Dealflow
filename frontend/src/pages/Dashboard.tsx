// The morning screen. The briefing opens it, the widgets carry the numbers.
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

const KIND_COLORS: Record<string, string> = {
  stalled: "var(--amber)",
  defect: "var(--red)",
  tasks: "var(--blue)",
  relationship: "var(--amber)",
  watch: "var(--amber)",
  momentum: "var(--emerald-strong)",
  drop: "var(--red)",
  match: "var(--emerald-strong)",
  capital: "var(--emerald-strong)",
  recommendation: "var(--emerald-strong)",
};

export default function Dashboard() {
  const { flags, toast } = useSession();
  const nav = useNavigate();
  const [briefing, setBriefing] = useState<any>(null);
  const [dash, setDash] = useState<any>(null);

  const load = () => {
    api.get("/api/briefings/today").then(setBriefing).catch(() => {});
    api.get("/api/kpis/dashboard").then(setDash).catch(() => {});
  };
  useEffect(load, []);

  async function accept(item: any) {
    if (!item.action) return;
    if (item.action.type === "view_deal") {
      nav(`/deals/${item.action.payload.deal_id}`);
      return;
    }
    try {
      await api.post("/api/briefings/action", { item_id: item.id, action: item.action });
      toast("Done. Written and logged.");
      load();
    } catch (e: any) {
      toast(`Failed: ${e.message}`);
    }
  }

  const m = dash?.metrics || {};
  const widgets: string[] = flags.dashboard_widgets || [];
  const stageLabels = flags.stage_labels || {};

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Dashboard</h1>
          <div className="page-sub">{new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</div>
        </div>
        <button className="ghost small" onClick={() => api.post("/api/briefings/rebuild").then(setBriefing)}>
          Rebuild briefing
        </button>
      </div>

      {briefing && (
        <div className="card" style={{ marginBottom: 18, borderColor: "var(--border-strong)", background: "linear-gradient(180deg, rgba(16,185,129,0.05), transparent 55%), var(--card)" }}>
          <h2 style={{ marginBottom: 6, fontSize: 20 }}>{briefing.greeting}</h2>
          {(briefing.items || []).length === 0 && (
            <div className="empty">Clean board. Go create the next opportunity.</div>
          )}
          {(briefing.items || []).map((item: any) => (
            <div className="briefing-item" key={item.id}>
              <div className="briefing-kind" style={{ color: KIND_COLORS[item.kind] || "var(--text-dim)" }}>
                {item.kind}
              </div>
              <div className="briefing-body">
                <div className="briefing-headline">
                  {item.deal_id ? <Link to={`/deals/${item.deal_id}`} style={{ color: "inherit" }}>{item.headline}</Link> : item.headline}
                </div>
                {item.detail && <div className="briefing-detail">{item.detail}</div>}
              </div>
              {item.action && (
                <button className="small" onClick={() => accept(item)}>{item.action.label}</button>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-4" style={{ marginBottom: 18 }}>
        <div className="card">
          <div className="stat-label">Pipeline value</div>
          <div className="stat-value em">${Number(m.pipeline_value || 0).toLocaleString()}</div>
        </div>
        <div className="card">
          <div className="stat-label">Weighted value</div>
          <div className="stat-value">${Number(m.weighted_pipeline_value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}</div>
        </div>
        <div className="card">
          <div className="stat-label">New this week</div>
          <div className="stat-value">{m.new_opportunities_7d ?? 0}</div>
        </div>
        {widgets.includes("capital_recycling") ? (
          <div className="card">
            <div className="stat-label">Capital deployed</div>
            <div className="stat-value">${Number(dash?.capital?.deployed || 0).toLocaleString()}</div>
          </div>
        ) : (
          <div className="card">
            <div className="stat-label">Won this month</div>
            <div className="stat-value">${Number(m.won_value_this_month || 0).toLocaleString()}</div>
          </div>
        )}
      </div>

      <div className="grid grid-2">
        <div className="card">
          <h3 style={{ marginBottom: 12 }}>Pipeline by stage</h3>
          {Object.entries(m.per_stage || {}).length === 0 && <div className="empty">Nothing in the pipeline yet.</div>}
          {(() => {
            const entries = Object.entries(m.per_stage || {}) as [string, any][];
            const max = Math.max(1, ...entries.map(([, v]) => v.count));
            const order = flags.pipeline_stages || entries.map(([s]) => s);
            const sorted = entries.sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0]));
            return sorted.map(([stage, v]) => (
              <div className="bar-row" key={stage}>
                <span>{(stageLabels as any)[stage] || stage}</span>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${(v.count / max) * 100}%` }} /></div>
                <span className="bar-value">{v.count} · ${Number(v.value).toLocaleString()}</span>
              </div>
            ));
          })()}
        </div>
        <div className="card">
          <h3 style={{ marginBottom: 12 }}>Due today</h3>
          {(dash?.tasks_due || []).length === 0 && <div className="empty">Nothing due. Set the next actions that keep deals moving.</div>}
          {(dash?.tasks_due || []).map((t: any) => (
            <div key={t.id} style={{ display: "flex", justifyContent: "space-between", padding: "7px 0", borderBottom: "1px solid var(--border)", fontSize: 13.5 }}>
              <span>{t.title}{t.deal_title ? <span style={{ color: "var(--text-faint)" }}> · {t.deal_title}</span> : null}</span>
              <button
                className="ghost small"
                onClick={() => api.patch(`/api/tasks/${t.id}`, { done: true }).then(load)}
              >
                Done
              </button>
            </div>
          ))}
          {(dash?.defects || []).length > 0 && (
            <div style={{ marginTop: 14 }}>
              <div className="stat-label" style={{ color: "var(--red)" }}>Heartbeat defects</div>
              {(dash.defects || []).map((d: any) => (
                <div key={d.id} style={{ padding: "6px 0", fontSize: 13.5 }}>
                  <Link to={`/deals/${d.id}`}>{d.title}</Link>
                  <span style={{ color: "var(--text-faint)" }}> needs a next action</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="card" style={{ marginTop: 18 }}>
        <h3 style={{ marginBottom: 12 }}>Recent activity</h3>
        {(dash?.recent_activity || []).map((a: any, i: number) => (
          <div key={i} style={{ display: "flex", gap: 10, padding: "6px 0", fontSize: 13, color: "var(--text-dim)" }}>
            <span className="pill dim" style={{ minWidth: 86, textAlign: "center" }}>{a.type}</span>
            <span>{a.summary}{a.deal_title ? ` · ${a.deal_title}` : ""}</span>
            <span style={{ marginLeft: "auto", color: "var(--text-faint)", whiteSpace: "nowrap" }}>
              {new Date(a.created_at).toLocaleDateString()}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
