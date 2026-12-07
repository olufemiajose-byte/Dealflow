// The primary signed-in workspace: the COO agent backed by live pipeline data
// and confirmed, logged in-app actions. Dashboard and workflow views remain one click away.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";
import Chat from "../components/Chat";
import { OPERATOR_STARTERS } from "../components/chatHelpers";

interface DashboardSnapshot {
  metrics?: {
    pipeline_value?: number;
    weighted_pipeline_value?: number;
    new_opportunities_7d?: number;
  };
  defects?: Array<{ id: string; title: string; stage?: string; value?: number }>;
  tasks_due?: Array<{ id: string; title: string; deal_title?: string }>;
  recent_activity?: Array<{ type: string; summary: string; deal_title?: string; created_at: string }>;
}

export function AgentWorkspaceView({
  orgName,
  roleLabel,
  dash,
  onRefresh,
}: {
  orgName?: string;
  roleLabel?: string;
  dash: DashboardSnapshot | null;
  onRefresh: () => void;
}) {
  const m = dash?.metrics || {};
  const defects = dash?.defects || [];
  const tasksDue = dash?.tasks_due || [];
  const activity = (dash?.recent_activity || []).slice(0, 6);

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>COO Workspace</h1>
          <div className="page-sub">
            {orgName ? `${orgName} · ` : ""}
            {roleLabel || "Operator workspace"} · Grounded in live pipeline records with confirmed, logged writes
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <Link to="/dashboard" className="btn-link">
            Dashboard & briefing
          </Link>
          <Link to="/pipeline" className="btn-link">
            Pipeline
          </Link>
        </div>
      </div>

      <div className="grid grid-4" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="stat-label">Active pipeline</div>
          <div className="stat-value em">${Number(m.pipeline_value || 0).toLocaleString()}</div>
        </div>
        <div className="card">
          <div className="stat-label">Stalled decisions</div>
          <div className="stat-value" style={{ color: defects.length > 0 ? "var(--amber)" : undefined }}>
            {defects.length}
          </div>
        </div>
        <div className="card">
          <div className="stat-label">Tasks due</div>
          <div className="stat-value">{tasksDue.length}</div>
        </div>
        <div className="card">
          <div className="stat-label">New this week</div>
          <div className="stat-value">{m.new_opportunities_7d ?? 0}</div>
        </div>
      </div>

      <div className="agent-workspace-grid">
        <Chat variant="workspace" starters={OPERATOR_STARTERS} onActionExecuted={onRefresh} />

        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <h3>Stalled deals</h3>
              <Link to="/pipeline" style={{ fontSize: 12.5 }}>
                Open pipeline
              </Link>
            </div>
            {defects.length === 0 ? (
              <div style={{ color: "var(--text-faint)", fontSize: 13 }}>
                No active deals are missing a current next action.
              </div>
            ) : (
              defects.slice(0, 5).map((d) => (
                <div
                  key={d.id}
                  style={{
                    padding: "7px 0",
                    borderBottom: "1px solid var(--border)",
                    fontSize: 13,
                    display: "flex",
                    justifyContent: "space-between",
                    gap: 8,
                  }}
                >
                  <Link to={`/deals/${d.id}`} style={{ fontWeight: 600 }}>
                    {d.title}
                  </Link>
                  <span style={{ color: "var(--red)", fontSize: 12, whiteSpace: "nowrap" }}>
                    Needs next action
                  </span>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <h3>Recent logged actions</h3>
              <Link to="/dashboard" style={{ fontSize: 12.5 }}>
                Full briefing
              </Link>
            </div>
            {activity.length === 0 ? (
              <div style={{ color: "var(--text-faint)", fontSize: 13 }}>
                Confirmed COO actions and deal updates appear here once logged.
              </div>
            ) : (
              activity.map((a, i) => (
                <div
                  key={i}
                  style={{
                    padding: "7px 0",
                    borderBottom: "1px solid var(--border)",
                    fontSize: 12.5,
                    color: "var(--text-dim)",
                  }}
                >
                  <span className="pill dim" style={{ marginRight: 6 }}>
                    {a.type}
                  </span>
                  <span>
                    {a.summary}
                    {a.deal_title ? ` · ${a.deal_title}` : ""}
                  </span>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Workflows</h3>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              <Link to="/dashboard" className="pill dim">
                Dashboard
              </Link>
              <Link to="/pipeline" className="pill dim">
                Pipeline
              </Link>
              <Link to="/contacts" className="pill dim">
                Contacts
              </Link>
              <Link to="/documents" className="pill dim">
                Documents
              </Link>
              <Link to="/map" className="pill dim">
                Map (optional)
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function AgentWorkspace() {
  const { flags, org } = useSession();
  const [dash, setDash] = useState<DashboardSnapshot | null>(null);

  const load = () => {
    api.get("/api/kpis/dashboard").then(setDash).catch(() => {});
  };

  useEffect(load, []);

  return (
    <AgentWorkspaceView
      orgName={org?.name}
      roleLabel={flags.label}
      dash={dash}
      onRefresh={load}
    />
  );
}
