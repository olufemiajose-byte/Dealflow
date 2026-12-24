// The primary signed-in workspace: chat-first COO operating agent backed by
// live pipeline data, confirmed logged actions, specialized skills, and
// honest runtime connection states.
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";
import Chat, { ExternalPrompt } from "../components/Chat";
import { ChatMode, OPERATOR_STARTERS } from "../components/chatHelpers";
import {
  BillingStatus,
  buildToolConnections,
  RuntimeConfig,
  WORKSPACE_SKILLS,
  WorkspaceSkill,
} from "../components/workspaceCatalog";

export interface DashboardSnapshot {
  metrics?: {
    pipeline_value?: number;
    weighted_pipeline_value?: number;
    new_opportunities_7d?: number;
  };
  defects?: Array<{ id: string; title: string; stage?: string; value?: number }>;
  tasks_due?: Array<{ id: string; title: string; deal_id?: string; deal_title?: string }>;
  recent_activity?: Array<{ type: string; summary: string; deal_title?: string; created_at: string }>;
}

type RailTab = "ops" | "skills" | "tools";

function formatCompactMoney(value: number): string {
  if (value >= 1_000_000) return `$${(value / 1_000_000).toFixed(2).replace(/\.00$/, "")}M`;
  if (value >= 1_000) return `$${Math.round(value / 1_000).toLocaleString()}K`;
  return `$${value.toLocaleString()}`;
}

export function AgentWorkspaceView({
  orgName,
  roleLabel,
  dash,
  config,
  billing,
  finding,
  dataMode,
  onRefresh,
}: {
  orgName?: string;
  roleLabel?: string;
  dash: DashboardSnapshot | null;
  config?: RuntimeConfig | null;
  billing?: BillingStatus | null;
  finding?: any;
  dataMode?: string;
  onRefresh: () => void;
}) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<RailTab>("ops");
  const [railOpen, setRailOpen] = useState(true);
  const [mobileRailOpen, setMobileRailOpen] = useState(false);
  const [externalPrompt, setExternalPrompt] = useState<ExternalPrompt | null>(null);

  const m = dash?.metrics || {};
  const defects = dash?.defects || [];
  const tasksDue = dash?.tasks_due || [];
  const activity = (dash?.recent_activity || []).slice(0, 6);
  const pipelineVal = Number(m.pipeline_value || 0);

  const activeSkills = WORKSPACE_SKILLS.filter((s) => s.availability === "active");
  const unavailableSkills = WORKSPACE_SKILLS.filter((s) => s.availability === "unavailable");
  const connections = buildToolConnections(config, billing);
  const connectedCount = connections.filter((c) => c.tone === "connected").length;

  function launchPrompt(text: string, mode: ChatMode = "coo") {
    setExternalPrompt({ id: Date.now(), text, mode });
    setMobileRailOpen(false);
  }

  function handleSkillClick(skill: WorkspaceSkill) {
    if (skill.availability !== "active") return;
    if (skill.prompt) {
      launchPrompt(skill.prompt, skill.chatMode || "coo");
      return;
    }
    if (skill.route) {
      navigate(skill.route);
    }
  }

  return (
    <div className="ws-shell">
      {finding?.finding && (
        <div className="ws-finding">
          <div>
            <span className="pill">{dataMode === "sample" ? "Sample workspace" : "Investigated finding"}</span>
            <strong>{finding.finding}</strong>
          </div>
          <Link to="/work" className="ws-section-link">Open evidence</Link>
        </div>
      )}

      <header className="ws-topbar">
        <div className="ws-topbar-left">
          <h1 className="ws-title">COO Workspace</h1>
          <span className="ws-sub">
            {orgName ? `${orgName} · ` : ""}
            {roleLabel || "Operator workspace"}
          </span>
        </div>

        <div className="ws-topbar-right">
          <div className="ws-pulse-group" aria-label="Live pipeline summary">
            <Link to="/pipeline" className="ws-pulse-chip">
              <span className="ws-pulse-label">Pipeline</span>
              <span className="ws-pulse-val em">{formatCompactMoney(pipelineVal)}</span>
            </Link>
            <button
              type="button"
              className={`ws-pulse-chip${defects.length > 0 ? " warn" : ""}`}
              onClick={() => {
                setActiveTab("ops");
                setRailOpen(true);
                setMobileRailOpen(true);
              }}
            >
              <span className="ws-pulse-label">Stalled</span>
              <span className="ws-pulse-val">{defects.length}</span>
            </button>
            <button
              type="button"
              className="ws-pulse-chip"
              onClick={() => {
                setActiveTab("ops");
                setRailOpen(true);
                setMobileRailOpen(true);
              }}
            >
              <span className="ws-pulse-label">Due</span>
              <span className="ws-pulse-val">{tasksDue.length}</span>
            </button>
          </div>

          <Link to="/dashboard" className="btn-link ws-top-link">
            Dashboard
          </Link>

          <button
            type="button"
            className="ghost small ws-rail-toggle-desktop"
            onClick={() => setRailOpen((v) => !v)}
            aria-expanded={railOpen}
          >
            {railOpen ? "Hide panel" : "Context & Skills"}
          </button>

          <button
            type="button"
            className="small ws-rail-toggle-mobile"
            onClick={() => setMobileRailOpen((v) => !v)}
            aria-expanded={mobileRailOpen}
          >
            Context & Skills
          </button>
        </div>
      </header>

      <div className={`ws-body${railOpen ? "" : " rail-collapsed"}`}>
        <section className="ws-primary" aria-label="COO conversation">
          <Chat
            variant="workspace"
            starters={OPERATOR_STARTERS}
            onActionExecuted={onRefresh}
            orgName={orgName}
            roleLabel={roleLabel}
            externalPrompt={externalPrompt}
            onExternalPromptHandled={() => setExternalPrompt(null)}
          />
        </section>

        {mobileRailOpen && (
          <div
            className="ws-rail-backdrop"
            onClick={() => setMobileRailOpen(false)}
            aria-hidden="true"
          />
        )}

        <aside
          className={`ws-rail${mobileRailOpen ? " mobile-open" : ""}`}
          aria-label="Workspace context, skills, and connected tools"
        >
          <div className="ws-rail-head">
            <div className="ws-rail-tabs" role="tablist" aria-label="Inspector panels">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "ops"}
                className={activeTab === "ops" ? "on" : ""}
                onClick={() => setActiveTab("ops")}
              >
                Live Ops
                {defects.length > 0 && <span className="ws-tab-count warn">{defects.length}</span>}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "skills"}
                className={activeTab === "skills" ? "on" : ""}
                onClick={() => setActiveTab("skills")}
              >
                Skills
                <span className="ws-tab-count">{activeSkills.length}</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "tools"}
                className={activeTab === "tools" ? "on" : ""}
                onClick={() => setActiveTab("tools")}
              >
                Tools
                <span className="ws-tab-count">{connectedCount}/{connections.length}</span>
              </button>
            </div>
            <button
              type="button"
              className="ghost small ws-rail-close-mobile"
              onClick={() => setMobileRailOpen(false)}
            >
              Done
            </button>
          </div>

          <div className="ws-rail-scroll">
            {activeTab === "ops" && (
              <div className="ws-rail-stack">
                <div className="ws-kpi-mini-grid">
                  <div className="ws-kpi-mini">
                    <div className="stat-label">Active pipeline</div>
                    <div className="ws-kpi-mini-val em">${pipelineVal.toLocaleString()}</div>
                  </div>
                  <div className="ws-kpi-mini">
                    <div className="stat-label">Stalled decisions</div>
                    <div
                      className="ws-kpi-mini-val"
                      style={{ color: defects.length > 0 ? "var(--amber)" : undefined }}
                    >
                      {defects.length}
                    </div>
                  </div>
                  <div className="ws-kpi-mini">
                    <div className="stat-label">Tasks due</div>
                    <div className="ws-kpi-mini-val">{tasksDue.length}</div>
                  </div>
                  <div className="ws-kpi-mini">
                    <div className="stat-label">New (7d)</div>
                    <div className="ws-kpi-mini-val">{m.new_opportunities_7d ?? 0}</div>
                  </div>
                </div>

                <div className="ws-panel-section">
                  <div className="ws-section-head">
                    <h3>Stalled deals</h3>
                    <Link to="/pipeline" className="ws-section-link">
                      Open pipeline
                    </Link>
                  </div>
                  {defects.length === 0 ? (
                    <div className="ws-empty-note">
                      No active deals are missing a current next action.
                    </div>
                  ) : (
                    <div className="ws-list">
                      {defects.slice(0, 5).map((d) => (
                        <div key={d.id} className="ws-deal-row">
                          <div className="ws-deal-info">
                            <Link to={`/deals/${d.id}`} className="ws-deal-title">
                              {d.title}
                            </Link>
                            <span className="ws-deal-flag">Needs next action</span>
                          </div>
                          <button
                            type="button"
                            className="ghost small ws-ask-btn"
                            onClick={() =>
                              launchPrompt(
                                `Review ${d.title} and propose one concrete next step with a dated next action.`,
                                "coo",
                              )
                            }
                          >
                            Ask COO
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {tasksDue.length > 0 && (
                  <div className="ws-panel-section">
                    <div className="ws-section-head">
                      <h3>Tasks due</h3>
                      <Link to="/dashboard" className="ws-section-link">
                        Briefing
                      </Link>
                    </div>
                    <div className="ws-list">
                      {tasksDue.slice(0, 4).map((t) => (
                        <div key={t.id} className="ws-task-row">
                          <div className="ws-task-title">{t.title}</div>
                          {t.deal_title && (
                            <div className="ws-task-sub">{t.deal_title}</div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="ws-panel-section">
                  <div className="ws-section-head">
                    <h3>Recent logged actions</h3>
                    <Link to="/dashboard" className="ws-section-link">
                      Full briefing
                    </Link>
                  </div>
                  {activity.length === 0 ? (
                    <div className="ws-empty-note">
                      Confirmed COO actions and deal updates appear here once logged.
                    </div>
                  ) : (
                    <div className="ws-list">
                      {activity.map((a, i) => (
                        <div key={i} className="ws-activity-row">
                          <span className="pill dim">{a.type}</span>
                          <span className="ws-activity-text">
                            {a.summary}
                            {a.deal_title ? ` · ${a.deal_title}` : ""}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="ws-panel-section">
                  <div className="ws-section-head">
                    <h3>Quick skills & tools</h3>
                    <button
                      type="button"
                      className="ws-section-btn"
                      onClick={() => setActiveTab("skills")}
                    >
                      All skills
                    </button>
                  </div>
                  <div className="ws-chip-links">
                    <button
                      type="button"
                      className="pill"
                      onClick={() => setActiveTab("skills")}
                    >
                      {activeSkills.length} active skills
                    </button>
                    <button
                      type="button"
                      className="pill dim"
                      onClick={() => setActiveTab("tools")}
                    >
                      {connectedCount}/{connections.length} tools connected
                    </button>
                  </div>
                </div>
              </div>
            )}

            {activeTab === "skills" && (
              <div className="ws-rail-stack">
                <div className="ws-panel-section">
                  <div className="ws-section-head">
                    <h3>Active operating skills</h3>
                    <span className="ws-section-meta">{activeSkills.length} ready</span>
                  </div>
                  <div className="ws-skill-list">
                    {activeSkills.map((skill) => (
                      <button
                        key={skill.id}
                        type="button"
                        className="ws-skill-card"
                        onClick={() => handleSkillClick(skill)}
                      >
                        <div className="ws-skill-top">
                          <span className="ws-skill-title">{skill.title}</span>
                          <span className="pill">{skill.statusLabel}</span>
                        </div>
                        <div className="ws-skill-desc">{skill.description}</div>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="ws-panel-section">
                  <div className="ws-section-head">
                    <h3>Unavailable skills</h3>
                    <span className="ws-section-meta">Not connected</span>
                  </div>
                  <div className="ws-skill-list">
                    {unavailableSkills.map((skill) => (
                      <div key={skill.id} className="ws-skill-card is-unavailable" aria-disabled="true">
                        <div className="ws-skill-top">
                          <span className="ws-skill-title">{skill.title}</span>
                          <span className="pill dim">{skill.statusLabel}</span>
                        </div>
                        <div className="ws-skill-desc">{skill.description}</div>
                        {skill.unavailableReason && (
                          <div className="ws-skill-reason">{skill.unavailableReason}</div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {activeTab === "tools" && (
              <div className="ws-rail-stack">
                <div className="ws-panel-section">
                  <div className="ws-section-head">
                    <h3>Connected systems</h3>
                    <Link to="/settings" className="ws-section-link">
                      Settings
                    </Link>
                  </div>
                  <div className="ws-tool-list">
                    {connections.map((tool) => (
                      <div key={tool.id} className="ws-tool-card">
                        <div className="ws-tool-top">
                          <div>
                            <div className="ws-tool-name">{tool.name}</div>
                            <div className="ws-tool-cat">{tool.category}</div>
                          </div>
                          <span
                            className={`pill ${
                              tool.tone === "connected"
                                ? ""
                                : tool.tone === "fallback"
                                  ? "amber"
                                  : "dim"
                            }`}
                          >
                            {tool.statusLabel}
                          </span>
                        </div>
                        <div className="ws-tool-detail">{tool.detail}</div>
                        {tool.route && (
                          <Link to={tool.route} className="ws-tool-link">
                            Open {tool.routeLabel || tool.name} →
                          </Link>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="ws-rail-footer">
            <div className="ws-footer-label">Workflows</div>
            <div className="ws-chip-links">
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
              <Link to="/markets" className="pill dim">
                Markets
              </Link>
              <Link to="/map" className="pill dim">
                Map (optional)
              </Link>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}

export default function AgentWorkspace() {
  const { flags, org, config } = useSession();
  const [dash, setDash] = useState<DashboardSnapshot | null>(null);
  const [billing, setBilling] = useState<BillingStatus | null>(null);
  const [finding, setFinding] = useState<any>(null);
  const [dataMode, setDataMode] = useState<string>("live");

  const load = () => {
    api.get("/api/kpis/dashboard").then(setDash).catch(() => {});
    api.get("/api/billing/status").then(setBilling).catch(() => {});
    api.get("/api/intelligence/home").then((home) => {
      setFinding(home.finding);
      setDataMode(home.data_mode || "live");
    }).catch(() => {});
  };

  useEffect(load, []);

  return (
    <AgentWorkspaceView
      orgName={org?.name}
      roleLabel={flags.label}
      dash={dash}
      config={config}
      billing={billing}
      finding={finding}
      dataMode={dataMode}
      onRefresh={load}
    />
  );
}
