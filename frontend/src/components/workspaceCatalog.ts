import type { ChatAction, ChatMode } from "./chatHelpers";

export interface RuntimeConfig {
  auth_mode?: string;
  ai_mock?: boolean;
  datatree_mock?: boolean;
  mapbox_token?: string;
  supabase_url?: string;
}

export interface BillingStatus {
  configured?: boolean;
  plan?: string;
}

export type SkillAvailability = "active" | "unavailable";

export interface WorkspaceSkill {
  id: string;
  title: string;
  category: string;
  description: string;
  availability: SkillAvailability;
  statusLabel: string;
  /** If set, clicking runs this prompt in the workspace chat. */
  prompt?: string;
  chatMode?: ChatMode;
  /** If set (and no prompt), clicking navigates to this existing in-app route. */
  route?: string;
  /** Shown on unavailable skills to explain why they are not yet active. */
  unavailableReason?: string;
}

export const WORKSPACE_SKILLS: WorkspaceSkill[] = [
  {
    id: "stalled_decision_audit",
    title: "Stalled Decision Audit",
    category: "Pipeline Ops",
    description: "Find active deals missing a dated next action or overdue, with proposed fixes.",
    availability: "active",
    statusLabel: "Active · COO",
    chatMode: "coo",
    prompt:
      "Identify stalled decisions in my active pipeline, list the deals missing a current next action or overdue, and propose fixes.",
  },
  {
    id: "next_step_execution",
    title: "Next-Step Execution",
    category: "Pipeline Ops",
    description: "Select the highest-priority active deal and propose a concrete logged write.",
    availability: "active",
    statusLabel: "Active · COO",
    chatMode: "coo",
    prompt:
      "Review my highest-priority active deal from current pipeline data and propose the next step to move it forward.",
  },
  {
    id: "decision_brief_drafting",
    title: "Decision Brief Drafting",
    category: "Executive Briefs",
    description: "Compile active exposure, stalled items, and recommended operator calls.",
    availability: "active",
    statusLabel: "Active · COO",
    chatMode: "coo",
    prompt:
      "Draft a decision brief grounded in my current pipeline data covering active exposure, stalled decisions, and recommended actions.",
  },
  {
    id: "playbook_sop_coach",
    title: "Playbook & SOP Coaching",
    category: "Advisory",
    description: "Ask the Coach for role best practices, offer math, and your uploaded SOPs.",
    availability: "active",
    statusLabel: "Active · Coach",
    chatMode: "coach",
    prompt:
      "Walk me through a disciplined weekly pipeline review and offer-decision checklist for my operating role.",
  },
  {
    id: "county_market_research",
    title: "Market & County Research",
    category: "Acquisitions",
    description: "Open county research and buy-box market analysis.",
    availability: "active",
    statusLabel: "Module",
    route: "/markets",
  },
  {
    id: "document_generation",
    title: "Document & Offer Templates",
    category: "Transactions",
    description: "Generate contracts, LOIs, and deal documents from org templates.",
    availability: "active",
    statusLabel: "Module",
    route: "/documents",
  },
  {
    id: "permit_entitlement_checks",
    title: "Permit & Entitlement Checks",
    category: "Due Diligence",
    description: "Automated municipal permit lookups and entitlement status checks.",
    availability: "unavailable",
    statusLabel: "Not connected",
    unavailableReason: "In separate skill track; not yet available in this workspace.",
  },
  {
    id: "listing_mls_syndication",
    title: "Listing & MLS Syndication",
    category: "Disposition",
    description: "Live listing ingestion, broker comp feeds, and disposition syndication.",
    availability: "unavailable",
    statusLabel: "Not connected",
    unavailableReason: "In separate skill track; not yet available in this workspace.",
  },
];

export type ConnectionTone = "connected" | "fallback" | "unavailable";

export interface ToolConnection {
  id: string;
  name: string;
  category: string;
  tone: ConnectionTone;
  statusLabel: string;
  detail: string;
  route?: string;
  routeLabel?: string;
}

export function buildToolConnections(
  config?: RuntimeConfig | null,
  billing?: BillingStatus | null,
): ToolConnection[] {
  const hasConfig = Boolean(config && Object.keys(config).length > 0);

  const aiConnection: ToolConnection = !hasConfig
    ? {
        id: "ai_engine",
        name: "COO & Coach AI Engine",
        category: "Reasoning",
        tone: "fallback",
        statusLabel: "Checking",
        detail: "Loading runtime provider status from /api/config.",
      }
    : config?.ai_mock
      ? {
          id: "ai_engine",
          name: "COO & Coach AI Engine",
          category: "Reasoning",
          tone: "fallback",
          statusLabel: "Local fallback",
          detail: "Anthropic API key not connected; using live-DB grounded fallback.",
          route: "/settings",
          routeLabel: "AI usage",
        }
      : {
          id: "ai_engine",
          name: "COO & Coach AI Engine",
          category: "Reasoning",
          tone: "connected",
          statusLabel: "Connected",
          detail: "Anthropic live reasoning backed by org pipeline and SOP context.",
          route: "/settings",
          routeLabel: "AI usage",
        };

  const pipelineConnection: ToolConnection = {
    id: "pipeline_crm",
    name: "DealFlow Pipeline & CRM",
    category: "Core Data",
    tone: "connected",
    statusLabel: "Connected",
    detail: "Live deals, tasks, contacts, and confirmed logged writes.",
    route: "/pipeline",
    routeLabel: "Pipeline",
  };

  const datatreeConnection: ToolConnection = !hasConfig
    ? {
        id: "datatree",
        name: "Property & Comps (DataTree)",
        category: "Property Data",
        tone: "fallback",
        statusLabel: "Checking",
        detail: "Checking property data connector status.",
      }
    : config?.datatree_mock
      ? {
          id: "datatree",
          name: "Property & Comps (DataTree)",
          category: "Property Data",
          tone: "fallback",
          statusLabel: "Mock fixtures",
          detail: "DataTree credentials not connected; returning fixture comps.",
          route: "/markets",
          routeLabel: "Markets",
        }
      : {
          id: "datatree",
          name: "Property & Comps (DataTree)",
          category: "Property Data",
          tone: "connected",
          statusLabel: "Connected",
          detail: "Live parcel search, comps, and environmental records.",
          route: "/markets",
          routeLabel: "Markets",
        };

  const knowledgeConnection: ToolConnection = {
    id: "knowledge",
    name: "SOP & Playbook Store",
    category: "Knowledge",
    tone: "connected",
    statusLabel: "Connected",
    detail: "Role playbooks and organization SOPs available to COO and Coach.",
    route: "/manage",
    routeLabel: "Manage SOPs",
  };

  const billingConnection: ToolConnection = billing?.configured
    ? {
        id: "stripe",
        name: "Subscription Billing (Stripe)",
        category: "Billing",
        tone: "connected",
        statusLabel: `Connected · ${billing.plan || "active"}`,
        detail: "Stripe billing portal and checkout configured.",
        route: "/settings",
        routeLabel: "Settings",
      }
    : {
        id: "stripe",
        name: "Subscription Billing (Stripe)",
        category: "Billing",
        tone: "unavailable",
        statusLabel: "Not configured",
        detail: "Running on founder plan until Stripe keys are configured.",
        route: "/settings",
        routeLabel: "Settings",
      };

  const mapConnection: ToolConnection = config?.mapbox_token
    ? {
        id: "map_tiles",
        name: "Map Tiles (Optional)",
        category: "Geospatial",
        tone: "connected",
        statusLabel: "Configured",
        detail: "Optional parcel map available when needed.",
        route: "/map",
        routeLabel: "Map (optional)",
      }
    : {
        id: "map_tiles",
        name: "Map Tiles (Optional)",
        category: "Geospatial",
        tone: "fallback",
        statusLabel: "Basic basemap",
        detail: "Mapbox token not configured; optional map uses fallback tiles.",
        route: "/map",
        routeLabel: "Map (optional)",
      };

  const externalUnavailable: ToolConnection = {
    id: "external_providers",
    name: "Permits, MLS & External Email",
    category: "External Connectors",
    tone: "unavailable",
    statusLabel: "Not connected",
    detail: "Direct permit, MLS, and external send integrations are not connected yet.",
  };

  return [
    aiConnection,
    pipelineConnection,
    datatreeConnection,
    knowledgeConnection,
    billingConnection,
    mapConnection,
    externalUnavailable,
  ];
}

export interface ActionMeta {
  badge: string;
  details: Array<{ key: string; value: string }>;
}

const ACTION_BADGES: Record<string, string> = {
  set_next_action: "Set Next Action",
  create_task: "Create Task",
  move_stage: "Move Stage",
  save_draft: "Save Draft",
  generate_document: "Generate Document",
};

export function formatActionMeta(action: ChatAction): ActionMeta {
  const badge = ACTION_BADGES[action.type] || action.type.replace(/_/g, " ");
  const p = action.payload || {};
  const details: Array<{ key: string; value: string }> = [];

  if (typeof p.next_action === "string" && p.next_action.trim()) {
    details.push({ key: "Next action", value: p.next_action.trim() });
  }
  if (typeof p.title === "string" && p.title.trim()) {
    details.push({ key: "Title", value: p.title.trim() });
  }
  if (typeof p.stage === "string" && p.stage.trim()) {
    details.push({ key: "Target stage", value: p.stage.replace(/_/g, " ") });
  }
  if (typeof p.due_in_days === "number") {
    details.push({
      key: "Due",
      value: p.due_in_days === 0 ? "Today" : `In ${p.due_in_days} day${p.due_in_days === 1 ? "" : "s"}`,
    });
  }
  if (typeof p.doc_type === "string" && p.doc_type.trim()) {
    details.push({ key: "Format", value: p.doc_type.trim() });
  }
  if (typeof p.template_key === "string" && p.template_key.trim()) {
    details.push({ key: "Template", value: p.template_key.replace(/_/g, " ") });
  }
  if (typeof p.body === "string" && p.body.trim()) {
    const snippet = p.body.trim().replace(/\s+/g, " ");
    details.push({
      key: "Preview",
      value: snippet.length > 140 ? `${snippet.slice(0, 140)}…` : snippet,
    });
  }

  return { badge, details };
}

export type MessageBlock =
  | { type: "heading"; text: string }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "paragraph"; text: string };

/**
 * Parse plain or lightly markdown-formatted assistant text into safe structured
 * blocks for clean React rendering without dangerouslySetInnerHTML.
 */
export function parseMessageBlocks(content: string): MessageBlock[] {
  const lines = (content || "").replace(/\r\n/g, "\n").split("\n");
  const blocks: MessageBlock[] = [];
  let paraLines: string[] = [];
  let listItems: string[] = [];
  let listOrdered = false;

  const flushPara = () => {
    if (paraLines.length > 0) {
      blocks.push({ type: "paragraph", text: paraLines.join("\n") });
      paraLines = [];
    }
  };

  const flushList = () => {
    if (listItems.length > 0) {
      blocks.push({ type: "list", ordered: listOrdered, items: listItems });
      listItems = [];
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      flushPara();
      flushList();
      continue;
    }

    const headingMatch = line.match(/^#{1,3}\s+(.+)$/);
    if (headingMatch) {
      flushPara();
      flushList();
      blocks.push({ type: "heading", text: headingMatch[1].trim() });
      continue;
    }

    const bulletMatch = line.match(/^[-*•]\s+(.+)$/);
    if (bulletMatch) {
      flushPara();
      if (listItems.length > 0 && listOrdered) {
        flushList();
      }
      listOrdered = false;
      listItems.push(bulletMatch[1].trim());
      continue;
    }

    const orderedMatch = line.match(/^\d+[.)]\s+(.+)$/);
    if (orderedMatch) {
      flushPara();
      if (listItems.length > 0 && !listOrdered) {
        flushList();
      }
      listOrdered = true;
      listItems.push(orderedMatch[1].trim());
      continue;
    }

    flushList();
    paraLines.push(rawLine);
  }

  flushPara();
  flushList();

  return blocks;
}

export interface InlineToken {
  type: "text" | "bold" | "code";
  value: string;
}

export function parseInlineTokens(text: string): InlineToken[] {
  const tokens: InlineToken[] = [];
  const regex = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      tokens.push({ type: "text", value: text.slice(lastIndex, match.index) });
    }
    const raw = match[0];
    if (raw.startsWith("**") && raw.endsWith("**")) {
      tokens.push({ type: "bold", value: raw.slice(2, -2) });
    } else if (raw.startsWith("`") && raw.endsWith("`")) {
      tokens.push({ type: "code", value: raw.slice(1, -1) });
    }
    lastIndex = regex.lastIndex;
  }

  if (lastIndex < text.length) {
    tokens.push({ type: "text", value: text.slice(lastIndex) });
  }

  return tokens;
}
