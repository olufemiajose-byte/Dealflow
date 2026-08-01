// Pillar five: Manage. Capital recycling for capital roles, relationship
// health for client roles, weekly reports for everyone.
import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Manage() {
  const { flags, toast } = useSession();
  const [dash, setDash] = useState<any>(null);
  const [reports, setReports] = useState<any[]>([]);
  const [won, setWon] = useState<any[]>([]);

  const load = () => {
    api.get("/api/kpis/dashboard").then(setDash).catch(() => {});
    api.get("/api/org/reports").then(setReports).catch(() => {});
    api.get("/api/deals?status=won").then(setWon).catch(() => {});
  };
  useEffect(load, []);

  async function runReport() {
    try {
      await api.post("/api/admin/run-weekly-report/me");
      load();
      toast("Weekly report generated.");
    } catch (e: any) {
      toast(e.message);
    }
  }

  const m = dash?.metrics || {};
  const capital = dash?.capital || { deployed: 0, returned: 0 };
  const capitalRole = !!flags.capital_tracking;

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>{(flags.pillars as any)?.manage?.label || "Manage"}</h1>
          <div className="page-sub">{(flags.pillars as any)?.manage?.description || "Operate what is held."}</div>
        </div>
        <button onClick={runReport}>Generate weekly report</button>
      </div>

      {capitalRole && (
        <div className="grid grid-4" style={{ marginBottom: 18 }}>
          <div className="card">
            <div className="stat-label">Cash deployed</div>
            <div className="stat-value">${Number(capital.deployed).toLocaleString()}</div>
          </div>
          <div className="card">
            <div className="stat-label">Cash returned</div>
            <div className="stat-value em">${Number(capital.returned).toLocaleString()}</div>
          </div>
          <div className="card">
            <div className="stat-label">Avg cycle (90d)</div>
            <div className="stat-value">{m.avg_cycle_days_90d ? `${m.avg_cycle_days_90d}d` : "n/a"}</div>
          </div>
          <div className="card">
            <div className="stat-label">Recycling rule</div>
            <div style={{ fontSize: 13, color: "var(--text-dim)", marginTop: 6 }}>
              Proceeds from one deal fund the next. Idle capital surfaces in your briefing.
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-2">
        <div className="card">
          <h3 style={{ marginBottom: 12 }}>Closed deals P&L</h3>
          {won.map((d) => (
            <div key={d.id} style={{ display: "flex", justifyContent: "space-between", padding: "7px 0", borderBottom: "1px solid var(--border)", fontSize: 13.5 }}>
              <span>{d.title}</span>
              <span style={{ color: "var(--emerald-strong)", fontWeight: 600 }}>
                {d.value ? `$${Number(d.value).toLocaleString()}` : "n/a"}
              </span>
            </div>
          ))}
          {won.length === 0 && <div className="empty">Nothing closed yet. The line is young.</div>}
        </div>

        <div className="card">
          <h3 style={{ marginBottom: 12 }}>Weekly reports</h3>
          {reports.map((r) => (
            <details key={r.id} style={{ borderBottom: "1px solid var(--border)", padding: "8px 0" }}>
              <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: 13.5 }}>
                Week of {r.body?.week_of || r.report_date}
              </summary>
              <div style={{ fontSize: 13, color: "var(--text-dim)", paddingTop: 8 }}>
                <div>New opportunities: {r.body?.new_opportunities_7d}</div>
                <div>Stage moves: {r.body?.stage_moves_7d}</div>
                <div>Closed won: {r.body?.closed_won_7d?.n || 0} (${Number(r.body?.closed_won_7d?.value || 0).toLocaleString()})</div>
                <div>Avg cycle (90d): {r.body?.avg_cycle_days_90d ?? "n/a"} days</div>
                <div style={{ marginTop: 6 }}>
                  Channels (28d): {(r.body?.channels_28d || []).map((c: any) => `${c.channel} ${c.n}`).join(", ") || "none"}
                </div>
              </div>
            </details>
          ))}
          {reports.length === 0 && <div className="empty">No reports yet. Generate one, or the Monday job will.</div>}
        </div>
      </div>
    </div>
  );
}
