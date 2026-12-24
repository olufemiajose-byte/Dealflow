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
  CHAT_INTROS,
  getCachedChatHistories,
  OperatorStarter,
  setCachedChatHistories,
} from "./chatHelpers";
import {
  formatActionMeta,
  parseInlineTokens,
  parseMessageBlocks,
} from "./workspaceCatalog";

export interface ExternalPrompt {
  id: number;
  text: string;
  mode: ChatMode;
}

interface ChatProps {
  onClose?: () => void;
  variant?: "drawer" | "workspace";
  starters?: OperatorStarter[];
  onActionExecuted?: () => void;
  orgName?: string;
  roleLabel?: string;
  externalPrompt?: ExternalPrompt | null;
  onExternalPromptHandled?: () => void;
  hideWelcome?: boolean;
  initialThreadId?: string | null;
}

const STARTER_ICONS: Record<string, React.ReactNode> = {
  stalled_decisions: (
    <path d="M12 9v4m0 4h.01M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
  ),
  propose_next_step: (
    <path d="M5 12h14M13 5l7 7-7 7" />
  ),
  draft_decision_brief: (
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M9 13h6M9 17h4" />
  ),
};

function renderInline(text: string) {
  return parseInlineTokens(text).map((tok, idx) => {
    if (tok.type === "bold") return <strong key={idx}>{tok.value}</strong>;
    if (tok.type === "code") return <code key={idx} className="msg-code">{tok.value}</code>;
    return <span key={idx}>{tok.value}</span>;
  });
}

function MessageContent({ content }: { content: string }) {
  const blocks = parseMessageBlocks(content);
  if (blocks.length === 0) return <>{content}</>;

  return (
    <div className="msg-prose">
      {blocks.map((block, idx) => {
        if (block.type === "heading") {
          return (
            <div key={idx} className="msg-heading">
              {renderInline(block.text)}
            </div>
          );
        }
        if (block.type === "list") {
          const Tag = block.ordered ? "ol" : "ul";
          return (
            <Tag key={idx} className="msg-list">
              {block.items.map((item, j) => (
                <li key={j}>{renderInline(item)}</li>
              ))}
            </Tag>
          );
        }
        return (
          <p key={idx} className="msg-para">
            {renderInline(block.text)}
          </p>
        );
      })}
    </div>
  );
}

export default function Chat({
  onClose,
  variant = "drawer",
  starters,
  onActionExecuted,
  orgName,
  roleLabel,
  externalPrompt,
  onExternalPromptHandled,
  hideWelcome = false,
  initialThreadId = null,
}: ChatProps) {
  const session = useSession();
  const toast = session?.toast || (() => {});
  const flags = session?.flags || {};
  const config = session?.config || {};
  const scopeKey = `${session?.user?.id || "anon"}:${session?.org?.id || "anon"}`;
  const [mode, setMode] = useState<ChatMode>("coo");
  const [histories, setHistories] = useState<ChatHistories>(() =>
    getCachedChatHistories(scopeKey),
  );
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [executingKey, setExecutingKey] = useState<string | null>(null);
  const [voiceNote, setVoiceNote] = useState("");
  const [plusOpen, setPlusOpen] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [memory, setMemory] = useState<any>(null);
  const [threads, setThreads] = useState<any[]>([]);
  const [attachNote, setAttachNote] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const lastHandledPromptId = useRef<number | null>(null);

  useEffect(() => {
    api.get("/api/intelligence/threads").then((res) => setThreads(res.threads || [])).catch(() => {});
  }, [scopeKey]);

  useEffect(() => {
    if (!initialThreadId) return;
    api.get(`/api/intelligence/threads/${initialThreadId}`).then((thread) => {
      const next = (thread.messages || []).map((m: any) => ({
        role: m.role,
        content: m.content,
        provenance: m.provenance,
      }));
      if (next.length) setMsgs("coo", () => next);
    }).catch(() => {});
  }, [initialThreadId]);

  useEffect(() => {
    setHistories(getCachedChatHistories(scopeKey));
  }, [scopeKey]);

  const msgs = histories[mode];
  const hasConversation = msgs.some((m) => !m.isIntro);

  const setMsgs = (targetMode: ChatMode, fn: (cur: ChatMessage[]) => ChatMessage[]) =>
    setHistories((h) => {
      const updated: ChatHistories = { ...h, [targetMode]: fn(h[targetMode]) };
      setCachedChatHistories(scopeKey, updated);
      return updated;
    });

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [histories, mode, busy]);

  async function sendPrompt(rawText: string, targetMode: ChatMode = mode) {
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
          provenance: res.provenance,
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

  useEffect(() => {
    if (!externalPrompt || externalPrompt.id === lastHandledPromptId.current) return;
    lastHandledPromptId.current = externalPrompt.id;
    void sendPrompt(externalPrompt.text, externalPrompt.mode);
    onExternalPromptHandled?.();
  }, [externalPrompt]);

  function send() {
    void sendPrompt(input, mode);
  }

  function startVoice() {
    const w = window as any;
    const Speech = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Speech) {
      setVoiceNote("Voice input is not available in this browser. Type the request instead.");
      return;
    }
    const rec = new Speech();
    rec.lang = "en-US";
    rec.interimResults = false;
    rec.onresult = (ev: any) => {
      const said = ev.results?.[0]?.[0]?.transcript;
      if (said) setInput((cur) => (cur ? `${cur} ${said}` : said));
      setVoiceNote("");
    };
    rec.onerror = () => setVoiceNote("Voice input stopped. Type the request instead.");
    rec.onend = () => setVoiceNote((cur) => (cur === "Listening…" ? "" : cur));
    setVoiceNote("Listening…");
    rec.start();
  }

  function resetThread() {
    if (busy) return;
    setMsgs(mode, () => [{ role: "assistant", content: CHAT_INTROS[mode], isIntro: true }]);
  }

  async function confirm(action: ChatAction, msgIdx: number, actionIdx: number) {
    const targetMode = mode;
    const key = `${msgIdx}:${actionIdx}`;
    if (executingKey) return;
    setExecutingKey(key);
    try {
      if (action.approval_id) {
        await api.post(`/api/work/approvals/${action.approval_id}`, { decision: "approved" });
        toast("Approved, executed, and logged.");
      } else {
        await api.post("/api/ai/execute", { action });
        toast("Done. Written and logged.");
      }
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
    setExecutingKey(null);
  }

  async function rejectApproval(action: ChatAction, msgIdx: number, actionIdx: number) {
    if (!action.approval_id || executingKey) return;
    setExecutingKey(`${msgIdx}:${actionIdx}`);
    try {
      await api.post(`/api/work/approvals/${action.approval_id}`, { decision: "rejected" });
      toast("Rejected. Nothing was written.");
      setMsgs(mode, (cur) =>
        cur.map((m, i) =>
          i === msgIdx
            ? { ...m, actions: m.actions?.filter((_, j) => j !== actionIdx) }
            : m,
        ),
      );
    } catch (e: any) {
      toast(`Failed: ${e.message}`);
    }
    setExecutingKey(null);
  }

  const isWorkspace = variant === "workspace";
  const hasConfig = Object.keys(config).length > 0;
  const aiStatusTone = !hasConfig ? "dim" : config.ai_mock ? "amber" : "";
  const aiStatusLabel = !hasConfig
    ? "Operator chat"
    : config.ai_mock
      ? "Grounded local mode"
      : "Live AI connected";

  const resolvedRole = roleLabel || flags.label || "Member";
  const resolvedOrg = orgName || session?.org?.name || "";

  return (
    <div className={isWorkspace ? "ws-chat" : "chat-drawer"}>
      <div className="ws-chat-bar">
        <div className="segmented" role="tablist" aria-label="Assistant mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "coo"}
            className={mode === "coo" ? "on" : ""}
            onClick={() => setMode("coo")}
          >
            DealFlow
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "coach"}
            className={mode === "coach" ? "on" : ""}
            onClick={() => setMode("coach")}
          >
            Academy
          </button>
        </div>

        <div className="ws-chat-bar-right">
          {!isWorkspace && (
            <span className={`status-chip ${aiStatusTone}`}>
              <span className="status-dot" aria-hidden="true" />
              {aiStatusLabel}
            </span>
          )}
          <select
            className="thread-switcher"
            aria-label="Thread history"
            defaultValue=""
            onChange={(e) => {
              const id = e.target.value;
              if (!id) return;
              api.get(`/api/intelligence/threads/${id}`).then((thread) => {
                const next = (thread.messages || []).map((m: any) => ({
                  role: m.role,
                  content: m.content,
                  provenance: m.provenance,
                }));
                setMsgs(mode, () => next.length ? next : [{ role: "assistant", content: CHAT_INTROS[mode], isIntro: true }]);
              }).catch(() => {});
            }}
          >
            <option value="">Past threads</option>
            {threads.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
          </select>
          <button
            type="button"
            className="ghost small"
            onClick={() => {
              resetThread();
              api.post("/api/intelligence/threads", { title: "Intelligence thread" }).then(() =>
                api.get("/api/intelligence/threads").then((res) => setThreads(res.threads || [])),
              ).catch(() => {});
            }}
            disabled={busy}
            title="Clear current view and start a fresh thread"
          >
            New thread
          </button>
          {onClose && (
            <button type="button" className="ghost small" onClick={onClose}>
              Close
            </button>
          )}
        </div>
      </div>

      {mode === "coach" && (
        <div className="ws-coach-banner">
          Best practices for <strong>{resolvedRole}</strong> plus your uploaded SOPs. Academy teaches and never writes to company records.
        </div>
      )}

      <div className={isWorkspace ? "ws-stream" : "chat-msgs"}>
        {isWorkspace && !hasConversation ? (
          hideWelcome ? (
            <div className="ws-thread ws-thread-quiet">
              {mode === "coo" && starters && starters.length > 0 && (
                <div className="intel-starters">
                  {starters.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      className="ghost small"
                      disabled={busy}
                      onClick={() => void sendPrompt(s.prompt, "coo")}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
          <div className="ws-welcome">
            <div className="ws-welcome-badge">
              <span className="ws-agent-mark" aria-hidden="true">
                {mode === "coo" ? "COO" : "COACH"}
              </span>
              <span>
                {resolvedOrg ? `${resolvedOrg} · ` : ""}
                {resolvedRole}
              </span>
            </div>
            <h2 className="ws-welcome-title">
              {mode === "coo"
                ? "What should we move forward?"
                : "Ask your operating Coach"}
            </h2>
            <p className="ws-welcome-sub">
              {mode === "coo"
                ? "Grounded in live pipeline records. Every write is proposed for your confirmation and logged in DealFlow."
                : "Trained on role playbooks and your uploaded SOPs for offer math, follow-up cadence, due diligence, and disposition."}
            </p>

            {mode === "coo" && starters && starters.length > 0 && (
              <div className="ws-starter-grid">
                {starters.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    className="ws-starter-card"
                    disabled={busy}
                    onClick={() => void sendPrompt(s.prompt, "coo")}
                  >
                    <div className="ws-starter-top">
                      <span className="ws-starter-icon" aria-hidden="true">
                        <svg
                          width="15"
                          height="15"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.9"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          {STARTER_ICONS[s.id] || <circle cx="12" cy="12" r="9" />}
                        </svg>
                      </span>
                      <span className="ws-starter-title">{s.label}</span>
                    </div>
                    <span className="ws-starter-desc">{s.description}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
          )
        ) : (
          <div className={isWorkspace ? "ws-thread" : "ws-thread-compact"}>
            {msgs.map((m, i) => (
              <div
                key={i}
                className={`ws-turn ${m.role}${m.isError ? " is-error" : ""}`}
              >
                <div className="ws-turn-head">
                  <span className={`ws-turn-avatar ${m.role}`}>
                    {m.role === "user" ? "You" : mode === "coo" ? "DF" : "Ac"}
                  </span>
                  <span className="ws-turn-meta">
                    {m.role === "user"
                      ? "Operator"
                      : mode === "coo"
                        ? "DealFlow"
                        : "Academy"}
                  </span>
                </div>

                <div className="ws-turn-body">
                  {m.role === "assistant" ? (
                    <MessageContent content={m.content} />
                  ) : (
                    <div className="msg-user-text">{m.content}</div>
                  )}

                  {m.sources && m.sources.length > 0 && (
                    <div className="ws-sources">
                      {m.sources.map((s, j) => (
                        <span key={j} className="pill dim">
                          {s}
                        </span>
                      ))}
                    </div>
                  )}
                  {m.role === "assistant" && m.provenance && (
                    <div className="provenance-pill">
                      {m.provenance.model || "Grounded workspace data"} · {m.provenance.data_source || "workspace"}
                    </div>
                  )}

                  {m.actions && m.actions.length > 0 && (
                    <div className="ws-actions-list">
                      {m.actions.map((a, j) => {
                        const meta = formatActionMeta(a);
                        const isRunning = executingKey === `${i}:${j}`;
                        return (
                          <div key={j} className="action-card">
                            <div className="action-card-head">
                              <span className="action-type-badge">{meta.badge}</span>
                              <span className="action-card-hint">Requires confirmation</span>
                            </div>
                            <div className="action-card-title">{a.label}</div>
                            {meta.details.length > 0 && (
                              <div className="action-card-details">
                                {meta.details.map((d, k) => (
                                  <div key={k} className="action-detail-row">
                                    <span className="action-detail-key">{d.key}</span>
                                    <span className="action-detail-val">{d.value}</span>
                                  </div>
                                ))}
                              </div>
                            )}
                            <div className="action-card-foot">
                              <button
                                type="button"
                                className="primary small"
                                disabled={Boolean(executingKey)}
                                onClick={() => void confirm(a, i, j)}
                              >
                                {isRunning ? "Writing & logging…" : a.approval_id ? "Approve" : `Confirm: ${a.label}`}
                              </button>
                              {a.approval_id && (
                                <button
                                  type="button"
                                  className="small"
                                  disabled={Boolean(executingKey)}
                                  onClick={() => void rejectApproval(a, i, j)}
                                >
                                  Reject
                                </button>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {m.completedActions && m.completedActions.length > 0 && (
                    <div className="ws-receipts">
                      {m.completedActions.map((label, j) => (
                        <div key={j} className="action-receipt">
                          <svg
                            width="13"
                            height="13"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2.4"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            aria-hidden="true"
                          >
                            <path d="M20 6L9 17l-5-5" />
                          </svg>
                          <span>Confirmed and logged: {label}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {busy && (
              <div className="ws-turn assistant">
                <div className="ws-turn-head">
                  <span className="ws-turn-avatar assistant">
                    {mode === "coo" ? "DF" : "Ac"}
                  </span>
                  <span className="ws-turn-meta">
                    {mode === "coo" ? "DealFlow" : "Academy"}
                  </span>
                </div>
                <div className="ws-thinking" role="status" aria-live="polite">
                  <span className="ws-dots" aria-hidden="true">
                    <span />
                    <span />
                    <span />
                  </span>
                  <span>
                    {mode === "coo"
                      ? "Reviewing company records…"
                      : "Consulting Academy playbooks…"}
                  </span>
                </div>
              </div>
            )}
            <div ref={bottom} />
          </div>
        )}
      </div>

      <div className="ws-composer-wrap">
        <div className="ws-composer">
          <textarea
            rows={isWorkspace ? 2 : 1}
            value={input}
            aria-label="Ask DealFlow anything"
            placeholder="Ask DealFlow anything…"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
          />
          <div className="ws-composer-foot">
            {!isWorkspace && (
              <span className="ws-composer-hint">
                {mode === "coo"
                  ? "Enter to send · Shift+Enter for newline · Writes require confirmation"
                  : "Enter to send · Read-only advisory mode"}
              </span>
            )}
            <button
              type="button"
              className={isWorkspace ? "icon-btn" : "ghost small"}
              onClick={() => setPlusOpen((v) => !v)}
              aria-label="Attach or open company memory"
            >
              +
            </button>
            <button
              type="button"
              className={isWorkspace ? "icon-btn" : "ghost small"}
              onClick={startVoice}
              aria-label="Start voice input"
            >
              {isWorkspace ? (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                  <path d="M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3z" />
                  <path d="M19 11a7 7 0 0 1-14 0M12 18v3" />
                </svg>
              ) : "Voice"}
            </button>
            <button
              type="button"
              className={isWorkspace ? "send-orb" : "primary small ws-send-btn"}
              onClick={send}
              disabled={busy || !input.trim()}
              aria-label="Send"
            >
              {isWorkspace ? (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                  <path d="M12 19V5M6 11l6-6 6 6" />
                </svg>
              ) : (
                <>
                  <span>Send</span>
                  <svg
                    width="13"
                    height="13"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M5 12h14M12 5l7 7-7 7" />
                  </svg>
                </>
              )}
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
        </div>
      </div>
      {memoryOpen && (
        <div className="drawer-backdrop" onClick={() => setMemoryOpen(false)}>
          <aside className="connect-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="page-head">
              <h2>Company Memory & Context</h2>
              <button className="ghost small" onClick={() => setMemoryOpen(false)}>Close</button>
            </div>
            <div className="connect-import">
              <input placeholder="Legal name" value={memory?.profile?.legal_name || ""} onChange={(e) => setMemory({ ...memory, profile: { ...(memory?.profile || {}), legal_name: e.target.value } })} />
              <input placeholder="Annual revenue" value={memory?.profile?.annual_revenue || ""} onChange={(e) => setMemory({ ...memory, profile: { ...(memory?.profile || {}), annual_revenue: e.target.value } })} />
              <input placeholder="Employees" value={memory?.profile?.employees || ""} onChange={(e) => setMemory({ ...memory, profile: { ...(memory?.profile || {}), employees: e.target.value } })} />
              <textarea placeholder="Goals" value={memory?.profile?.goals || ""} onChange={(e) => setMemory({ ...memory, profile: { ...(memory?.profile || {}), goals: e.target.value } })} />
              <textarea placeholder="Constraints" value={memory?.profile?.constraints || ""} onChange={(e) => setMemory({ ...memory, profile: { ...(memory?.profile || {}), constraints: e.target.value } })} />
              <textarea placeholder="Learned outcomes" value={memory?.profile?.learned_outcomes || ""} onChange={(e) => setMemory({ ...memory, profile: { ...(memory?.profile || {}), learned_outcomes: e.target.value } })} />
              <button className="primary small" onClick={async () => {
                await api.post("/api/memory/profile", memory?.profile || {});
                toast("Company memory saved.");
              }}>Save context</button>
            </div>
            {(memory?.facts || []).slice(0, 8).map((f: any) => (
              <p key={f.fact_key} className="page-sub">{f.fact_key}: {JSON.stringify(f.fact_value)}</p>
            ))}
          </aside>
        </div>
      )}
    </div>
  );
}
