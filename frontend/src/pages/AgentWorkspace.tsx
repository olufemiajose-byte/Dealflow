// Concierge Intelligence home: waveform, greeting, one finding, floating composer.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";
import Chat, { ExternalPrompt } from "../components/Chat";
import Waveform from "../components/Waveform";
import { BillingStatus, RuntimeConfig } from "../components/workspaceCatalog";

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

function greetingForHour(hour: number): string {
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function AgentWorkspaceView({
  orgName,
  roleLabel,
  userName,
  dash,
  config,
  billing,
  finding,
  dataMode,
  connections,
  executions,
  csmName,
  onRefresh,
  initialThreadId,
  pulse,
  proactivity,
}: {
  orgName?: string;
  roleLabel?: string;
  userName?: string;
  dash: DashboardSnapshot | null;
  config?: RuntimeConfig | null;
  billing?: BillingStatus | null;
  finding?: any;
  dataMode?: string;
  connections?: Array<{ id?: string; display_name?: string; status?: string }>;
  executions?: Array<{ id?: string; status?: string; verification_notes?: string; verified?: boolean }>;
  csmName?: string;
  onRefresh: () => void;
  initialThreadId?: string | null;
  pulse?: any;
  proactivity?: any;
}) {
  const navigate = useNavigate();
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const [threadOpen, setThreadOpen] = useState(Boolean(initialThreadId));
  const [draft, setDraft] = useState("");
  const [voiceNote, setVoiceNote] = useState("");
  const [externalPrompt, setExternalPrompt] = useState<ExternalPrompt | null>(null);
  const [plusOpen, setPlusOpen] = useState(false);
  const [attachNote, setAttachNote] = useState("");
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [memory, setMemory] = useState<any>(null);
  const [pulseOpen, setPulseOpen] = useState(false);
  const [briefOpen, setBriefOpen] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const first = (userName || "").split(" ")[0];
  const greeting = `${greetingForHour(new Date().getHours())}${first ? `, ${first}` : ""}.`;
  void dash;
  void config;
  void billing;
  void connections;
  void orgName;
  void roleLabel;

  function launchPrompt(text: string) {
    const next = text.trim();
    if (!next) return;
    setThreadOpen(true);
    setExternalPrompt({ id: Date.now(), text: next, mode: "coo" });
    setDraft("");
  }

  function startVoice() {
    const w = window as any;
    const Speech = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Speech) {
      setVoiceNote("Voice input is not available in this browser.");
      return;
    }
    const rec = new Speech();
    rec.lang = "en-US";
    rec.onresult = (ev: any) => {
      const said = ev.results?.[0]?.[0]?.transcript;
      if (said) setDraft((cur) => (cur ? `${cur} ${said}` : said));
      setVoiceNote("");
    };
    rec.onerror = () => setVoiceNote("Voice input stopped.");
    setVoiceNote("Listening…");
    rec.start();
  }

  return (
    <div className={`intel-home${threadOpen ? " thread-open" : ""}`}>
      {!threadOpen && (
        <section className="concierge" aria-label="Intelligence home">
          <Waveform />
          <button type="button" className="heartbeat-pulse" onClick={() => setPulseOpen(true)}>
            Heartbeat active · Last scan {pulse?.last_scan ? new Date(pulse.last_scan).toLocaleString() : "pending"} · Next {pulse?.next_scan || "3:00 PM"} · {pulse?.material_findings || 0} material finding{(pulse?.material_findings || 0) === 1 ? "" : "s"}
          </button>
          <h1 className="concierge-greeting">{greeting}</h1>
          {finding?.finding ? (
            <article className="concierge-finding">
              {dataMode === "sample" && <p className="concierge-sample">Sample workspace</p>}
              {dataMode === "csv" && <p className="concierge-sample">CSV snapshot</p>}
              {dataMode === "none" && <p className="concierge-sample">No live records connected</p>}
              <p className="proactive-why">
                Surfaced by {pulse?.trigger_source || "Overnight Diagnostic"}
                {Number(finding.impact_high || finding.impact_low || 0) > 0 && (
                  <> · {(pulse?.material_findings || 0) > 0 && /drop|stalled|sync failure|token expiry/i.test(pulse?.trigger_source || "")
                    ? "Threshold crossed"
                    : "Estimated exposure"} (${Number(finding.impact_low || 0).toLocaleString()}–${Number(finding.impact_high || 0).toLocaleString()}/mo impact)</>
                )}
              </p>
              <p>{finding.finding}</p>
              <button
                type="button"
                className="ghost small intel-disclose"
                aria-expanded={evidenceOpen}
                onClick={() => setEvidenceOpen((v) => !v)}
              >
                {evidenceOpen ? "Hide evidence" : "View evidence"}
              </button>
              {evidenceOpen && (
                <div className="intel-evidence">
                  {(finding.hypotheses || []).map((h: any) => (
                    <p key={h.id || h.statement}>
                      <span className="pill dim">{h.status}</span> {h.statement}
                    </p>
                  ))}
                  {(finding.impact_low != null || finding.impact_high != null) && (
                    <p className="intel-impact">
                      Estimated impact ${Number(finding.impact_low || 0).toLocaleString()}–
                      ${Number(finding.impact_high || 0).toLocaleString()}. Sample or recorded exposure, not collected cash.
                    </p>
                  )}
                  {(executions || []).slice(0, 3).map((ex, i) => (
                    <p key={ex.id || i}>{ex.status}: {ex.verification_notes || "Verification pending."}</p>
                  ))}
                  <button type="button" className="ghost small" onClick={() => setBriefOpen((v) => !v)}>
                    {briefOpen ? "Hide proactive call brief" : "Proactive call brief"}
                  </button>
                  {briefOpen && (
                    <div className="proactive-brief">
                      <p className="preview-label">Escalation log</p>
                      <p>{(proactivity?.escalations || [])[0]?.brief?.opening || "DealFlow prepared a Prompt-11 brief for this finding."}</p>
                      <p>{(proactivity?.escalations || [])[0]?.brief?.why_it_matters}</p>
                      <p>{(proactivity?.escalations || [])[0]?.brief?.approval_request?.scope}</p>
                    </div>
                  )}
                </div>
              )}
            </article>
          ) : (
            <p className="concierge-finding">No investigated finding is ready yet.</p>
          )}

          <form
            className="concierge-composer"
            onSubmit={(e) => {
              e.preventDefault();
              launchPrompt(draft);
            }}
          >
            <textarea
              rows={3}
              value={draft}
              placeholder="Ask DealFlow anything…"
              aria-label="Ask DealFlow anything"
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  launchPrompt(draft);
                }
              }}
            />
            <div className="concierge-composer-bar">
              <div className="concierge-composer-left">
                <button type="button" className="icon-btn" aria-label="Connectors and attachments" onClick={() => setPlusOpen((v) => !v)}>+</button>
                <button type="button" className="icon-btn" aria-label="Start voice input" onClick={startVoice}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                    <path d="M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3z" />
                    <path d="M19 11a7 7 0 0 1-14 0M12 18v3" />
                  </svg>
                </button>
              </div>
              <button type="submit" className="send-orb" aria-label="Send" disabled={!draft.trim()}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                  <path d="M12 19V5M6 11l6-6 6 6" />
                </svg>
              </button>
            </div>
            {voiceNote && <p className="ws-voice-note">{voiceNote}</p>}
            {attachNote && <p className="ws-voice-note">{attachNote}</p>}
            {plusOpen && (
              <div className="composer-popover">
                <button type="button" className="ghost small" onClick={() => fileRef.current?.click()}>Attach file or CSV</button>
                <button type="button" className="ghost small" onClick={() => {
                  setMemoryOpen(true);
                  api.get("/api/memory").then(setMemory).catch(() => {});
                }}>Company Memory & Context</button>
                <input
                  ref={fileRef}
                  type="file"
                  hidden
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file) return;
                    const content = await file.text();
                    try {
                      const res = await api.post("/api/intelligence/attachments", { filename: file.name, content, content_type: file.type });
                      setAttachNote(res.parsed || `${file.name} added to workspace context.`);
                    } catch (err: any) {
                      setAttachNote(err.message);
                    }
                    setPlusOpen(false);
                  }}
                />
              </div>
            )}
          </form>
          {pulseOpen && (
            <div className="drawer-backdrop" onClick={() => setPulseOpen(false)}>
              <aside className="connect-drawer" onClick={(e) => e.stopPropagation()} aria-label="Proactive Briefings and Escalations">
                <div className="page-head">
                  <h2>Proactive Briefings & Escalations</h2>
                  <button className="ghost small" onClick={() => setPulseOpen(false)}>Close</button>
                </div>
                <p className="page-sub">Heartbeat stays quiet unless a material threshold is crossed.</p>
                {(proactivity?.escalations || []).length === 0 && <p>No proactive escalation is open. Evaluate triggers from Work.</p>}
                {(proactivity?.escalations || []).slice(0, 5).map((esc: any) => (
                  <div key={esc.id} className="platform-row">
                    <div>
                      <strong>{esc.status}</strong>
                      <p>{esc.finding}</p>
                      <p className="page-sub">{esc.brief?.opening}</p>
                    </div>
                  </div>
                ))}
                <a className="public-btn" href="/work">Open Work proactivity</a>
              </aside>
            </div>
          )}

          {memoryOpen && (
            <div className="drawer-backdrop" onClick={() => setMemoryOpen(false)}>
              <aside className="connect-drawer" onClick={(e) => e.stopPropagation()}>
                <div className="page-head">
                  <h2>Company Memory & Context</h2>
                  <button className="ghost small" onClick={() => setMemoryOpen(false)}>Close</button>
                </div>
                {(memory?.facts || []).slice(0, 8).map((f: any) => (
                  <p key={f.fact_key} className="page-sub">{f.fact_key}</p>
                ))}
              </aside>
            </div>
          )}

          <div className="concierge-pills">
            <button
              type="button"
              className="suggest-pill"
              onClick={() => launchPrompt("Inspect the current investigated finding, list competing explanations, and say what evidence is still missing.")}
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><circle cx="11" cy="11" r="6" /><path d="M20 20l-3.5-3.5" /></svg>
              Inspect finding
            </button>
            <button type="button" className="suggest-pill" onClick={() => navigate("/academy")}>
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M5 4h10l4 4v12H5z" /><path d="M15 4v4h4" /></svg>
              Run playbook
            </button>
            <button type="button" className="suggest-pill" onClick={() => navigate("/connections")}>
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M8 12h8M7 8h.01M17 16h.01" /><rect x="3" y="5" width="8" height="6" rx="2" /><rect x="13" y="13" width="8" height="6" rx="2" /></svg>
              Connectors & agents
            </button>
          </div>
          <Link to="/membership" className="concierge-foot">
            {csmName ? `CSM check-in with ${csmName}` : "Upcoming member check-in"}
          </Link>
        </section>
      )}

      <section className={`intel-chat${threadOpen ? "" : " is-hidden"}`} aria-label="Intelligence conversation">
        {threadOpen && (
          <button type="button" className="ghost small intel-back" onClick={() => setThreadOpen(false)}>
            Back to Intelligence
          </button>
        )}
        <Chat
          variant="workspace"
          hideWelcome
          onActionExecuted={onRefresh}
          orgName={orgName}
          roleLabel={roleLabel}
          externalPrompt={externalPrompt}
          onExternalPromptHandled={() => setExternalPrompt(null)}
          initialThreadId={initialThreadId}
        />
      </section>
    </div>
  );
}

export default function AgentWorkspace() {
  const { flags, org, config, user } = useSession();
  const [params] = useSearchParams();
  const initialThreadId = params.get("thread");
  const [dash, setDash] = useState<DashboardSnapshot | null>(null);
  const [billing, setBilling] = useState<BillingStatus | null>(null);
  const [finding, setFinding] = useState<any>(null);
  const [dataMode, setDataMode] = useState<string>("none");
  const [connections, setConnections] = useState<any[]>([]);
  const [executions, setExecutions] = useState<any[]>([]);
  const [csmName, setCsmName] = useState<string>("");
  const [pulse, setPulse] = useState<any>(null);
  const [proactivity, setProactivity] = useState<any>(null);

  const load = () => {
    api.get("/api/kpis/dashboard").then(setDash).catch(() => {});
    api.get("/api/billing/status").then(setBilling).catch(() => {});
    api.get("/api/intelligence/home").then((home) => {
      setFinding(home.finding);
      setDataMode(home.data_mode || "none");
      setConnections(home.connections || []);
      setPulse(home.pulse || home.proactivity?.pulse || null);
      setProactivity(home.proactivity || null);
    }).catch(() => {});
    api.get("/api/work").then((work) => setExecutions(work.executions || [])).catch(() => {});
    api.get("/api/membership").then((m) => setCsmName(m.csm?.csm_name || "")).catch(() => {});
  };

  useEffect(load, []);

  return (
    <AgentWorkspaceView
      orgName={org?.name}
      roleLabel={flags.label}
      userName={user?.full_name}
      dash={dash}
      config={config}
      billing={billing}
      finding={finding}
      dataMode={dataMode}
      connections={connections}
      executions={executions}
      csmName={csmName}
      onRefresh={load}
      initialThreadId={initialThreadId}
      pulse={pulse}
      proactivity={proactivity}
    />
  );
}
