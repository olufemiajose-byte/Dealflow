// The interview. Full screen, conversational, adaptive. Nobody gets a
// generic dashboard.
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

interface Msg { role: "user" | "assistant"; content: string }

export default function Onboarding() {
  const { user } = useSession();
  const nav = useNavigate();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const started = useRef(false);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, finishing]);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    (async () => {
      setBusy(true);
      try {
        const res = await api.post("/api/onboarding/interview", { messages: [] });
        setMsgs([{ role: "assistant", content: res.message }]);
      } catch (e: any) {
        setMsgs([{ role: "assistant", content: `Something failed starting the interview: ${e.message}. Refresh to retry.` }]);
      }
      setBusy(false);
    })();
  }, []);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    const next: Msg[] = [...msgs, { role: "user" as const, content: text }];
    setMsgs(next);
    setBusy(true);
    try {
      const res = await api.post("/api/onboarding/interview", { messages: next });
      setMsgs((cur) => [...cur, { role: "assistant", content: res.message }]);
      if (res.done && res.profile) {
        setFinishing(true);
        await api.post("/api/onboarding/complete", {
          profile: res.profile,
          transcript: [...next, { role: "assistant", content: res.message }],
        });
        nav("/reveal");
      }
    } catch (e: any) {
      setMsgs((cur) => [...cur, { role: "assistant", content: `That failed: ${e.message}. Say that again.` }]);
    }
    setBusy(false);
  }

  return (
    <div className="onboard-shell">
      <div className="onboard-chat">
        <div style={{ textAlign: "center", marginBottom: 22 }}>
          <div style={{ fontWeight: 800, fontSize: 20 }}>
            Deal<span style={{ color: "var(--emerald-strong)" }}>Flow</span>
          </div>
          <div style={{ color: "var(--text-dim)", fontSize: 13, marginTop: 4 }}>
            {user?.full_name?.split(" ")[0]}, before you see a single screen, your AI needs to understand your business.
          </div>
        </div>
        <div className="chat-msgs" style={{ flex: 1 }}>
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>{m.content}</div>
          ))}
          {busy && <div className="msg assistant">…</div>}
          {finishing && <div className="msg assistant">Configuring your operating system.</div>}
          <div ref={bottom} />
        </div>
        <div className="chat-input">
          <input
            autoFocus
            value={input}
            placeholder="Answer in your own words"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            disabled={finishing}
          />
          <button className="primary" onClick={send} disabled={busy || finishing}>Send</button>
        </div>
      </div>
    </div>
  );
}
