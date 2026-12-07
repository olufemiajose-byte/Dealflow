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

test("AgentWorkspaceView renders primary COO chat, operator starters, and grounded links", async () => {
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
        dash: {
          metrics: { pipeline_value: 8250000, new_opportunities_7d: 3 },
          defects: [{ id: "deal-1", title: "Cedar Ridge 42ac" }],
          tasks_due: [{ id: "task-1", title: "Approve LOI revision" }],
          recent_activity: [
            {
              type: "ai_action",
              summary: "Next action set: Confirm title clearance",
              deal_title: "Cedar Ridge 42ac",
              created_at: "2026-12-07T12:00:00Z",
            },
          ],
        },
        onRefresh: () => {},
      }),
    ),
  );

  assert.match(html, /COO Workspace/);
  assert.match(html, /Identify stalled decisions/);
  assert.match(html, /Propose a next step/);
  assert.match(html, /Draft a decision brief/);
  assert.match(html, /Cedar Ridge 42ac/);
  assert.match(html, /Next action set: Confirm title clearance/);
  assert.match(html, /href="\/dashboard"/);
  assert.match(html, /href="\/pipeline"/);
  assert.match(html, /Map \(optional\)/);
});

test("App routes '/' to AgentWorkspace and keeps '/dashboard' discoverable", () => {
  const appSrc = fs.readFileSync(path.join(frontendRoot, "src/App.tsx"), "utf8");
  const layoutSrc = fs.readFileSync(path.join(frontendRoot, "src/components/Layout.tsx"), "utf8");

  assert.match(appSrc, /<Route path="\/" element=\{<AgentWorkspace \/>\} \/>/);
  assert.match(appSrc, /<Route path="\/dashboard" element=\{<Dashboard \/>\} \/>/);
  assert.match(layoutSrc, /COO Workspace/);
  assert.match(layoutSrc, /to="\/dashboard"/);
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
