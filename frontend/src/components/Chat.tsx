// Two assistants, one interface. The COO manages this business from live data
// and proposes writes the user confirms. The Coach teaches the craft:
// best-practice SOPs for the user's identity plus the org's own playbook.
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";
import {
  buildChatHistory,
  ChatAction,
  ChatHistories,
  ChatMessage,
  ChatMode,
  getCachedChatHistories,
  OperatorStarter,
  setCachedChatHistories,
} from "./chatHelpers";

interface ChatProps {
  onClose?: () => void;
  variant?: "drawer" | "workspace";
  starters?: OperatorStarter[];
  onActionExecuted?: () => void;
}

export default function Chat({
  onClose,
  variant = "drawer",
  starters,
  onActionExecuted,
}: ChatProps) {
  const session = useSession();
  const toast = session?.toast || (() => {});
  const flags = session?.flags || {};
  const scopeKey = `${session?.user?.id || "anon"}:${session?.org?.id || "anon"}`;
  const [mode, setMode] = useState<ChatMode>("coo");
  const [histories, setHistories] = useState<ChatHistories>(() =>
    getCachedChatHistories(scopeKey),
  );
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setHistories(getCachedChatHistories(scopeKey));
  }, [scopeKey]);

  const msgs = histories[mode];
  const setMsgs = (targetMode: ChatMode, fn: (cur: ChatMessage[]) => ChatMessage[]) =>
    setHistories((h) => {
      const updated: ChatHistories = { ...h, [targetMode]: fn(h[targetMode]) };
      setCachedChatHistories(scopeKey, updated);
      return updated;
    });

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [histories, mode]);

  async function sendPrompt(rawText: string, targetMode: "coo" | "coach" = mode) {
    const text = rawText.trim();
    if (!text || busy) return;
    if (targetMode !== mode) {
      setMode(targetMode);
    }
    setInput("");
    const current = histories[targetMode];
    const next: ChatMessage[] = [...current, { role: "user", content: text }];
    setMsgs(targetMode, () => next);
    setBusy(true);
    try {
      const history = buildChatHistory(next);
      const res = await api.post(
        targetMode === "coo" ? "/api/ai/chat" : "/api/ai/coach",
        { messages: history },
      );
      setMsgs(targetMode, (cur) => [
        ...cur,
        {
          role: "assistant",
          content: res.message,
          actions: res.proposed_actions || [],
          completedActions: [],
          sources: res.sources,
        },
      ]);
    } catch (e: any) {
      setMsgs(targetMode, (cur) => [
        ...cur,
        { role: "assistant", content: `That failed: ${e.message}`, isError: true },
      ]);
    }
    setBusy(false);
  }

  function send() {
    void sendPrompt(input, mode);
  }

  async function confirm(action: ChatAction, msgIdx: number, actionIdx: number) {
    const targetMode = mode;
    try {
      await api.post("/api/ai/execute", { action });
      toast("Done. Written and logged.");
      setMsgs(targetMode, (cur) =>
        cur.map((m, i) =>
          i === msgIdx
            ? {
                ...m,
                actions: m.actions?.filter((_, j) => j !== actionIdx),
                completedActions: [...(m.completedActions || []), action.label],
              }
            : m,
        ),
      );
      onActionExecuted?.();
    } catch (e: any) {
      toast(`Failed: ${e.message}`);
    }
  }

  const containerClass = variant === "workspace" ? "chat-workspace card" : "chat-drawer";

  return (
    <div className={containerClass}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "12px 14px",
          borderBottom: "1px solid var(--border)",
          gap: 8,
        }}
      >
        <div className="segmented">
          <button className={mode === "coo" ? "on" : ""} onClick={() => setMode("coo")}>
            Your COO
          </button>
          <button className={mode === "coach" ? "on" : ""} onClick={() => setMode("coach")}>
            Coach
          </button>
        </div>
        {onClose ? (
          <button className="ghost small" onClick={onClose}>
            Close
          </button>
        ) : (
          <span className="pill dim">Authenticated operator chat</span>
        )}
      </div>

      {mode === "coach" && (
        <div
          style={{
            padding: "8px 14px",
            fontSize: 11.5,
            color: "var(--text-faint)",
            borderBottom: "1px solid var(--border)",
          }}
        >
          Best practices for {flags.label || "your identity"}, plus your uploaded SOPs. The Coach teaches; it never touches your data.
        </div>
      )}

      {mode === "coo" && starters && starters.length > 0 && (
        <div className="starter-strip">
          {starters.map((s) => (
            <button
              key={s.id}
              type="button"
              className="starter-card"
              disabled={busy}
              onClick={() => void sendPrompt(s.prompt, "coo")}
            >
              <span className="starter-title">{s.label}</span>
              <span className="starter-desc">{s.description}</span>
            </button>
          ))}
        </div>
      )}

      <div className="chat-msgs">
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.content}
            {m.sources && m.sources.length > 0 && (
              <div style={{ marginTop: 8, display: "flex", gap: 5, flexWrap: "wrap" }}>
                {m.sources.map((s, j) => (
                  <span key={j} className="pill dim">
                    {s}
                  </span>
                ))}
              </div>
            )}
            {m.actions && m.actions.length > 0 && (
              <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 6 }}>
                {m.actions.map((a, j) => (
                  <button key={j} className="primary small" onClick={() => void confirm(a, i, j)}>
                    Confirm: {a.label}
                  </button>
                ))}
              </div>
            )}
            {m.completedActions && m.completedActions.length > 0 && (
              <div style={{ marginTop: 8, display: "flex", gap: 6, flexWrap: "wrap" }}>
                {m.completedActions.map((label, j) => (
                  <span key={j} className="pill">
                    Confirmed and logged: {label}
                  </span>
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
          placeholder={
            mode === "coo"
              ? "Ask about stalled deals, next steps, or draft a decision brief"
              : "Ask how the best operators do it"
          }
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
        />
        <button className="primary" onClick={send} disabled={busy}>
          Send
        </button>
      </div>
    </div>
  );
}
