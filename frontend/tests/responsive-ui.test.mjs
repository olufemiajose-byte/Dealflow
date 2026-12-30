import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const frontendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("viewport, safe areas, and dynamic height cover mobile browser chrome", () => {
  const html = fs.readFileSync(path.join(frontendRoot, "index.html"), "utf8");
  const css = fs.readFileSync(path.join(frontendRoot, "src/theme.css"), "utf8");
  const funnel = fs.readFileSync(path.join(frontendRoot, "src/funnel.css"), "utf8");
  assert.match(html, /viewport-fit=cover/);
  assert.match(css, /--app-height:\s*100dvh/);
  assert.match(css, /safe-area-inset-bottom/);
  assert.match(css, /safe-area-inset-top/);
  assert.match(funnel, /safe-area-inset-bottom/);
  assert.doesNotMatch(css, /#10b981|#34d399|#059669|#22c55e/);
  assert.doesNotMatch(funnel, /#10b981|#34d399|#059669|#22c55e/);
});

test("mobile layout keeps 16px inputs, 44px targets, and a collapsible workspace nav", () => {
  const css = fs.readFileSync(path.join(frontendRoot, "src/theme.css"), "utf8");
  const layout = fs.readFileSync(path.join(frontendRoot, "src/components/Layout.tsx"), "utf8");
  assert.match(css, /input, textarea, select \{ font-size: 16px; \}/);
  assert.match(css, /min-height: 44px/);
  assert.match(css, /min-width: 44px/);
  assert.match(layout, /app-nav-backdrop/);
  assert.match(layout, /aria-expanded=\{navOpen\}/);
  assert.doesNotMatch(layout, /className="sidebar"/);
});

test("sales page keeps membership CTAs and adds a mobile sticky bar without new jargon", () => {
  const landing = fs.readFileSync(path.join(frontendRoot, "src/pages/Landing.tsx"), "utf8");
  const funnel = fs.readFileSync(path.join(frontendRoot, "src/funnel.css"), "utf8");
  assert.match(landing, /funnel-mobile-cta/);
  assert.match(landing, /Apply for Membership/);
  assert.match(landing, /90-Day Plan/);
  assert.doesNotMatch(landing, /\bfree\b/i);
  assert.match(landing, /public-menu-btn/);
  assert.match(funnel, /\.funnel-mobile-cta/);
  assert.match(funnel, /@media \(min-width: 1920px\)/);
  assert.match(funnel, /\.tier-grid/);
  assert.match(funnel, /font-size:\s*16px/);
  assert.match(funnel, /min-height:\s*44px/);
  assert.doesNotMatch(landing, /GPT wrapper|connect GPT|large language model/i);
});
