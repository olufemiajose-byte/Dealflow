// The phone system. One engine, three modes toggled per session:
// Power (Mojo-style auto-advancing queue), Agent (a human places one call
// at a time), AI (the cold caller works the queue and files transcripts).
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

const MODES = [
  { key: "power", label: "Power Dialer", desc: "Burn through the queue. One tap logs the call and the next contact loads." },
  { key: "agent", label: "Agent Mode", desc: "You place each call yourself and log the outcome. No auto-advance." },
  { key: "ai", label: "AI Caller", desc: "The AI works the queue, qualifies, and files transcripts and dispositions." },
];

const DISPOSITIONS: [string, string, string][] = [
  ["no_answer", "No Answer", ""],
  ["voicemail", "Voicemail", ""],
  ["busy", "Busy", ""],
  ["wrong_number", "Wrong #", ""],
  ["not_interested", "Not Interested", "red"],
  ["callback", "Callback", "amber"],
  ["interested", "Interested", "em"],
  ["appointment", "Appointment", "em"],
  ["dnc", "DNC", "red"],
];

export default function Dialer() {
  const { toast, user, org } = useSession();
  const [sessions, setSessions] = useState<any[]>([]);
  const [active, setActive] = useState<any>(null);
  const [current, setCurrent] = useState<any>(null);
  const [notes, setNotes] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [form, setForm] = useState<any>({ name: "", mode: "power", contact_type: "", script: "" });
  const [aiRunning, setAiRunning] = useState(false);
  const [aiResults, setAiResults] = useState<any[]>([]);
  const [openTranscript, setOpenTranscript] = useState<string | null>(null);

  const loadSessions = () => { api.get("/api/dialer/sessions").then(setSessions).catch(() => {}); };
  useEffect(loadSessions, []);

  async function openSession(id: string) {
    const s = await api.get(`/api/dialer/sessions/${id}`);
    setActive(s);
    setCurrent(null);
    setAiResults([]);
  }

  async function createSession(e: React.FormEvent) {
    e.preventDefault();
    try {
      const s = await api.post("/api/dialer/sessions", {
        name: form.name, mode: form.mode,
        contact_type: form.contact_type || null,
        script: form.script || null,
      });
      setShowNew(false);
      setForm({ name: "", mode: "power", contact_type: "", script: "" });
      loadSessions();
      openSession(s.id);
      toast(`Queue built: ${s.total} calls.`);
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function nextCall() {
    try {
      const c = await api.get(`/api/dialer/sessions/${active.id}/next`);
      if (c.done) {
        toast("Queue complete. Session closed.");
        setCurrent(null);
        openSession(active.id);
        return;
      }
      setCurrent(c);
      setNotes("");
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function disposition(d: string) {
    try {
      await api.post(`/api/dialer/calls/${current.id}/complete`, { disposition: d, notes: notes || null });
      setCurrent(null);
      if (active.mode === "power") {
        await nextCall();          // Mojo behavior: the next contact loads itself
      } else {
        await openSession(active.id);
      }
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function runAi() {
    setAiRunning(true);
    try {
      const res = await api.post(`/api/dialer/sessions/${active.id}/run-ai`);
      setAiResults(res.results || []);
      if (res.stopped) toast(res.stopped);
      else toast(`AI processed ${res.processed} calls. ${res.remaining} remaining.`);
      await openSession(active.id);
      setAiResults(res.results || []);
    } catch (e: any) {
      toast(e.message);
    }
    setAiRunning(false);
  }

  const script = (active?.script || "")
    .replace("{first_name}", current?.first_name || "{first_name}")
    .replace("{caller}", user?.full_name?.split(" ")[0] || "")
    .replace("{org}", org?.name || "")
    .replace("{county}", "your county");

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Dialer</h1>
          <div className="page-sub">Calls are the shortest path from list to contract. DNC contacts never enter a queue.</div>
        </div>
        <button className="primary" onClick={() => setShowNew(true)}>New session</button>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "300px 1fr", alignItems: "start" }}>
        <div className="card" style={{ padding: 10 }}>
          <div className="stat-label" style={{ padding: "4px 8px 8px" }}>Sessions</div>
          {sessions.map((s) => (
            <button
              key={s.id}
              className="nav-item"
              style={{ marginBottom: 2, background: active?.id === s.id ? "var(--emerald-dim)" : undefined }}
              onClick={() => openSession(s.id)}
            >
              <span style={{ flex: 1, textAlign: "left" }}>{s.name}</span>
              <span className="pill dim">{s.mode}</span>
              <span style={{ fontSize: 11.5, color: "var(--text-faint)" }}>{s.done}/{s.total}</span>
            </button>
          ))}
          {sessions.length === 0 && <div className="empty">No sessions yet.</div>}
        </div>

        <div>
          {!active && (
            <div className="card empty" style={{ padding: 60 }}>
              Build a session and pick the mode: Power to burn the queue, Agent to place calls yourself, AI to let the caller work it.
            </div>
          )}

          {active && (
            <>
              <div className="card" style={{ marginBottom: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                  <div>
                    <h2>{active.name}</h2>
                    <div className="page-sub">
                      {MODES.find((m) => m.key === active.mode)?.desc}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 16 }}>
                    <div><div className="stat-label">Queue</div><div className="stat-value" style={{ fontSize: 21 }}>{active.stats.done}/{active.stats.total}</div></div>
                    <div><div className="stat-label">Reached</div><div className="stat-value" style={{ fontSize: 21 }}>{active.stats.reached}</div></div>
                    <div><div className="stat-label">Interested</div><div className="stat-value em" style={{ fontSize: 21 }}>{active.stats.interested}</div></div>
                  </div>
                </div>
              </div>

              {active.mode !== "ai" && !current && active.status !== "complete" && (
                <button className="primary" style={{ marginBottom: 14, padding: "12px 26px" }} onClick={nextCall}>
                  {active.mode === "power" ? "Start dialing" : "Load next contact"}
                </button>
              )}

              {current && (
                <div className="card" style={{ marginBottom: 14, borderColor: "var(--emerald)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
                    <div>
                      <div className="stat-label">On the line</div>
                      <h2 style={{ margin: "4px 0" }}>{current.first_name} {current.last_name}</h2>
                      <div style={{ fontSize: 22, fontWeight: 800, color: "var(--emerald-strong)", letterSpacing: "0.02em" }}>
                        <a href={`tel:${current.phone}`} style={{ color: "inherit" }}>{current.phone}</a>
                      </div>
                      <div style={{ color: "var(--text-dim)", fontSize: 13, marginTop: 4 }}>
                        {current.contact_type}
                        {current.deal_title && <> · <Link to={`/deals/${current.deal_id}`}>{current.deal_title}</Link> ({current.deal_stage})</>}
                      </div>
                      {current.telephony_mock && (
                        <div style={{ fontSize: 12, color: "var(--text-faint)", marginTop: 6 }}>
                          Carrier not wired yet: dial from your phone, log the outcome here. Twilio slot activates with credentials.
                        </div>
                      )}
                    </div>
                    <button className="ghost small" onClick={() => api.post(`/api/dialer/calls/${current.id}/skip`).then(nextCall)}>Skip</button>
                  </div>

                  <div style={{ background: "var(--bg-raised)", border: "1px solid var(--border)", borderRadius: 8, padding: "12px 14px", margin: "14px 0", fontSize: 13.5, color: "var(--text-dim)" }}>
                    {script}
                  </div>

                  <textarea rows={2} placeholder="Call notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 12 }}>
                    {DISPOSITIONS.map(([key, label, tone]) => (
                      <button
                        key={key}
                        className={tone === "em" ? "primary" : "small"}
                        style={tone === "red" ? { borderColor: "rgba(229,97,92,.5)", color: "var(--red)" } : tone === "amber" ? { borderColor: "rgba(245,176,76,.5)", color: "var(--amber)" } : {}}
                        onClick={() => disposition(key)}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {active.mode === "ai" && (
                <div className="card" style={{ marginBottom: 14 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                    <h3>AI caller</h3>
                    <button className="primary" onClick={runAi} disabled={aiRunning || active.status === "complete"}>
                      {aiRunning ? "Calling." : "Work the next 10 calls"}
                    </button>
                  </div>
                  <p style={{ fontSize: 13, color: "var(--text-dim)" }}>
                    The AI follows the session script, takes no for an answer immediately, respects calling hours,
                    and a DNC outcome permanently stops contact. Every call files a transcript below.
                  </p>
                </div>
              )}

              <div className="card" style={{ padding: 0 }}>
                <table className="table">
                  <thead><tr><th>#</th><th>Contact</th><th>Deal</th><th>Status</th><th>Disposition</th><th>Summary</th></tr></thead>
                  <tbody>
                    {active.calls.map((c: any, i: number) => (
                      <tr key={c.id} onClick={() => c.transcript && setOpenTranscript(openTranscript === c.id ? null : c.id)}>
                        <td style={{ color: "var(--text-faint)" }}>{i + 1}</td>
                        <td style={{ fontWeight: 600 }}>{c.first_name} {c.last_name}{c.dnc && <span className="pill red" style={{ marginLeft: 6 }}>DNC</span>}</td>
                        <td style={{ color: "var(--text-dim)" }}>{c.deal_title || ""}</td>
                        <td><span className={`pill ${c.status === "done" ? "" : "dim"}`}>{c.status}</span></td>
                        <td>{c.disposition && <span className={`pill ${["interested", "appointment"].includes(c.disposition) ? "" : ["dnc", "not_interested"].includes(c.disposition) ? "red" : "dim"}`}>{c.disposition}</span>}</td>
                        <td style={{ color: "var(--text-dim)", fontSize: 12.5, maxWidth: 260 }}>
                          {c.ai_summary || c.notes || ""}
                          {openTranscript === c.id && c.transcript && (
                            <div style={{ marginTop: 8, borderTop: "1px solid var(--border)", paddingTop: 8 }}>
                              {c.transcript.map((t: any, j: number) => (
                                <div key={j} style={{ marginBottom: 4 }}>
                                  <b style={{ color: t.speaker === "ai" ? "var(--emerald-strong)" : "var(--text)" }}>{t.speaker}:</b> {t.text}
                                </div>
                              ))}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </div>

      {showNew && (
        <div className="modal-scrim" onClick={() => setShowNew(false)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={createSession}>
            <h2 style={{ marginBottom: 14 }}>New dialer session</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div><label>Session name</label><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required autoFocus placeholder="Tuesday seller sweep" /></div>
              <div>
                <label>Mode</label>
                <div className="segmented">
                  {MODES.map((m) => (
                    <button type="button" key={m.key} className={form.mode === m.key ? "on" : ""} onClick={() => setForm({ ...form, mode: m.key })}>
                      {m.label}
                    </button>
                  ))}
                </div>
                <div style={{ fontSize: 12.5, color: "var(--text-dim)", marginTop: 6 }}>
                  {MODES.find((m) => m.key === form.mode)?.desc}
                </div>
              </div>
              <div>
                <label>Who to call</label>
                <select value={form.contact_type} onChange={(e) => setForm({ ...form, contact_type: e.target.value })}>
                  <option value="">All contacts with a phone</option>
                  <option value="seller">Sellers</option>
                  <option value="buyer">Buyers</option>
                  <option value="owner">Owners</option>
                  <option value="broker">Brokers</option>
                  <option value="client">Clients</option>
                </select>
              </div>
              <div>
                <label>Script (merge fields: {"{first_name} {caller} {org} {county}"})</label>
                <textarea rows={4} value={form.script} onChange={(e) => setForm({ ...form, script: e.target.value })} placeholder="Leave empty for the default seller opening" />
              </div>
              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                <button type="button" className="ghost" onClick={() => setShowNew(false)}>Cancel</button>
                <button className="primary" type="submit">Build queue</button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
