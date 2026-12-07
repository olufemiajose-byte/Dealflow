export interface ChatAction {
  type: string;
  label: string;
  payload: Record<string, any>;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  actions?: ChatAction[];
  completedActions?: string[];
  sources?: string[];
  isIntro?: boolean;
  isError?: boolean;
}

export interface OperatorStarter {
  id: string;
  label: string;
  description: string;
  prompt: string;
}

export const CHAT_INTROS: Record<"coo" | "coach", string> = {
  coo: "I am your COO. Ask about the pipeline, identify stalled decisions, propose next steps, or draft a decision brief. I will propose every write for your confirmation and log it in DealFlow.",
  coach: "I am your Coach, trained on the operating playbooks for your identity plus the SOPs you upload. Ask me how: offer math, follow-up cadence, dispo, due diligence, cold calling, any of it.",
};

export const OPERATOR_STARTERS: OperatorStarter[] = [
  {
    id: "stalled_decisions",
    label: "Identify stalled decisions",
    description: "Surface active deals missing a dated next action or overdue, with proposed fixes.",
    prompt: "Identify stalled decisions in my active pipeline, list the deals missing a current next action or overdue, and propose fixes.",
  },
  {
    id: "propose_next_step",
    label: "Propose a next step",
    description: "Pick the highest-priority active deal and propose one concrete logged action.",
    prompt: "Review my highest-priority active deal from current pipeline data and propose the next step to move it forward.",
  },
  {
    id: "draft_decision_brief",
    label: "Draft a decision brief",
    description: "Summarize active exposure, stalled items, and recommended operator calls.",
    prompt: "Draft a decision brief grounded in my current pipeline data covering active exposure, stalled decisions, and recommended actions.",
  },
];

export type ChatMode = "coo" | "coach";
export type ChatHistories = Record<ChatMode, ChatMessage[]>;

export function createInitialChatHistories(): ChatHistories {
  return {
    coo: [{ role: "assistant", content: CHAT_INTROS.coo, isIntro: true }],
    coach: [{ role: "assistant", content: CHAT_INTROS.coach, isIntro: true }],
  };
}

const sessionChatCache = new Map<string, ChatHistories>();

export function getCachedChatHistories(scopeKey: string): ChatHistories {
  const cached = sessionChatCache.get(scopeKey);
  if (!cached) {
    return createInitialChatHistories();
  }
  return {
    coo: [...cached.coo],
    coach: [...cached.coach],
  };
}

export function setCachedChatHistories(scopeKey: string, histories: ChatHistories): void {
  sessionChatCache.set(scopeKey, {
    coo: [...histories.coo],
    coach: [...histories.coach],
  });
}

/**
 * Build the API message payload while preserving every prior assistant answer.
 * Drops static intro greetings, transport error bubbles, and any leading
 * assistant turns so the first message sent to the backend is always a user turn.
 */
export function buildChatHistory(
  messages: ChatMessage[],
): Array<{ role: "user" | "assistant"; content: string }> {
  const history: Array<{ role: "user" | "assistant"; content: string }> = [];
  for (const m of messages) {
    if (m.isIntro || m.isError) continue;
    const content = (m.content || "").trim();
    if (!content) continue;
    if (history.length === 0 && m.role !== "user") continue;
    history.push({ role: m.role, content });
  }
  return history;
}
