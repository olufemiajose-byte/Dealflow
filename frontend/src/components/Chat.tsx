// Two assistants, one drawer. The COO manages this business from live data
// and proposes writes the user confirms. The Coach teaches the craft:
// best-practice SOPs for the user's identity plus the org's own playbook.
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

interface Msg {
  role: "user" | "assistant";
  content: string;
  actions?: any[];
  sources?: string[];
}

const INTROS: Record<string, string> = {
  coo: "I am your COO. Ask about the pipeline, tell me to draft outreach, set next actions, or move deals. I will propose the write, you confirm it.",
  coach: "I am your Coach, trained on the operating playbooks for your identity plus the SOPs you upload. Ask me how: offer math, follow-up cadence, dispo, due diligence, cold calling, any of it.",
};

export default function Chat({ onClose }: { onClose: () => void }) {
  const { toast, flags } = useSession();
  const [mode, setMode] = useState<"coo" | "coach">("coo");
  const [histories, setHistories] = useState<Record<string, Msg[]>>({
    coo: [{ role: "assistant", content: INTROS.coo }],
    coach: [{ role: "assistant", content: INTROS.coach }],
  });
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  const msgs = histories[mode];
  const setMsgs = (fn: (cur: Msg[]) => Msg[]) =>
    setHistories((h) => ({ ...h, [mode]: fn(h[mode]) }));

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [histories, mode]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    const next: Msg[] = [...msgs, { role: "user" as const, content: text }];
    setMsgs(() => next);
    setBusy(true);
    try {
      const history = next
        .filter((m) => !m.actions)
        .map((m) => ({ role: m.role, content: m.content }));
      const res = await api.post(mode === "coo" ? "/api/ai/chat" : "/api/ai/coach", { messages: history });
      setMsgs((cur) => [...cur, {
        role: "assistant",
        content: res.message,
        actions: res.proposed_actions || [],
        sources: res.sources,
      }]);
    } catch (e: any) {
      setMsgs((cur) => [...cur, { role: "assistant", content: `That failed: ${e.message}` }]);
    }
    setBusy(false);
  }

  async function confirm(action: any, msgIdx: number, actionIdx: number) {
    try {
      await api.post("/api/ai/execute", { action });
      toast("Done. Written and logged.");
      setMsgs((cur) =>
        cur.map((m, i) =>
          i === msgIdx ? { ...m, actions: m.actions?.filter((_, j) => j !== actionIdx) } : m
        )
      );
    } catch (e: any) {
      toast(`Failed: ${e.message}`);
    }
  }

  return (
    <div className="chat-drawer">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px 14px", borderBottom: "1px solid var(--border)", gap: 8 }}>
        <div className="segmented">
          <button className={mode === "coo" ? "on" : ""} onClick={() => setMode("coo")}>Your COO</button>
          <button className={mode === "coach" ? "on" : ""} onClick={() => setMode("coach")}>Coach</button>
        </div>
        <button className="ghost small" onClick={onClose}>Close</button>
      </div>
      {mode === "coach" && (
        <div style={{ padding: "8px 14px", fontSize: 11.5, color: "var(--text-faint)", borderBottom: "1px solid var(--border)" }}>
          Best practices for {flags.label || "your identity"}, plus your uploaded SOPs. The Coach teaches; it never touches your data.
        </div>
      )}
      <div className="chat-msgs">
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.content}
            {m.sources && m.sources.length > 0 && (
              <div style={{ marginTop: 8, display: "flex", gap: 5, flexWrap: "wrap" }}>
                {m.sources.map((s, j) => <span key={j} className="pill dim">{s}</span>)}
              </div>
            )}
            {m.actions && m.actions.length > 0 && (
              <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 6 }}>
                {m.actions.map((a, j) => (
                  <button key={j} className="primary small" onClick={() => confirm(a, i, j)}>
                    Confirm: {a.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
        {busy && <div className="msg assistant">Working.</div>}
        <div ref={bottom} />
      </div>
      <div className="chat-input">
        <input
          value={input}
          placeholder={mode === "coo" ? "Ask or instruct" : "Ask how the best operators do it"}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
        />
        <button className="primary" onClick={send} disabled={busy}>Send</button>
      </div>
    </div>
  );
}
