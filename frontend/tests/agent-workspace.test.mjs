import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

import { build } from "esbuild";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");

if (!globalThis.localStorage) {
  globalThis.localStorage = {
    getItem: () => null,
    setItem: () => {},
    removeItem: () => {},
  };
}

async function loadTsModule(relEntry, outName) {
  const outFile = path.join(frontendRoot, `.tmp-${outName}.mjs`);
  await build({
    entryPoints: [path.join(frontendRoot, relEntry)],
    bundle: true,
    format: "esm",
    jsx: "automatic",
    outfile: outFile,
    external: ["react", "react-dom", "react-router-dom"],
    logLevel: "silent",
  });
  try {
    return await import(`${pathToFileURL(outFile).href}?t=${Date.now()}`);
  } finally {
    fs.rmSync(outFile, { force: true });
  }
}

test("buildChatHistory retains prior assistant answers even when actions array is present", async () => {
  const { buildChatHistory, CHAT_INTROS } = await loadTsModule(
    "src/components/chatHelpers.ts",
    "chat-helpers",
  );

  const history = buildChatHistory([
    { role: "assistant", content: CHAT_INTROS.coo, isIntro: true },
    { role: "user", content: "Identify stalled decisions." },
    {
      role: "assistant",
      content: "Cedar Ridge 42ac is missing a dated next action.",
      actions: [],
    },
    { role: "assistant", content: "That failed: timeout", isError: true },
    {
      role: "user",
      content: "Draft a decision brief for Cedar Ridge 42ac.",
    },
  ]);

  assert.deepEqual(history, [
    { role: "user", content: "Identify stalled decisions." },
    {
      role: "assistant",
      content: "Cedar Ridge 42ac is missing a dated next action.",
    },
    { role: "user", content: "Draft a decision brief for Cedar Ridge 42ac." },
  ]);
});

test("AgentWorkspaceView renders chat-first Intelligence without KPI clutter", async () => {
  const { AgentWorkspaceView } = await loadTsModule(
    "src/pages/AgentWorkspace.tsx",
    "agent-workspace",
  );

  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      { initialEntries: ["/"] },
      React.createElement(AgentWorkspaceView, {
        orgName: "Apex Capital Holdings",
        roleLabel: "Commercial Operator",
        userName: "Avery Chen",
        dash: {
          metrics: { pipeline_value: 8250000, new_opportunities_7d: 3 },
          defects: [{ id: "deal-1", title: "Cedar Ridge 42ac" }],
          tasks_due: [{ id: "task-1", title: "Approve LOI revision" }],
          recent_activity: [],
        },
        finding: {
          finding: "Cedar Ridge 42ac is missing a dated next action.",
          hypotheses: [{ id: "h1", status: "leading", statement: "Follow-up stalled after qualification." }],
          impact_low: 180000,
          impact_high: 240000,
        },
        pulse: {
          active: true,
          last_scan: "2026-12-24T09:00:00Z",
          next_scan: "3:00 PM",
          material_findings: 1,
          trigger_source: "Overnight Diagnostic",
        },
        dataMode: "sample",
        connections: [{ id: "c1", display_name: "Pipeline", status: "connected" }],
        onRefresh: () => {},
      }),
    ),
  );

  assert.match(html, /Good (morning|afternoon|evening), Avery/);
  assert.match(html, /Cedar Ridge 42ac is missing a dated next action/);
  assert.match(html, /View evidence/);
  assert.match(html, /Ask DealFlow anything/);
  assert.match(html, /Inspect finding/);
  assert.match(html, /Heartbeat active/);
  assert.match(html, /Run playbook/);
  assert.match(html, /Connectors &amp; agents/);
  assert.doesNotMatch(html, /ACTIVE PIPELINE|STALLED DECISIONS|TASKS DUE|NEW \(7D\)/);
  assert.doesNotMatch(html, /COO Workspace/);
  assert.doesNotMatch(html, /Live Ops/);
  assert.doesNotMatch(html, /LAND INVESTOR|Land Investor/);
  assert.doesNotMatch(html, /href="\/dashboard"/);
});

test("App routes '/' to AgentWorkspace and keeps operating records reachable", () => {
  const appSrc = fs.readFileSync(path.join(frontendRoot, "src/App.tsx"), "utf8");
  const layoutSrc = fs.readFileSync(path.join(frontendRoot, "src/components/Layout.tsx"), "utf8");
  const workSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Work.tsx"), "utf8");
  const connectionsSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Connections.tsx"), "utf8");

  assert.match(appSrc, /<Route path="\/" element=\{<AgentWorkspace \/>\} \/>/);
  assert.match(appSrc, /path="\/intelligence"/);
  assert.match(appSrc, /<Route path="\/dashboard" element=\{<Dashboard \/>\} \/>/);
  assert.match(layoutSrc, /Intelligence/);
  assert.match(layoutSrc, /Work/);
  assert.match(layoutSrc, /Connections/);
  assert.match(layoutSrc, /Academy/);
  assert.match(layoutSrc, /Network/);
  assert.match(layoutSrc, /Membership/);
  assert.doesNotMatch(layoutSrc, /COO Workspace/);
  assert.doesNotMatch(layoutSrc, /to="\/dashboard"/);
  assert.doesNotMatch(layoutSrc, /OPERATIONS|SELECT MARKETS|Campaigns|Dialer|Buyers/);
  assert.doesNotMatch(layoutSrc, /className="sidebar"/);
  assert.match(layoutSrc, /app-header/);
  assert.doesNotMatch(workSrc, /Operating modules/);
  assert.doesNotMatch(workSrc, /to="\/pipeline"/);
  assert.match(workSrc, /Scheduled Heartbeat/);
  assert.match(workSrc, /Execution history/);
  assert.match(connectionsSrc, /Import CSV \/ Snapshot/);
  assert.match(connectionsSrc, /Connect/);
  assert.doesNotMatch(connectionsSrc, /to="\/pipeline"/);
});

test("cached chat histories persist across workspace unmount/remount per user/org scope", async () => {
  const { getCachedChatHistories, setCachedChatHistories } = await loadTsModule(
    "src/components/chatHelpers.ts",
    "chat-cache",
  );

  const initial = getCachedChatHistories("user-1:org-1");
  const updated = {
    ...initial,
    coo: [
      ...initial.coo,
      { role: "user", content: "Identify stalled decisions." },
      {
        role: "assistant",
        content: "Cedar Ridge 42ac is stalled.",
        actions: [{ type: "set_next_action", label: "Set next action", payload: { deal_id: "deal-1" } }],
      },
    ],
  };
  setCachedChatHistories("user-1:org-1", updated);

  const restored = getCachedChatHistories("user-1:org-1");
  assert.equal(restored.coo.length, 3);
  assert.equal(restored.coo[2].actions?.length, 1);

  const otherScope = getCachedChatHistories("user-2:org-2");
  assert.equal(otherScope.coo.length, 1);
});

test("buildToolConnections reflects actual runtime config without fake active providers", async () => {
  const { buildToolConnections } = await loadTsModule(
    "src/components/workspaceCatalog.ts",
    "workspace-catalog-tools",
  );

  const mockTools = buildToolConnections(
    { ai_mock: true, datatree_mock: true, mapbox_token: "" },
    { configured: false, plan: "founder" },
  );
  const byId = Object.fromEntries(mockTools.map((t) => [t.id, t]));
  assert.equal(byId.ai_engine.tone, "fallback");
  assert.equal(byId.datatree.tone, "fallback");
  assert.equal(byId.stripe.tone, "unavailable");
  assert.equal(byId.external_providers.tone, "unavailable");
  assert.equal(byId.pipeline_crm.tone, "connected");

  const liveTools = buildToolConnections(
    { ai_mock: false, datatree_mock: false, mapbox_token: "pk.live" },
    { configured: true, plan: "pro" },
  );
  const liveById = Object.fromEntries(liveTools.map((t) => [t.id, t]));
  assert.equal(liveById.ai_engine.tone, "connected");
  assert.equal(liveById.datatree.tone, "connected");
  assert.equal(liveById.stripe.tone, "connected");
  assert.equal(liveById.map_tiles.tone, "connected");
  assert.equal(liveById.external_providers.tone, "unavailable");
});

test("WORKSPACE_SKILLS separates active operator skills from unavailable permit/listing skills", async () => {
  const { WORKSPACE_SKILLS } = await loadTsModule(
    "src/components/workspaceCatalog.ts",
    "workspace-catalog-skills",
  );

  const active = WORKSPACE_SKILLS.filter((s) => s.availability === "active");
  const unavailable = WORKSPACE_SKILLS.filter((s) => s.availability === "unavailable");

  assert.ok(active.length >= 4);
  for (const s of active) {
    assert.ok(s.prompt || s.route, `Active skill ${s.id} must have a real prompt or route`);
  }

  assert.ok(unavailable.some((s) => s.id === "permit_entitlement_checks"));
  assert.ok(unavailable.some((s) => s.id === "listing_mls_syndication"));
  for (const s of unavailable) {
    assert.equal(s.prompt, undefined);
    assert.equal(s.route, undefined);
    assert.match(s.statusLabel, /Not connected/i);
  }
});

test("parseMessageBlocks and formatActionMeta structure assistant replies and write proposals", async () => {
  const { parseMessageBlocks, parseInlineTokens, formatActionMeta } = await loadTsModule(
    "src/components/workspaceCatalog.ts",
    "workspace-catalog-format",
  );

  const blocks = parseMessageBlocks("## Summary\n- **Cedar Ridge** needs action\n- Check `LOI`\n\nNext step ready.");
  assert.equal(blocks.length, 3);
  assert.deepEqual(blocks[0], { type: "heading", text: "Summary" });
  assert.equal(blocks[1].type, "list");
  assert.equal(blocks[1].items.length, 2);
  assert.equal(blocks[2].type, "paragraph");

  const tokens = parseInlineTokens("Confirm **Cedar Ridge** via `set_next_action`");
  assert.deepEqual(tokens, [
    { type: "text", value: "Confirm " },
    { type: "bold", value: "Cedar Ridge" },
    { type: "text", value: " via " },
    { type: "code", value: "set_next_action" },
  ]);

  const meta = formatActionMeta({
    type: "set_next_action",
    label: "Set next action on Cedar Ridge 42ac",
    payload: {
      deal_id: "deal-1",
      next_action: "Confirm title clearance with closing attorney",
      due_in_days: 2,
    },
  });
  assert.equal(meta.badge, "Set Next Action");
  assert.deepEqual(meta.details, [
    { key: "Next action", value: "Confirm title clearance with closing attorney" },
    { key: "Due", value: "In 2 days" },
  ]);
});

test("design tokens stay monochrome and the public landing includes a workspace preview", () => {
  const css = fs.readFileSync(path.join(frontendRoot, "src/theme.css"), "utf8");
  const landing = fs.readFileSync(path.join(frontendRoot, "src/pages/Landing.tsx"), "utf8");
  assert.match(css, /--bg: #09090b/);
  assert.match(css, /--card: #141416/);
  assert.match(css, /--ivory: #f5f0e8/);
  assert.doesNotMatch(css, /#10b981|#34d399|#059669/);
  assert.match(landing, /WorkspacePreview/);
  assert.match(landing, /DealFlow/);
  assert.doesNotMatch(landing, /Deal<span>Flow<\/span>/);
});
