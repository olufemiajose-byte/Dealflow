// The COO chat drawer. Proposed writes render as confirm buttons; nothing
// commits until the user confirms.
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

interface Msg {
  role: "user" | "assistant";
  content: string;
  actions?: any[];
}

export default function Chat({ onClose }: { onClose: () => void }) {
  const { toast } = useSession();
  const [msgs, setMsgs] = useState<Msg[]>([
    { role: "assistant", content: "I am your COO. Ask about the pipeline, tell me to draft outreach, set next actions, or move deals. I will propose the write, you confirm it." },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    const next: Msg[] = [...msgs, { role: "user" as const, content: text }];
    setMsgs(next);
    setBusy(true);
    try {
      const history = next
        .filter((m) => !m.actions)
        .map((m) => ({ role: m.role, content: m.content }));
      const res = await api.post("/api/ai/chat", { messages: history });
      setMsgs((cur) => [...cur, { role: "assistant", content: res.message, actions: res.proposed_actions || [] }]);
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
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "14px 16px", borderBottom: "1px solid var(--border)" }}>
        <div style={{ fontWeight: 700 }}>Your COO</div>
        <button className="ghost small" onClick={onClose}>Close</button>
      </div>
      <div className="chat-msgs">
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.content}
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
          placeholder="Ask or instruct"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
        />
        <button className="primary" onClick={send} disabled={busy}>Send</button>
      </div>
    </div>
  );
}
