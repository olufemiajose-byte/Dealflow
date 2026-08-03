// Texting. Threads per contact, AI drafts, opt-outs honored as hard stops.
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Messages() {
  const { toast, config } = useSession();
  const [threads, setThreads] = useState<any[]>([]);
  const [contacts, setContacts] = useState<any[]>([]);
  const [thread, setThread] = useState<any>(null);
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [call, setCall] = useState<any>(null);
  const [callNotes, setCallNotes] = useState("");
  const bottom = useRef<HTMLDivElement>(null);

  const DISPOSITIONS: [string, string][] = [
    ["no_answer", "No Answer"], ["voicemail", "Voicemail"], ["not_interested", "Not Interested"],
    ["callback", "Callback"], ["interested", "Interested"], ["dnc", "DNC"],
  ];

  async function startCall() {
    if (!thread) return;
    try {
      const res = await api.post("/api/dialer/quick-call", { contact_id: thread.contact.id });
      setCall(res);
      setCallNotes("");
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function endCall(disposition: string) {
    try {
      await api.post(`/api/dialer/calls/${call.call.id}/complete`, { disposition, notes: callNotes || null });
      setCall(null);
      toast(`Call logged (${disposition.replace("_", " ")}).`);
      await openThread(thread.contact.id);
    } catch (e: any) {
      toast(e.message);
    }
  }

  const load = () => { api.get("/api/messages/threads").then(setThreads).catch(() => {}); };
  useEffect(() => {
    load();
    api.get("/api/contacts").then(setContacts).catch(() => {});
  }, []);
  useEffect(() => {
    bottom.current?.scrollIntoView();
  }, [thread]);

  async function openThread(contactId: string) {
    setThread(await api.get(`/api/messages/thread/${contactId}`));
  }

  async function send() {
    if (!body.trim() || !thread) return;
    setBusy(true);
    try {
      await api.post("/api/messages", { contact_id: thread.contact.id, body });
      setBody("");
      await openThread(thread.contact.id);
      load();
    } catch (e: any) {
      toast(e.message);
    }
    setBusy(false);
  }

  async function draft() {
    if (!thread) return;
    setBusy(true);
    try {
      const res = await api.post("/api/messages/draft", { contact_id: thread.contact.id, intent: "follow up" });
      setBody(res.draft);
    } catch (e: any) {
      toast(e.message);
    }
    setBusy(false);
  }

  const textable = contacts.filter((c) => c.phone && !c.dnc);

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Messages</h1>
          <div className="page-sub">
            Every text logs to the contact and the deal.
            {" "}Sending goes live when Twilio credentials land; until then the system simulates carriage so the loop works.
          </div>
        </div>
        <select
          style={{ width: 260 }}
          value=""
          onChange={(e) => e.target.value && openThread(e.target.value)}
        >
          <option value="">Start a thread with a contact</option>
          {textable.map((c) => (
            <option key={c.id} value={c.id}>{c.first_name} {c.last_name} ({c.contact_type})</option>
          ))}
        </select>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "300px 1fr", alignItems: "start" }}>
        <div className="card" style={{ padding: 10 }}>
          <div className="stat-label" style={{ padding: "4px 8px 8px" }}>Threads</div>
          {threads.map((t) => (
            <button
              key={t.contact_id}
              className="nav-item"
              style={{ marginBottom: 2, background: thread?.contact?.id === t.contact_id ? "var(--emerald-dim)" : undefined }}
              onClick={() => openThread(t.contact_id)}
            >
              <span style={{ flex: 1, textAlign: "left", overflow: "hidden" }}>
                <div style={{ fontWeight: 600 }}>{t.first_name} {t.last_name}</div>
                <div style={{ fontSize: 12, color: "var(--text-faint)", whiteSpace: "nowrap", textOverflow: "ellipsis", overflow: "hidden" }}>
                  {t.last_direction === "inbound" ? "↩ " : ""}{t.last_body}
                </div>
              </span>
            </button>
          ))}
          {threads.length === 0 && <div className="empty">No threads yet. Pick a contact above.</div>}
        </div>

        <div className="card" style={{ display: "flex", flexDirection: "column", minHeight: 480 }}>
          {thread ? (
            <>
              <div style={{ borderBottom: "1px solid var(--border)", paddingBottom: 10, marginBottom: 10, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <b>{thread.contact.first_name} {thread.contact.last_name}</b>
                  <span style={{ color: "var(--text-dim)", marginLeft: 8 }}>{thread.contact.phone}</span>
                </div>
                {thread.contact.dnc
                  ? <span className="pill red">DNC, contact blocked</span>
                  : !call && <button className="primary small" onClick={startCall}>Call {thread.contact.first_name}</button>}
              </div>
              {call && (
                <div className="card" style={{ marginBottom: 10, borderColor: "var(--emerald)", padding: "12px 14px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                      <div className="stat-label">On the line</div>
                      <div style={{ fontSize: 17, fontWeight: 800, color: "var(--emerald-strong)" }}>
                        <a href={`tel:${call.contact.phone}`} style={{ color: "inherit" }}>{call.contact.phone}</a>
                      </div>
                      {call.telephony_mock && (
                        <div style={{ fontSize: 11.5, color: "var(--text-faint)" }}>
                          Carrier not wired: dial from your phone, log the outcome here.
                        </div>
                      )}
                    </div>
                  </div>
                  <input
                    placeholder="Call notes" value={callNotes}
                    onChange={(e) => setCallNotes(e.target.value)}
                    style={{ margin: "10px 0 8px" }}
                  />
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    {DISPOSITIONS.map(([k, l]) => (
                      <button key={k} className="small" onClick={() => endCall(k)}>{l}</button>
                    ))}
                  </div>
                </div>
              )}
              <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8, paddingBottom: 10 }}>
                {thread.messages.map((m: any) => (
                  <div key={m.id} className={`msg ${m.direction === "outbound" ? "user" : "assistant"}`} style={{ maxWidth: "72%" }}>
                    {m.body}
                    <div style={{ fontSize: 10.5, color: "var(--text-faint)", marginTop: 4 }}>
                      {new Date(m.created_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })} · {m.status}
                    </div>
                  </div>
                ))}
                {thread.messages.length === 0 && <div className="empty">No messages yet. Open with something worth replying to.</div>}
                <div ref={bottom} />
              </div>
              <div style={{ display: "flex", gap: 8, borderTop: "1px solid var(--border)", paddingTop: 12 }}>
                <input
                  value={body}
                  placeholder="Write the text"
                  onChange={(e) => setBody(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && send()}
                  disabled={thread.contact.dnc}
                />
                <button onClick={draft} disabled={busy || thread.contact.dnc}>AI draft</button>
                <button className="primary" onClick={send} disabled={busy || thread.contact.dnc}>Send</button>
              </div>
            </>
          ) : (
            <div className="empty" style={{ margin: "auto" }}>Select a thread or start one with a contact.</div>
          )}
        </div>
      </div>
    </div>
  );
}
